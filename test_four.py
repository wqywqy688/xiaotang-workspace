"""Run with python -B test_four.py. No system time changes or user profiles."""
from datetime import date,datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import sqlite3
import core,recurrence as rec,records

day=date(2023,12,29)
D=timedelta(days=1)


def rules(c):
    def series(**kw):
        return rec.create(c,dict(title="青禾读书会",**kw),day)
    def slots(k):
        return [dict(x) for x in c.execute("SELECT * FROM active_tasks WHERE repeat_template_id=? ORDER BY occurrence_date",(k,))]
    weekly=series(repeat_rule="weekly",weekdays="135")
    monthly=series(repeat_rule="monthly",month_day=31)
    regular=series(repeat_rule="monthly",month_day=15)
    yearly=series(repeat_rule="yearly",month_no=2,month_day=29)
    until=series(rule_until="2023-12-31")
    alarm=series(repeat_time="19:00",remind_option="准时")
    core.ensure_daily_instances(c,day+6*D)
    assert [t["occurrence_date"] for t in slots(weekly)]==["2023-12-29","2024-01-01","2024-01-03"]
    assert len(slots(until))==3
    assert len(core.due_reminders(c,datetime(2024,1,3,19)))==1
    t=slots(alarm)[0]
    core.set_status(c,t["id"],"已完成")
    assert slots(alarm)[1]["status"]=="待办"
    rec.pause(c,alarm,True,day+7*D)
    rec.ensure(c,day+10*D)
    assert len(slots(alarm))==7
    rec.pause(c,alarm,False,day+11*D)
    assert len(slots(alarm))==8
    edited=slots(alarm)[-1]["id"]
    core.update_task(c,edited,dict(title="仅此一天"))
    rec.edit(c,alarm,dict(title="新系列"),day+11*D)
    rec.ensure(c,date(2025,3,31))
    assert [x["title"] for x in slots(alarm)[:1]+slots(alarm)[7:9]]==["青禾读书会","仅此一天","新系列"]
    assert [t["occurrence_date"] for t in slots(monthly)][-4:]==["2024-12-31","2025-01-31","2025-02-28","2025-03-31"]
    assert all(t["occurrence_date"].endswith("-15") for t in slots(regular))
    assert [t["occurrence_date"] for t in slots(yearly)]==["2024-02-29","2025-02-28"]
    assert rec.ensure(c,date(2025,3,31))==0
    assert len(slots(alarm))==459-4, len(slots(alarm))
    print("4A weekly, monthly, yearly, cutoff, independent completion, pause gap, catch-up, dedup, exceptions OK")
    k=core.create_task(c,dict(title="年末展览",span_start="2023-12-29",start_time="09:00",span_end="2024-01-01",due_at="2024-01-01 00:00"))
    assert core.get_task(c,k)["span_end"]=="2023-12-31"
    assert core.day_sections(c,day)[0][0]["id"]==k and not core.day_sections(c,date(2024,1,1))[0]
    assert core.is_overdue(core.get_task(c,k),datetime(2024,1,1,0,1))
    print("4A cross-year, half-open timed span OK")


def lifecycle(c):
    k=core.create_task(c,dict(title="旧日历",span_start="2023-12-30",span_end="2024-01-02",due_at="2024-01-02 15:00",remind_option="准时"))
    old=records.move(c,k,date(2024,2,27))
    assert core.get_task(c,k)["due_at"]=="2024-03-01 15:00"
    records.undo_move(c,old)
    assert core.get_task(c,k)["remind_at"]=="2024-01-02 15:00"
    token=records.remove(c,k)
    assert not core.due_reminders(c,datetime(2024,1,2,15))
    records.restore(c,[token],datetime(2024,1,1))
    assert core.due_reminders(c,datetime(2024,1,2,15))[0]["id"]==k
    records.move(c,k,None)
    assert not core.is_overdue(core.get_task(c,k))
    core.set_status(c,k,"已完成")
    copy=core.create_task(c,records.duplicate(core.get_task(c,k)))
    assert copy!=k and not core.get_task(c,copy)["completed_at"]
    core.update_task(c,k,{"title":"修订"})
    assert list(records.completed(c))[0]["title"]=="旧日历"
    core.set_status(c,k,"待办")
    assert not list(records.completed(c))
    template=rec.create(c,dict(title="背单词",repeat_time="19:00",end_time="01:30"))
    today=date.today()
    rec.ensure(c,today+D)
    a=core.list_daily_instances(c)[0]
    records.move(c,a["id"],today+D)
    assert len(core.list_daily_instances(c,today+D))==2
    u=records.remove(c,a["id"])
    rec.ensure(c,today+D)
    assert len(core.list_daily_instances(c,today+D))==1
    records.restore(c,[u])
    assert len(core.list_daily_instances(c,today+D))==2
    token=records.remove(c,template)
    assert not core.list_daily_templates(c) and not core.list_daily_instances(c,today+D)
    records.restore(c,[token])
    assert len(core.list_daily_instances(c,today+D))==2
    core.set_status(c,a["id"],"已完成")
    records.purge(c,[records.remove(c,template)])
    assert core.get_task(c,a["id"])["status"]=="已完成"
    now=datetime(2025,1,1)
    token=records.remove(c,k,now)
    for n in (0,29,29):
        assert records.maintain(c,now+n*D)==0
    assert records.maintain(c,now+30*D)==1
    assert not records.trash(c) and core.get_task(c,copy)
    assert c.execute("pragma integrity_check").fetchone()[0]=="ok"
    print("4B completion snapshots, cancel/restore/purge, reminder, move, collision, 30-day guard OK")


if __name__=="__main__":
    with TemporaryDirectory() as root:
        for fn in (rules,lifecycle):
            db=Path(root)/(fn.__name__+".db")
            with closing(core.connect(db)) as c:
                fn(c)
                count=c.execute("select count(*) from tasks").fetchone()[0]
            with closing(core.connect(db)) as c:
                assert c.execute("select count(distinct uid) from tasks").fetchone()[0]==count
