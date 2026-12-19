"""One immutable, display-only projection of the local calendar. No GUI or writes."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
import sqlite3

import core
import records
import recurrence

DAY = timedelta(days=1)
MAX_DAYS = 92
PRESETS = ("今天", "明天", "未来3天", "未来7天", "自定义日期", "自定义范围")
NAMES = ("日程", "待办事项", "周期任务", "逾期事项")


@dataclass(frozen=True)
class Options:
    schedule: bool = True
    todos: bool = True
    cycles: bool = True
    memo: bool = True
    overdue: bool = False
    completed: bool = False
    notes: bool = False
    category: bool = False
    timestamp: bool = True


@dataclass(frozen=True)
class Item:
    title: str
    status: str
    time: str = ""
    detail: str = ""
    notes: str = ""
    category: str = ""
    projected: bool = False

    @property
    def done(self):
        return self.status == "已完成"


@dataclass(frozen=True)
class Section:
    name: str
    items: tuple[Item, ...]
    total: int
    completed: int


@dataclass(frozen=True)
class Memo:
    title: str
    body: str
    color: str
    checklist: bool


@dataclass(frozen=True)
class Daily:
    day: date
    sections: tuple[Section, ...]
    memo: Memo | None = None

    @property
    def weekday(self):
        return "星期" + "一二三四五六日"[self.day.weekday()]


@dataclass(frozen=True)
class Snapshot:
    generated: datetime
    days: tuple[Daily, ...]
    options: Options
    version: int = 1


def validate(first, last):
    if first > last:
        raise ValueError("结束日期不能早于开始日期")
    if first == date.min or last >= date.max - DAY:
        raise ValueError("日期超出可用日历范围")
    if (last - first).days >= MAX_DAYS:
        raise ValueError(f"每次最多 {MAX_DAYS} 天，请分段导出")
    return first, last


def interval(preset, today, start="", end=""):
    if preset in PRESETS[:4]:
        first = today + DAY if preset == "明天" else today
        return validate(first, first + DAY * {"未来3天": 2, "未来7天": 6}.get(preset, 0))
    try:
        first = date.fromisoformat(start.strip())
        last = date.fromisoformat(end.strip()) if preset == PRESETS[-1] else first
    except ValueError:
        raise ValueError("请输入有效日期，格式为 YYYY-MM-DD") from None
    return validate(first, last)


def reader(path):
    # core.connect also maintains/migrates a database. Never use it for previews.
    conn = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def _memo(c):
    for r in records.memos(c):
        if r.get("home") and (r.get("body") or r.get("title")):
            return Memo(r.get("title", ""), r.get("body", ""), r.get("color", ""), bool(r.get("check")))


def _item(t, group, day, opts):
    stamp = t["due_at"] or ""
    start = t["span_start"] or stamp[:10]
    at = t["start_time"] or t["repeat_time"] or ""
    details = []
    if group == 3:
        details.append("原定 " + recurrence.plan(t))
    elif t["span_end"] and t["span_end"] != start:
        details.append(recurrence.plan(t))
        if start != str(day) or not at:
            at = "跨日"
    elif group == 0:
        if not at:
            at = stamp[11:] if stamp and not t["day_only"] else "全天"
        elif stamp and stamp[11:] != at and not t["day_only"]:
            details.append(("至次日 " if stamp[:10] > start else "至 ") + stamp[11:])
    if group == 2:
        if at and at != "跨日":
            details.append(at + (" – " + t["end_time"] if t["end_time"] else ""))
        if t["occurrence_date"] and t["occurrence_date"] != start:
            details.append("原计划 " + t["occurrence_date"])
    if t["status"] in ("已暂停", "进行中"):
        details.append(t["status"])
    return Item(t["title"], t["status"], at if group == 0 else "", "  ·  ".join(details),
                t["notes"] if opts.notes else "", t["kind"] if opts.category else "",
                bool(t.get("preview")))


def capture(c, first, last, opts=Options(), now=None):
    """Pin all reads to one SQLite view, even with concurrent commits on another connection."""
    validate(first, last)
    if not any((opts.schedule, opts.todos, opts.cycles, opts.memo, opts.overdue)):
        raise ValueError("请至少选择一项导出内容")
    now = now or datetime.now()
    c.execute("SAVEPOINT agenda_read")
    try:
        return _collect(c, first, last, opts, now)
    finally:
        c.execute("RELEASE agenda_read")


def _collect(c, first, last, opts, now):
    today = now.date()
    days = {first + i * DAY: [[] for _ in NAMES] for i in range((last - first).days + 1)}
    enabled = (opts.schedule, opts.todos, opts.cycles, opts.overdue)
    budget = 1_000_000
    count = 0

    def add(day, group, t):
        nonlocal budget, count
        if not enabled[group]:
            return
        count += 1
        budget -= len(t["title"]) + (len(t["notes"]) if opts.notes else 0)
        if count > 20000 or budget < 0:
            raise ValueError("内容过多，请缩小日期范围或关闭备注")
        days[day][group].append(t)

    if today in days and opts.todos:
        for t in core.home_undated(c, today):
            add(today, 1, t)
    if any(enabled[:3]):
        for t in core.home_window(c, first, last):
            index = core.section_index(t)
            group = (0, 0, 1, 2)[index]
            start = date.fromisoformat(t["span_start"] or t["due_at"][:10])
            end = date.fromisoformat(t["span_end"]) if t["span_end"] else start
            day = max(start, first)
            while day <= min(end, last):
                # The desk moves expired ordinary items out of today's regular lists.
                if not (group != 2 and day == today and core.is_overdue(t, now)):
                    add(day, group, t)
                day += DAY
    if today in days and opts.overdue:
        # Historical days already in this export keep their own dated rows.
        for row in c.execute("""SELECT * FROM active_tasks WHERE repeat_rule=''
                AND repeat_template_id IS NULL AND (due_at IS NOT NULL OR span_end > span_start)
                ORDER BY due_at,id"""):
            t = dict(row)
            if not core.is_overdue(t, now):
                continue
            start = t["span_start"] or t["due_at"][:10]
            end = t["span_end"] or start
            shown = enabled[(0, 0, 1)[core.section_index(t)]]
            if not (shown and start < str(today) and end >= str(first)):
                add(today, 3, t)

    memo = _memo(c) if opts.memo else None
    if memo and len(memo.title) + len(memo.body) > budget:
        raise ValueError("便利贴内容过长，请缩短内容后再导出")
    result = []
    for day, groups in days.items():
        groups[0].sort(key=lambda t: core.section_index(t))
        groups[2].sort(key=lambda t: (t["span_start"] or t["due_at"][:10], t["repeat_time"] or "23:59",
                                      t["repeat_template_id"], t["occurrence_date"]))
        sections = []
        for index, rows in enumerate(groups):
            if rows:
                visible = tuple(_item(t, index, day, opts) for t in rows
                                if opts.completed or t["status"] != "已完成")
                sections.append(Section(NAMES[index], visible, len(rows),
                                        sum(t["status"] == "已完成" for t in rows)))
        result.append(Daily(day, tuple(sections), memo if day == first else None))
    return Snapshot(now, tuple(result), opts)
