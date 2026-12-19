"""Local, reversible lifecycle operations. Only purge() removes task records."""
import json
from datetime import datetime,date,timedelta
from uuid import uuid4
from dataclasses import dataclass
from time import monotonic
import recurrence as cycles

RETENTION=timedelta(days=30)


def _put(c,key,value):
    c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",(key,value))


def memos(c):
    import core
    raw=core.get_setting(c,"notes.v2")
    if raw:
        return json.loads(raw)
    text=core.get_setting(c,"desk.memo","")
    return [dict(id="legacy",title="",body=text,color="淡黄色",home=True,pin=False,check=False)] if text else []


def store_memos(c,rows):
    home=next((r for r in rows if r["home"]),None)
    _put(c,"notes.v2",json.dumps(rows,ensure_ascii=False))
    _put(c,"desk.memo",(home["body"] or home["title"]) if home else "")


def _ticket(c,key,title,kind,category,now,payload=None):
    token=uuid4().hex
    c.execute("INSERT INTO trash VALUES(?,?,?,?,?,?,?)",
              (token,key,title,kind,category,(now or datetime.now()).isoformat(timespec="seconds"),
               json.dumps(payload,ensure_ascii=False)))
    return token


def remove_memo(c,key,now=None):
    with c:
        rows=memos(c)
        i=next(i for i,r in enumerate(rows) if r["id"]==key)
        r=rows.pop(i)
        token=_ticket(c,None,r["title"] or r["body"][:40],"便利贴","",now,[i,r])
        store_memos(c,rows)
    return token


def remove(c,key,now=None):
    import core
    t=core.get_task(c,key)
    if not t:
        return
    typ=("周期系列" if t["repeat_rule"] else "周期单次" if t["repeat_template_id"]
         else "跨日期" if t["span_start"] and t["span_start"]!=t["span_end"] else "普通事项")
    with c:
        token=_ticket(c,key,t["title"],typ,t["kind"],now)
        c.execute("UPDATE tasks SET deleted_id=? WHERE id=?",(token,key))
        if t["repeat_rule"]:
            c.execute("""UPDATE tasks SET deleted_id=? WHERE repeat_template_id=? AND deleted_id=''
                      AND status NOT IN ('已完成','已归档')""",(token,key))
        elif t["repeat_template_id"]:
            c.execute("INSERT OR IGNORE INTO daily_skips VALUES(?,?)",(t["repeat_template_id"],t["occurrence_date"]))
        c.execute("UPDATE tasks SET notified=1 WHERE deleted_id=? AND notified=2",(token,))
    return token


def trash(c):
    return [dict(t) for t in c.execute("SELECT * FROM trash ORDER BY deleted_at DESC,rowid DESC")]


def restore(c,tokens,now=None):
    import core
    now=now or datetime.now()
    with c:
        rows=[t for t in trash(c) if t["token"] in tokens]
        for t in sorted(rows,key=lambda r:r["type"]!="周期系列"):
            token=t["token"]
            if t["type"]=="便利贴":
                i,r=json.loads(t["payload"])
                notes=memos(c)
                if any(x["id"]==r["id"] for x in notes):
                    raise ValueError("同一便利贴已存在")
                if any(x["home"] for x in notes):
                    r["home"]=False
                notes.insert(i,r)
                store_memos(c,notes)
            else:
                key=t["task_id"]
                root=c.execute("SELECT * FROM tasks WHERE id=? AND deleted_id=?",(key,token)).fetchone()
                if not root:
                    raise ValueError("原记录缺失，已保留回收站记录")
                parent=root["repeat_template_id"]
                if parent:
                    c.execute("DELETE FROM daily_skips WHERE template_id=? AND occurrence_date=?",(parent,root["occurrence_date"]))
                    c.execute("UPDATE tasks SET exception=1 WHERE id=?",(key,))
                c.execute("""UPDATE tasks SET deleted_id='',notified=CASE WHEN due_at<? THEN 1 ELSE notified END
                             WHERE deleted_id=?""",(now.strftime(core.TIME_FMT),token))
                if root["repeat_rule"]:
                    c.execute("UPDATE tasks SET generated_to=? WHERE id=?",(str(now.date()-cycles.DAY),key))
            c.execute("DELETE FROM trash WHERE token=?",(token,))
    if any(t["type"]=="周期系列" for t in rows):
        cycles.ensure(c,None if now.date()==date.today() else now.date())
    return len(rows)


def purge(c,tokens):
    with c:
        for token in set(tokens):
            if not token or not c.execute("SELECT 1 FROM trash WHERE token=?",(token,)).fetchone():
                continue
            c.execute("DELETE FROM transitions WHERE task_id IN (SELECT id FROM tasks WHERE deleted_id=?)",(token,))
            c.execute("DELETE FROM settings WHERE key IN (SELECT 'start.'||id FROM tasks WHERE deleted_id=?)",(token,))
            c.execute("DELETE FROM tasks WHERE deleted_id=?",(token,))
            c.execute("DELETE FROM trash WHERE token=?",(token,))


def maintain(c,now=None):
    """Fail closed on a clock jump. Re-check on a later day, cap automatic batches."""
    import core
    now=(now or datetime.now()).replace(microsecond=0)
    stamp=core.get_setting(c,"trash.checked")
    if stamp and stamp[:10]==str(now.date()):
        return 0
    with c:
        _put(c,"trash.checked",now.isoformat())
    try:
        if not stamp or not timedelta(hours=1)<=now-datetime.fromisoformat(stamp)<=timedelta(days=3):
            return 0
        due=[]
        for item in trash(c):
            deleted=datetime.fromisoformat(item["deleted_at"])
            if deleted.year>=2020 and now-deleted>=RETENTION:
                due.append(item["token"])
    except (ValueError,TypeError):
        return 0
    if len(due)>25:
        return 0
    purge(c,due)
    return len(due)


def original_day(t):
    stamp=t.get("span_start") or (t.get("due_at") or "")[:10]
    return date.fromisoformat(stamp) if stamp else None


MOVE_FIELDS = ("span_start", "span_end", "due_at", "start_time", "day_only",
               "remind_at", "remind_option", "notified", "original_plan", "repeat_time")
GUARD_FIELDS = MOVE_FIELDS + ("uid", "status", "repeat_template_id", "occurrence_date",
                              "retired", "deleted_id", "completed_at")


@dataclass(frozen=True)
class MoveUndo:
    key: int
    token: str
    before: dict
    expected: dict


def _move_guard(c):
    # Connection-local only. Invalidate even if a later change is itself reversed.
    c.execute("""CREATE TEMP TABLE IF NOT EXISTS pending_move(
                 id INTEGER PRIMARY KEY, token TEXT, expires REAL, edited INTEGER DEFAULT 0)""")
    changed = " OR ".join(f"OLD.{k} IS NOT NEW.{k}" for k in GUARD_FIELDS)
    c.execute(f"""CREATE TEMP TRIGGER IF NOT EXISTS invalidate_move AFTER UPDATE ON main.tasks
                  WHEN {changed} BEGIN DELETE FROM pending_move WHERE id=OLD.id; END""")
    c.execute("""CREATE TEMP TRIGGER IF NOT EXISTS edit_after_move
                 AFTER UPDATE OF title,notes,kind,minutes,location,source,span_color ON main.tasks
                 BEGIN UPDATE pending_move SET edited=1 WHERE id=OLD.id; END""")


def move(c,key,target):
    import core
    old=core.get_task(c,key)
    if not old or old["repeat_rule"] or old["status"] in ("已完成","已归档"):
        raise ValueError("请先恢复事项或撤销完成")
    day=original_day(old)
    data={"original_plan":old["original_plan"] or cycles.plan(old)}
    if target is None:
        if old["repeat_template_id"]:
            raise ValueError("周期执行必须有日期")
        data.update(due_at=None,span_start=None,span_end=None,start_time="",day_only=0,remind_option="不提醒")
    elif day:
        delta=target-day
        for field in ("span_start","span_end","due_at"):
            value=old[field]
            if value:
                data[field]=str(date.fromisoformat(value[:10])+delta)+value[10:]
    else:
        data.update(due_at=str(target)+" 23:59",day_only=1)
    _move_guard(c)
    core.update_task(c,key,data)
    after = core.get_task(c,key)
    token = uuid4().hex
    with c:
        c.execute("DELETE FROM pending_move WHERE expires<=?", (monotonic(),))
        c.execute("INSERT OR REPLACE INTO pending_move(id,token,expires) VALUES(?,?,?)",
                  (key, token, monotonic()+5.1))
    before = {k:old[k] for k in MOVE_FIELDS + ("exception","span_color") if old[k]!=after[k]}
    expected = {k:after[k] for k in GUARD_FIELDS}
    return MoveUndo(key, token, before, expected)


def undo_move(c, action):
    import core
    import priority
    conflict = "事项或提醒已变化，或撤销已过期。已保留最新记录。"
    _move_guard(c)
    with c:
        # Reserve the write transaction before inspecting the latest occurrence.
        row = c.execute("""DELETE FROM pending_move WHERE id=? AND token=? AND expires>?
                           RETURNING edited""", (action.key,action.token,monotonic())).fetchone()
        current = core.get_task(c,action.key)
        if not row or not current or any(current[k]!=v for k,v in action.expected.items()):
            raise ValueError(conflict)
        fields = dict(action.before)
        if row[0]:
            fields.pop("exception",None)
        if current["urgency_mode"]=="auto":
            due = fields.get("due_at",current["due_at"])
            fields["urgency"] = priority.evaluate(due,current["minutes"])[0]
        fields["updated_at"] = core.now_str()
        assignments = ",".join(k+"=?" for k in fields)
        c.execute(f"UPDATE tasks SET {assignments} WHERE id=?", (*fields.values(),action.key))


def snapshot(c,key):
    r=dict(c.execute("SELECT * FROM tasks WHERE id=?",(key,)).fetchone())
    data={k:r[k] for k in ("title","kind","notes","occurrence_date","original_plan")}
    data["arrangement"]=cycles.plan(r)
    c.execute("UPDATE tasks SET completion_info=? WHERE id=?",(json.dumps(data,ensure_ascii=False),key))


def completed(c,start="",end="",kind="全部",typ="全部",q="",offset=0,limit=51):
    filters=["status='已完成'","repeat_rule=''"]
    args=[]
    if start:
        filters.append("completed_at>=?")
        args.append(start)
    if end:
        filters.append("completed_at<=?")
        args.append(end+" 23:59:59")
    if kind!="全部":
        filters.append("(kind=? OR json_extract(nullif(completion_info,''),'$.kind')=?)")
        args.extend([kind,kind])
    if typ!="全部":
        filters.append("repeat_template_id IS "+("NOT " if typ=="周期任务" else "")+"NULL")
    if q:
        filters.append("instr(lower(title||notes||kind||completion_info),lower(?))>0")
        args.append(q)
    sql="SELECT * FROM active_tasks WHERE "+" AND ".join(filters)+" ORDER BY completed_at DESC,id DESC LIMIT ? OFFSET ?"
    for row in c.execute(sql,(*args,limit,offset)):
        t=dict(row)
        t.update(json.loads(t["completion_info"] or "{}"))
        yield t


def duplicate(t):
    return {k:t[k] for k in ("title","notes","source","location","kind","importance","urgency","minutes",
            "urgency_mode","span_start","span_end","span_color","start_time","due_at","remind_option","day_only") if k in t}


def quick(c,text,day=None):
    import core
    stamp=str(day) if day else None
    return core.create_task(c,dict(span_start=stamp,span_end=stamp,title=text.strip(),kind="其他" if "其他" in core.KINDS else core.KINDS[0],
                                   importance=25,urgency_mode="auto",remind_option="不提醒"))

def ranges(name,custom):
    today=date.today()
    if name=="自定义":
        return custom
    if name=="昨天":
        return (str(today-cycles.DAY),)*2
    start={"今天":today,"本周":today-timedelta(days=today.weekday()),"本月":today.replace(day=1),
           "本年":today.replace(month=1,day=1)}.get(name)
    return (str(start),str(today)) if start else ("","")
