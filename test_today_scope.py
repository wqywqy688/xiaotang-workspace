from datetime import date,timedelta
from contextlib import closing
import tempfile
from pathlib import Path
import core,home_days,records

if __name__=="__main__":
    day=date.today()
    with tempfile.TemporaryDirectory() as t,closing(core.connect(Path(t)/"today.db")) as c:
        def ids():
            rows=[x["id"] for x in core.list_today(c)]
            assert len(rows)==len(set(rows))
            return set(rows)
        a=records.quick(c,"无日期")
        b=core.create_task(c,dict(title="跨日",span_start=str(day-timedelta(days=1)),span_end=str(day+timedelta(days=1))))
        late=core.create_task(c,dict(title="逾期",due_at=str(day-timedelta(days=1))+" 11:00"))
        rule=core.create_daily_template(c,dict(title="朗读",repeat_time="18:00"))
        core.ensure_daily_instances(c)
        k=core.list_daily_instances(c)[0]["id"]
        assert ids()=={a,b,k,late}
        assert all(x["id"]!=a for x in core.list_today(c,day+timedelta(days=1)))
        assert a in {x["id"] for x in home_days.Schedule(c).rows(day,day)[1]}
        core.set_status(c,a,"已完成")
        assert ids()=={a,b,k,late}
        ticket=records.remove(c,a)
        assert ids()=={b,k,late}
        records.restore(c,[ticket])
        assert ids()=={a,b,k,late}
        print("today: undated, schedule, overdue, unique instance, completed, removed, restored OK")
