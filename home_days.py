"""Bounded, read-only single-day agenda and desk calendar."""
import calendar
from datetime import date, timedelta
import core

DAY=timedelta(days=1)


def heading(day,today):
    stamp=f"{day.year}年{day.month}月{day.day}日 星期"+"一二三四五六日"[day.weekday()]
    return ("今天" if day==today else ""),stamp


class Schedule:
    def __init__(self,conn):
        self.conn=conn
        self.cache={}
        self.version=None

    def sync(self,today):
        c=self.conn
        version=c.total_changes,c.execute("PRAGMA data_version").fetchone()[0],today
        if self.version!=version:
            self.cache.clear()
            self.version=version

    def month(self,ym):
        if ym not in self.cache:
            c=self.conn
            weeks=calendar.Calendar().monthdatescalendar(*ym)
            first,last=weeks[0][0],weeks[-1][-1]
            days={day:[] for week in weeks for day in week}
            for t in core.home_window(c,first,last):
                start=date.fromisoformat(t["span_start"] or t["due_at"][:10])
                end=date.fromisoformat(t["span_end"]) if t["span_end"] else start
                current=max(first,start)
                while current<=min(last,end):
                    days[current].append(t)
                    current+=DAY
            if len(self.cache)>=3:self.cache.pop(next(iter(self.cache)))
            self.cache[ym]=(weeks,days)
        return self.cache[ym]

    def rows(self,day,today):
        _,days=self.month((day.year,day.month))
        groups=[[],[],[],[]]
        if day==today:groups[2].extend(core.home_undated(self.conn,today))
        for t in days[day]:
            if day==today and not t["repeat_template_id"] and core.is_overdue(t):continue
            groups[core.section_index(t)].append(t)
        groups[3].sort(key=lambda t:(t["span_start"] or t["due_at"][:10],t["repeat_time"] or "23:59",t["repeat_template_id"],t["occurrence_date"]))
        return groups[0]+groups[1],groups[2],groups[3]
