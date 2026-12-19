"""Calendar rules use local civil dates. Occurrence identity never follows a postponement."""
import calendar
import sqlite3
from datetime import date, datetime, timedelta
from uuid import UUID, uuid5
import priority

LABELS = {"daily":"每天", "weekly":"每周", "monthly":"每月", "yearly":"每年"}
DAY = timedelta(days=1)
iso = date.fromisoformat


def clock(value):
    value = (value or "").strip().replace("：", ":")
    if not value:
        return ""
    try:
        return datetime.strptime(value,"%H:%M").strftime("%H:%M")
    except ValueError:
        raise ValueError("请用 HH:MM 填写时间")


def rule(payload, today=None):
    freq = payload.get("repeat_rule") or "daily"
    if freq not in LABELS:
        raise ValueError("请选择重复方式")
    try:
        start = iso(payload.get("rule_start") or str(today or date.today()))
        until = payload.get("rule_until") or ""
        if until and iso(until)<start:
            raise ValueError
    except ValueError:
        raise ValueError("请检查开始日期及重复截止日期")
    days = "".join(sorted(set(str(payload.get("weekdays","")))))
    if freq=="weekly" and (not days or not set(days)<=set("1234567")):
        raise ValueError("请至少选择一个星期几")
    m = int(payload.get("month_no") or start.month)
    d = int(payload.get("month_day") or start.day)
    if not (1<=m<=12 and 1<=d<=31 and (freq!="yearly" or d<=calendar.monthrange(2000,m)[1])):
        raise ValueError("请选择有效的月和日")
    at,end = clock(payload.get("repeat_time")),clock(payload.get("end_time"))
    if end and not at:
        raise ValueError("指定结束时间时请填写执行时间")
    return dict(repeat_rule=freq, rule_start=str(start), rule_until=until, weekdays=days,
                month_no=m, month_day=d, repeat_time=at, end_time=end)


def summary(r):
    freq = r["repeat_rule"]
    days = "、".join("一二三四五六日"[int(i)-1] for i in r["weekdays"] if i in "1234567")
    text = LABELS[freq]+{"daily":"","weekly":days,"monthly":f'{r["month_day"]}日',
                         "yearly":f'{r["month_no"]}月{r["month_day"]}日'}[freq]
    at,end = r["repeat_time"],r["end_time"]
    if end:
        at += (" 至次日 " if end<=at else " 至 ")+end
    return text+" "+(at or "全天")+"，"+("至 "+r["rule_until"] if r["rule_until"] else "长期重复")


def dates(r, first, last):
    day = max(first,iso(r["rule_start"]))
    if r["rule_until"]:
        last=min(last,iso(r["rule_until"]))
    freq=r["repeat_rule"]
    while day<=last:
        if freq in ("monthly","yearly"):
            m = day.month if freq=="monthly" else r["month_no"]
            when = date(day.year,m,min(r["month_day"],calendar.monthrange(day.year,m)[1]))
            if day<=when<=last:
                yield when
            if day.year==9999 and (m==12 or freq=="yearly"):
                break
            day = date(day.year+1,1,1) if freq=="yearly" or m==12 else date(day.year,m+1,1)
        else:
            if freq=="daily" or str(day.isoweekday()) in r["weekdays"]:
                yield day
            if day==last:
                break
            day += DAY


def deadline(t):
    if t.get("span_end") and t["span_end"]!=t.get("span_start") and (t.get("due_at") or "")[:10]<t["span_end"]:
        return t["span_end"]+" 23:59"
    return t.get("due_at")


def plan(t):
    due = t.get("due_at") or ""
    start = t.get("span_start")
    if start and start==t["span_end"] and not due:
        return (start+" "+(t.get("start_time") or "")).strip()
    if start:
        end = due if due[:10]>=t["span_end"] and not t.get("day_only") else t["span_end"]
        return (start+" "+(t.get("start_time") or "")).strip()+" 至 "+end
    return (due[:10]+" 全天" if t.get("day_only") else due) or "未定日期"


def templates(c):
    return [dict(t) for t in c.execute("SELECT * FROM active_tasks WHERE repeat_rule!='' ORDER BY id")]


def next_date(c,r,today=None):
    if r["status"]=="已暂停":
        return "已暂停"
    today=today or date.today()
    # Include moved exceptions, skip cancelled or completed slots.
    cutoff=min(date.max.toordinal(),today.toordinal()+366*12)
    blocked=set()
    moved=[]
    for t in c.execute("""SELECT * FROM tasks WHERE repeat_template_id=? AND retired=0
             AND (occurrence_date>=? OR due_at>=?)""",(r["id"],str(today),str(today))):
        blocked.add(t["occurrence_date"])
        when=t["span_start"] or t["due_at"][:10]
        if not t["deleted_id"] and t["status"] in ("待办","进行中") and when>=str(today) and not (today==date.today() and t["due_at"]<datetime.now().strftime("%Y-%m-%d %H:%M")):
            moved.append(when)
    blocked.update(x[0] for x in c.execute("SELECT occurrence_date FROM daily_skips WHERE template_id=?",(r["id"],)))
    for day in dates(r,today,date.fromordinal(cutoff)):
        if str(day) not in blocked:
            moved.append(str(day))
            break
    return min(moved,default="已结束")


def _write(c, fields, key=None):
    if key is None:
        return c.execute(f"INSERT INTO tasks ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
                         tuple(fields.values())).lastrowid
    c.execute("UPDATE tasks SET "+",".join(k+"=?" for k in fields)+" WHERE id=?",(*fields.values(),key))
    return key


def _fields(p,today):
    import core
    r=rule(p,today)
    data=core._normalize_payload(dict(p,due_at=None,span_start=None,span_end=None))
    option=p.get("remind_option","不提醒")
    data.update(r,updated_at=core.now_str(),minutes=max(0,int(p.get("minutes") or 0)),
                urgency_mode=p.get("urgency_mode","manual" if "urgency" in p else "auto"),
                remind_option=option if option in core.REMIND_OPTIONS and r["repeat_time"] else "不提醒")
    if data["status"]!="已暂停":
        data["status"]="待办"
    return data


def occurrence_fields(r,day):
    import core
    at,end=r["repeat_time"],r["end_time"]
    finish = day+DAY if end and end<=at else day
    due = str(finish)+" "+(end or at or "23:59")
    data={k:r[k] for k in ("title","notes","kind","location","source","importance","urgency","urgency_mode",
                            "minutes","repeat_time","end_time","remind_option")}
    alarm=core.remind_at_for(str(day)+" "+at,r["remind_option"]) if at else None
    span=bool(end)
    data.update(due_at=due,day_only=int(not at),start_time=at,remind_at=alarm,
                span_start=str(day) if span else None,
                span_end=str(finish-DAY if end=="00:00" else finish) if span else None,
                span_color=r["span_color"] or (core.DEFAULT_SPAN_COLOR if span else None),retired=0,updated_at=core.now_str())
    if data["urgency_mode"]=="auto":
        data["urgency"]=priority.evaluate(due,r["minutes"])[0]
    return data


def _instance(c,r,day,old):
    data=occurrence_fields(r,day)
    if old:
        if old["notified"]==2 and all(old[k]==data[k] for k in
                ("due_at","span_start","start_time","remind_option")):
            data["remind_at"]=old["remind_at"]
        elif old["remind_at"]!=data["remind_at"] or old["notified"]==2:
            data["notified"]=0
        _write(c,data,old["id"])
    else:
        data.update(repeat_template_id=r["id"],occurrence_date=str(day),created_at=data["updated_at"],
                    uid=uuid5(UUID(r["uid"]),str(day)).hex)
        try:
            _write(c,data)
        except sqlite3.IntegrityError:
            # A second open window may have inserted this same occurrence.
            if not c.execute("SELECT 1 FROM tasks WHERE uid=? AND repeat_template_id=? AND occurrence_date=?",
                             (data["uid"],r["id"],str(day))).fetchone():
                raise
            return False
        return True


def _generate(c,r,start,end,revise=False):
    if r["status"]=="已暂停" or start>end:
        return 0
    params=(r["id"],str(start),str(end))
    existing={x["occurrence_date"]:x for x in c.execute("""SELECT * FROM tasks
            WHERE repeat_template_id=? AND occurrence_date BETWEEN ? AND ?""",params)}
    skip={x[0] for x in c.execute("""SELECT occurrence_date FROM daily_skips
            WHERE template_id=? AND occurrence_date BETWEEN ? AND ?""",params)}
    count=0
    for day in dates(r,start,end):
        old=existing.get(str(day))
        if str(day) in skip or old and (old["deleted_id"] or old["exception"] or old["status"] not in ("待办","进行中")):
            continue
        if not old or revise or old["retired"]:
            count+=int(bool(_instance(c,r,day,old)))
    return count


def ensure(conn,through_date=None):
    end=through_date or date.today()
    count=0
    with conn:
        for r in templates(conn):
            if r["status"]=="已暂停":
                continue
            first=iso(r["generated_to"])+DAY if r["generated_to"] else iso(r["rule_start"])
            if first<=end:
                count+=_generate(conn,r,first,end)
                conn.execute("UPDATE tasks SET generated_to=? WHERE id=?",(str(end),r["id"]))
            elif first==end+DAY:
                count+=_generate(conn,r,end,end)
            if not through_date and r["remind_option"]=="提前1天":
                count+=_generate(conn,r,end+DAY,end+DAY)
    return count


def window(c,first,last):
    """Materialise only the visible interval. Never advance the catch-up cursor."""
    with c:
        for r in templates(c):
            first_open=iso(r["generated_to"])+DAY if r["generated_to"] else iso(r["rule_start"])
            _generate(c,r,max(first-DAY,first_open),last)


def create(c,payload,today=None):
    today=today or date.today()
    data=_fields(payload,today)
    with c:
        key=_write(c,dict(data,created_at=data["updated_at"]))
        ensure(c,None if today==date.today() else today)
    return key


def edit(c,key,payload,today=None):
    import core
    today=today or date.today()
    r=core.get_task(c,key)
    if not r or not r["repeat_rule"]:
        raise ValueError("周期规则不存在")
    data=_fields({**r,**payload},today)
    if data["status"]!=r["status"]:
        pause(c,key,data["status"]=="已暂停",today)
    ensure(c,today-DAY)
    with c:
        data["generated_to"]=str(today-DAY)
        _write(c,data,key)
        # Superseded slots are retained, so switching a rule back preserves identity.
        c.execute("""UPDATE tasks SET retired=1 WHERE repeat_template_id=? AND occurrence_date>=?
                     AND exception=0 AND deleted_id='' AND status IN ('待办','进行中')""",(key,str(today)))
        new=core.get_task(c,key)
        future=[x[0] for x in c.execute("SELECT occurrence_date FROM tasks WHERE repeat_template_id=? AND occurrence_date>=?",(key,str(today)))]
        for day in future:
            _generate(c,new,iso(day),iso(day),True)
        ensure(c,None if today==date.today() else today)


def pause(c,key,pause,today=None):
    import core
    today=today or date.today()
    r=core.get_task(c,key)
    if not r or not r["repeat_rule"] or (r["status"]=="已暂停")==pause:
        return
    if pause:
        ensure(c,today-DAY)
    with c:
        c.execute("UPDATE tasks SET status=?,generated_to=? WHERE id=?",
                  ("已暂停" if pause else "待办",str(today-DAY),key))
        if pause:
            c.execute("UPDATE tasks SET notified=1 WHERE repeat_template_id=? AND notified=2",(key,))
            c.execute("""UPDATE tasks SET retired=1 WHERE repeat_template_id=? AND occurrence_date>=?
                         AND deleted_id='' AND status NOT IN ('已完成','已归档')""",(key,str(today)))
        else:
            c.execute("""UPDATE tasks SET retired=0 WHERE repeat_template_id=? AND occurrence_date>=?
                         AND exception=1""",(key,str(today)))
            ensure(c,None if today==date.today() else today)

def projections(c,first,last):
    """Read-only schedule, including overnight spillover and moved/cancelled slots."""
    start=first-DAY
    bounds=str(start),str(last)
    occupied=c.execute("""
        SELECT repeat_template_id,occurrence_date FROM tasks
         WHERE repeat_template_id IS NOT NULL AND occurrence_date BETWEEN ? AND ?
           AND (retired=0 OR deleted_id!='' OR exception=1 OR status NOT IN ('待办','进行中'))
        UNION SELECT template_id,occurrence_date FROM daily_skips
         WHERE occurrence_date BETWEEN ? AND ?""",bounds+bounds)
    occupied={tuple(row) for row in occupied}
    for rule in templates(c):
        if rule["status"]=="已暂停":continue
        since=max(start,iso(rule["generated_to"])+DAY) if rule["generated_to"] else start
        for day in dates(rule,since,last):
            if (rule["id"],str(day)) in occupied:continue
            fields=occurrence_fields(rule,day)
            yield dict(fields,id=None,repeat_rule="",status="待办",original_plan="",preview=True,
                       occurrence_date=str(day),repeat_template_id=rule["id"],template_uid=rule["uid"],
                       completed_at=None,notified=0)


def resolve(c,item):
    """Materialise exactly one projected slot, only on an explicit write."""
    if not item.get("preview"):return item["id"]
    import core
    key=item["repeat_template_id"]
    day=iso(item["occurrence_date"])
    rule=core.get_task(c,key)
    if not rule or rule["uid"]!=item["template_uid"] or rule["status"]=="已暂停":
        raise ValueError("周期规则已变化，请重新选择。")
    with c:
        _generate(c,rule,day,day)
        row=c.execute("SELECT id FROM active_tasks WHERE repeat_template_id=? AND occurrence_date=?",
                      (key,str(day))).fetchone()
        if not row:raise ValueError("这次执行已取消或改期，请刷新后重试。")
        return row[0]
