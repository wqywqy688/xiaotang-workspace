"""Controlled clocks, real SQLite and restart. No changes to Windows time."""
from datetime import date, datetime, timedelta
from pathlib import Path
import tempfile
from contextlib import closing
import core, records, recurrence as rec

D = timedelta(minutes=10)
now = datetime(2026,12,31,23,55)


def run(path, case):
    c = core.connect(path)
    try:
        rule = rec.create(c,dict(title="夜读",repeat_time="23:55",remind_option="准时"),now.date())
        rec.ensure(c,now.date())
        original = core.list_daily_instances(c,now.date())[0]
        k = original["id"]
        assert [x["id"] for x in core.due_reminders(c,now)]==[k]
        core.mark_notified(c,[k])
        assert core.snooze(c,k,now)=="2027-01-01 00:05"
        assert not core.due_reminders(c,now+D-timedelta(seconds=1))
        if case=="restart":
            c.close()
            c=core.connect(path)
        elif case=="done":core.set_status(c,k,"已完成")
        elif case=="delete":records.remove(c,rule)
        elif case=="skip":records.remove(c,k)
        elif case=="pause":rec.pause(c,rule,True,now.date())
        elif case=="edit":core.update_task(c,k,dict(due_at="2027-01-01 03:55",start_time=""))
        elif case=="notes":core.update_task(c,k,dict(notes="保留"))
        if case in ("restart","notes","repeat"):
            for n in range(1,4):
                at=now+D*n
                due=core.due_reminders(c,at)
                assert [x["id"] for x in due]==[k]
                assert all(due[0][f]==original[f] for f in ("due_at","completed_at","occurrence_date","uid"))
                core.mark_notified(c,[k])
                assert not core.due_reminders(c,at)
                if n<3:core.snooze(c,k,at)
        else:
            assert not core.due_reminders(c,now+D),case
        assert not core.due_reminders(c,now+timedelta(days=3))
        print(case,"OK")
    finally:c.close()


def advance(c):
    day=date(2026,12,31)
    rec.create(c,dict(title="晚读",repeat_time="23:55",remind_option="提前30分钟"),day-timedelta(days=20))
    rec.ensure(c,day)
    early=now-timedelta(minutes=30)
    due=core.due_reminders(c,early)
    assert len(due)==1
    k=due[0]["id"]
    core.mark_notified(c,[k])
    core.snooze(c,k,early)
    assert [x["id"] for x in core.due_reminders(c,early+D)]==[k]
    core.mark_notified(c,[k])
    core.snooze(c,k,now)
    assert not core.due_reminders(c,now+D+timedelta(minutes=31))
    core.mark_notified(c,[k])  # isolate the ordinary case before rewinding the test clock
    normal=core.create_task(c,dict(title="普通待办",due_at="2026-12-31 23:55",remind_option="准时"))
    core.snooze(c,normal,now)
    assert [x["id"] for x in core.due_reminders(c,now+D)]==[normal]
    print("advance, history, grace expiry, ordinary OK")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as t:
        for case in ("restart","repeat","notes","edit","done","delete","skip","pause"):
            run(Path(t)/(case+".db"),case)
        with closing(core.connect(Path(t)/"advance.db")) as c:advance(c)
