from datetime import date,timedelta
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import core,records,recurrence as rec


def stale(c,token):
    before=list(c.execute("select * from tasks order by id"))
    try:
        records.undo_move(c,token)
    except ValueError:
        assert before==list(c.execute("select * from tasks order by id"))
    else:
        raise AssertionError("expired undo accepted")


def check(c):
    day=date.today()
    tomorrow=day+timedelta(days=1)
    def create():
        return core.create_task(c,dict(title="安排",due_at=str(day)+" 15:00",remind_option="准时"))
    for edit in [{},{"title":"更新"},{"notes":"新备注"},{"kind":core.KINDS[-1]},
                 dict(importance=87,urgency=13,urgency_mode="manual",minutes=86,source="来源",location="会场")]:
        k=create()
        undo=records.move(c,k,tomorrow)
        if edit:core.update_task(c,k,edit)
        records.undo_move(c,undo)
        row=core.get_task(c,k)
        assert all(row[f]==v for f,v in edit.items())
        assert row["due_at"]==row["remind_at"]==str(day)+" 15:00"
        stale(c,undo)
    k=create()
    first=records.move(c,k,tomorrow)
    second=records.move(c,k,tomorrow+timedelta(days=1))
    stale(c,first)
    records.undo_move(c,second)
    stale(c,first)
    for mutate in [lambda k:core.update_task(c,k,dict(due_at=str(day)+" 12:00")),
                   lambda k:core.update_task(c,k,dict(remind_option="不提醒")),
                   lambda k:core.set_status(c,k,"已完成"),lambda k:records.remove(c,k),
                   lambda k:core.mark_notified(c,[k])]:
        k=create()
        undo=records.move(c,k,tomorrow)
        mutate(k)
        stale(c,undo)
    k=create()
    undo=records.move(c,k,None)
    with patch.object(records,"monotonic",return_value=10**12):stale(c,undo)
    k=core.create_task(c,dict(title="跨年",span_start="2026-12-31",span_end="2027-01-02",
                              due_at="2027-01-02 11:30",start_time="10:00"))
    before=core.get_task(c,k)
    undo=records.move(c,k,date(2028,2,28))
    assert core.get_task(c,k)["due_at"]=="2028-03-01 11:30"
    records.undo_move(c,undo)
    assert all(core.get_task(c,k)[f]==before[f] for f in records.MOVE_FIELDS)
    rule=rec.create(c,dict(title="晨读",repeat_time="08:00",remind_option="准时"))
    rec.ensure(c,tomorrow)
    one=core.list_daily_instances(c,day)[0]
    other=core.list_daily_instances(c,tomorrow)[0]
    undo=records.move(c,one["id"],tomorrow)
    assert len(core.list_daily_instances(c,tomorrow))==2
    core.update_task(c,one["id"],{"notes":"保留"})
    records.undo_move(c,undo)
    after=core.get_task(c,one["id"])
    assert after["notes"]=="保留" and after["exception"]==1
    assert all(after[f]==one[f] for f in records.MOVE_FIELDS)
    assert core.get_task(c,other["id"])==other and core.get_task(c,rule)["title"]=="晨读"
    undo=records.move(c,one["id"],tomorrow)
    records.remove(c,one["id"])
    stale(c,undo)
    print("move: fields, state, time, stale, expiry, re-entry, spans, single occurrence, collision & deletion OK")


if __name__=="__main__":
    with TemporaryDirectory() as t,closing(core.connect(Path(t)/"test.db")) as c:
        check(c)
