"""Synthetic only. Exercise the same snapshot entry point as the desktop."""
from contextlib import closing
from dataclasses import asdict
from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import core
import records
import recurrence as rec
from agenda_snapshot import capture, interval, reader, DAY, Options


def check(path):
    t = date.today()
    now = datetime.combine(t, time(8, 40))
    with closing(core.connect(path)) as c:
        def read(first=t, last=t, **kwargs):
            return capture(c, first, last, Options(**kwargs), now)

        def one(**kwargs):
            return read(**kwargs).days[0]

        def add(title, **kw):
            return core.create_task(c, dict(title=title, **kw))

        assert not one().sections and not one().memo
        todo = add("无日期", notes="保密附注", source="无人能见", location="禁传地点")
        assert [s.name for s in one().sections] == ["待办事项"]
        assert not read(t + DAY, t + DAY).days[0].sections
        assert len(read(t, t + DAY).days[1].sections) == 0
        assert not one(todos=False).sections
        assert "保密附注" not in repr(read())
        assert "保密附注" in repr(read(notes=True))
        assert "禁传地点" not in json.dumps(asdict(read()), default=str, ensure_ascii=False)
        core.set_status(c, todo, "已完成")
        sec = one().sections[0]
        assert not sec.items and sec.completed == sec.total == 1
        assert one(completed=True).sections[0].items[0].done
        token = records.remove(c, todo)
        assert not one(completed=True).sections
        visit = add("定时", due_at=f"{t} 09:30")
        assert one().sections[0].items[0].time == "09:30"
        assert "逾期事项" not in repr(read(t, t + 4 * DAY, overdue=True))
        records.restore(c, [token])
        series = rec.create(c, dict(title="每日测试", repeat_time="07:30"))
        assert [s.name for s in one().sections] == ["日程", "待办事项", "周期任务"]
        key = c.execute("select id from tasks where repeat_template_id=?", (series,)).fetchone()[0]
        core.set_status(c, key, "已完成")
        assert one().sections[-1].completed == one().sections[-1].total == 1
        assert not one().sections[-1].items
        assert one(completed=True).sections[-1].items[0].done
        rec.pause(c, series, True)
        assert not read(t + DAY, t + DAY).days[0].sections
        rec.pause(c, series, False)
        future = t + 3 * DAY
        def exact_slot(day):
            return next(s for s in rec.projections(c, day, day) if s["occurrence_date"] == str(day))

        slot = exact_slot(future)
        records.remove(c, rec.resolve(c, slot))
        assert "每日测试" not in repr(read(future, future))
        moved = exact_slot(future + DAY)
        records.move(c, rec.resolve(c, moved), future + 2 * DAY)
        pair = read(future + 2 * DAY, future + 2 * DAY).days[0].sections[0]
        assert pair.total == 2 and len({i.detail for i in pair.items}) == 2
        assert "每日测试" not in repr(read(future + DAY, future + DAY))
        add("跨天", span_start=str(t), span_end=str(t + 2 * DAY))
        add("夜间", span_start=str(t), span_end=str(t + DAY), start_time="22:00",
            due_at=f"{t+DAY} 00:00")
        days = read(t - DAY, t + 3 * DAY).days
        assert [i for i, d in enumerate(days) if "跨天" in repr(d)] == [1, 2, 3]
        assert [i for i, d in enumerate(days) if "夜间" in repr(d)] == [1]
        add("过期", due_at=f"{t-DAY} 17:00")
        assert "过期" not in repr(one()) and "过期" in repr(one(overdue=True))
        assert repr(read(t - DAY, t + DAY, overdue=True)).count("过期") == 1
        add("临期", due_at=f"{t} 07:00")
        assert "临期" not in repr(one()) and "临期" in repr(one(overdue=True))
        records.store_memos(c, [dict(title="隐藏", home=False, body="私人信息")])
        assert not one().memo
        for checklist, body in [(False, "甲\n\n乙"), (True, "☑ 早\n☐ 晚")]:
            records.store_memos(c, records.memos(c)[:1] +
                                [dict(title="", home=True, body=body, color="淡绿色", check=checklist)])
            assert one().memo.body == body and one().memo.checklist == checklist
            assert "私人信息" not in repr(one()) and not one(memo=False).memo
            assert sum(bool(d.memo) for d in read(t, t + 6 * DAY).days) == 1
        try:
            one(schedule=False, todos=False, cycles=False, memo=False)
            raise AssertionError("accepted no content")
        except ValueError:
            pass

        leap = date(2032, 2, 29)
        for freq in ("monthly", "yearly", "weekly"):
            rec.create(c, dict(title=freq, repeat_rule=freq, rule_start="2031-12-31",
                               month_no=2, month_day=29 if freq == "yearly" else 31,
                               weekdays=str(leap.isoweekday())))
        assert read(leap, leap).days[0].weekday == "星期日"
        for freq in ("monthly", "yearly", "weekly"):
            assert freq in repr(read(leap, leap))
        assert "monthly" in repr(read(date(2032, 1, 31), date(2032, 1, 31)))
        assert len(read(date(2031, 12, 31), date(2032, 1, 1)).days) == 2
        for n, name in enumerate(("今天", "明天", "未来3天", "未来7天")):
            first, last = interval(name, t)
            assert first == (t + DAY if n == 1 else t) and (last - first).days == (0, 0, 2, 6)[n]
        for start, end in [("2027-02-29", "2027-03-03"), ("2026-10-01", "2026-09-30"),
                           ("2026-01-01", "2026-06-01")]:
            try:
                interval("自定义范围", t, start, end)
                raise AssertionError("invalid range")
            except ValueError:
                pass
        c.commit()
        before = tuple(c.iterdump()), c.total_changes
        with closing(reader(path)) as ro:
            for length in (1, 7, 30, 92):
                for _ in range(3):
                    end = t + (length - 1) * DAY
                    assert read(t, end) == capture(ro, t, end, now=now)
            assert ro.total_changes == 0
        assert (tuple(c.iterdump()), c.total_changes) == before
        print("T01–28 OK. Every table unchanged, no extra writes", len(before[0]))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp) / "模拟 日程.db")
