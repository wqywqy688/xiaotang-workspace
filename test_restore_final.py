"""Full backup through the UI followed by an independent restore, restart and CRUD."""
from contextlib import closing
from pathlib import Path
import tempfile,sqlite3,shutil
from datetime import date,timedelta
from unittest.mock import patch
import app,core,recurrence as rec,records,notes,center
from visual_check import settle


def check(c):
    assert c.execute("pragma integrity_check").fetchone()[0]=="ok"
    assert not c.execute("pragma foreign_key_check").fetchall()
    assert c.execute("pragma user_version").fetchone()[0]==4
    assert not c.execute("""select 1 from tasks t left join tasks r on t.repeat_template_id=r.id
        where t.repeat_template_id is not null and r.id is null""").fetchall()
    assert not c.execute("""select 1 from tasks where repeat_template_id is not null
        group by repeat_template_id,occurrence_date having count(*)>1""").fetchall()
    assert not c.execute("select 1 from tasks where uid='' or uid is null").fetchall()
    tables=[r[0] for r in c.execute("select name from sqlite_master where type='table'")]
    return {k:list(map(tuple,c.execute(f'SELECT * FROM "{k}" order by rowid'))) for k in tables}


def fill(c):
    day=date.today()
    tomorrow=day+timedelta(days=1)
    core.set_setting(c,"alerts","0")
    core.set_setting(c,"sound","0")
    core.set_setting(c,"show.lunar","0")
    center.change(c,None,"读书会","◇","#ce8377")
    notes.save(c,[dict(id="sample",title="展览",body="周末去看展",color="淡黄色",home=True,pin=True,check=False)])
    records.quick(c,"给家里打电话")
    core.create_task(c,dict(title="日程",kind="读书会",due_at=str(day)+" 11:20",remind_option="提前30分钟"))
    core.create_task(c,dict(title="跨月展览",span_start=str(day),span_end=str(tomorrow)))
    k=records.quick(c,"延期")
    records.move(c,k,tomorrow)
    core.set_status(c,records.quick(c,"已提交材料"),"已完成")
    records.remove(c,records.quick(c,"已作废"))
    for freq in [dict(),dict(repeat_rule="weekly",weekdays="1234567"),
                 dict(repeat_rule="monthly",month_day=day.day),dict(repeat_rule="yearly",month_no=day.month,month_day=day.day)]:
        rec.create(c,dict(title="晨读",repeat_time="08:00",remind_option="准时",**freq))
    rec.ensure(c)
    rows=core.list_daily_instances(c)
    core.set_status(c,rows[0]["id"],"已完成")
    records.move(c,rows[1]["id"],tomorrow)
    records.remove(c,rows[2]["id"])
    core.snooze(c,rows[3]["id"])
    return k


def run(root):
    original=root/"original.db"
    backup=root/"完整备份.db"
    dest=root/"restored"/"copy.db"
    a=app.DirectorDeskApp(original)
    try:
        key=fill(a.conn)
        a.refresh_current()
        settle(a)
        before=check(a.conn)
        print("baseline", {k:len(v) for k,v in before.items()})
        with patch.object(a,"_export_path",return_value=str(backup)),patch.object(app.messagebox,"showinfo") as ok, \
             patch.object(app.messagebox,"showerror",side_effect=AssertionError):
            a._backup_db()
            assert ok.called
    finally:a._on_close()
    with closing(sqlite3.connect(backup)) as c:assert check(c)==before
    dest.parent.mkdir()
    shutil.copyfile(backup,dest)
    a=app.DirectorDeskApp(dest)
    try:
        settle(a)
        c=a.conn
        after=check(c)
        assert before==after,[k for k in before if before[k]!=after[k]]
        print("all tables identical after UI restart, PK UID FK occurrence exceptions settings & reminder OK")
        assert core.get_task(c,key)["original_plan"] is not None
        assert len(core.list_daily_templates(c))==4 and notes.load(c)[0]["body"]=="周末去看展"
        n=records.quick(c,"恢复试写")
        core.update_task(c,n,dict(title="已编辑"))
        core.set_status(c,n,"已完成")
        assert core.get_task(c,n)["completed_at"]
        gone=records.quick(c,"测试删除")
        records.remove(c,gone)
        final=check(c)
    finally:a._on_close()
    a=app.DirectorDeskApp(dest)
    try:
        settle(a)
        assert check(a.conn)==final
        assert not core.get_task(a.conn,gone) and core.get_task(a.conn,n)["title"]=="已编辑"
    finally:a._on_close()
    for db in (original,backup):
        with closing(sqlite3.connect(db)) as c:assert check(c)==before
    print("restored CRUD, second startup, no duplicates, original & backup independent OK")


if __name__=="__main__":
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as t:run(Path(t))
