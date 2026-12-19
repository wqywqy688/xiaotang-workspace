"""Civil dates and validation shared by create, copy and edit. No Tk state here."""
import calendar
from datetime import date, datetime, timedelta
import re

import core
import priority
import recurrence as rec


class Invalid(ValueError):
    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


def day(value, field="end"):
    value = value.strip().replace("/", "-").replace(".", "-")
    if not value:
        return ""
    try:
        result = datetime.strptime(value, "%Y-%m-%d").date()
        if not 1900 <= result.year <= 9998:
            raise ValueError
        return str(result)
    except ValueError:
        raise Invalid(field, "请填写有效日期，如 2028-02-29（1900 至 9998 年）")


def time(value, field):
    if not value.strip():
        return ""
    if not re.fullmatch(r"\d{1,2}[:：]\d{2}", value.strip()):
        raise Invalid(field, "请用小时和分钟填写，如 09:05")
    try:
        return rec.clock(value)
    except ValueError:
        raise Invalid(field, "时间范围为 00:00 至 23:59")


def shift_date(value, part, steps):
    if part == "day":
        return min(date(9998,12,31),max(date(1900,1,1),value+timedelta(days=steps)))
    year,month = core.add_month(value.year,value.month,steps*(12 if part=="year" else 1))
    if not 1900<=year<=9998:
        return value
    return date(year,month,min(value.day,calendar.monthrange(year,month)[1]))


def pretty(stamp, base=""):
    if not stamp:
        return ""
    y,m,d=stamp.split("-")
    return ("" if base.startswith(y) else y+"年")+str(int(m))+"月"+str(int(d))+"日"


def interval(start, at, end, until):
    if not start and not end:
        return "未设置日期和时间"
    if start and start==end:
        return pretty(start)+("  "+at if at else "")+((" — " if at else "  ")+until if until else "")
    left=(pretty(start)+" "+at).strip()
    right=(pretty(end,start)+" "+until).strip()
    return " 至 ".join(x for x in (left,right) if x)


def ordinary(values, old=None):
    start=day(values["span_start_var"],"start")
    at=time(values["start_time"],"start")
    end=day(values["due_date_var"])
    until=time(values["due_time_var"],"end")
    if at and not start:
        raise Invalid("start","请先选择开始日期")
    if until and not end:
        raise Invalid("end","请先选择结束日期")
    if start and end and (end<start or (start==end and until and at>until)):
        raise Invalid("end","结束时间不能早于开始时间")
    if old and old.get("repeat_template_id") and not end:
        raise Invalid("end","请保留本次执行的日期")
    # v4 stores a date-only deadline as the end of that civil day, with an explicit flag.
    due = end+" "+(until or "23:59") if end else None
    legacy=day(values["span_end_var"],"range")
    if legacy and not start:
        raise Invalid("range","请补充开始日期或清空显示范围")
    if legacy and legacy<start:
        raise Invalid("range","日历显示末日不能早于开始日期")
    occupied=(legacy or end or start) if start else ""
    display=interval(start,at,end,until)
    if legacy and legacy!=end:
        display=interval(start,at,legacy,"")+("  ·  截止 "+interval("","",end,until) if end else "")
    if values["remind_var"]!="不提醒" and not (at or until):
        raise Invalid("reminder","请先设置开始或结束的具体时刻")
    return dict(span_start=start or None,span_end=occupied or None,due_at=due,start_time=at,
                day_only=int(bool(end and not until))),display,due


def repeating(values, weekdays, today=None):
    freq=next(k for k,v in rec.LABELS.items() if v==values["repeat"])
    begin=day(values["due_date_var"],"rule")
    at=time(values["due_time_var"],"rule_time")
    end=time(values["finish_time"],"rule_time")
    if not begin:
        raise Invalid("rule","请选择周期起始日期")
    if end and not at:
        raise Invalid("rule_time","请同时填写执行时刻")
    if freq=="weekly" and not weekdays:
        raise Invalid("pattern","请至少选择一个星期几")
    until=""
    if values["forever"]=="指定日期结束":
        until=day(values["until"],"limit")
        if not until or until<begin:
            raise Invalid("limit","请选择不早于起始日的重复截止日期")
    try:
        rule=rec.rule(dict(repeat_rule=freq,rule_start=begin,rule_until=until,repeat_time=at,
                           end_time=end,weekdays=weekdays,month_no=values["month_num"],
                           month_day=values["day_num"]))
    except ValueError as exc:
        raise Invalid("pattern",str(exc))
    if values["status_var"] not in ("待处理","待办","已暂停"):
        raise Invalid("repeat","系列仅可启用或暂停，请在执行日标记完成")
    if values["remind_var"]!="不提醒" and not at:
        raise Invalid("reminder","周期提醒需要执行时刻")
    if not next(rec.dates(rule,date.fromisoformat(begin),date.max),None):
        raise Invalid("limit","起止范围内没有符合规则的日期")
    first=next(rec.dates(rule,today or date.today(),date.max),None)
    if first and end and end<=at:
        first+=timedelta(days=1)
    due=str(first)+" "+(end or at or "23:59") if first else None
    return rule,rec.summary(rule),due


def automatic(due, minutes, new, now=None):
    now=(now or datetime.now()).replace(microsecond=0,second=0)
    score,_=priority.evaluate(due,minutes,now)
    if not due:
        return score,"不紧急 · 未设置截止时间"
    delta=int((datetime.fromisoformat(due)-now).total_seconds()/60)
    if delta<0:
        return score,"紧急 · 所选截止时间已过" if new else "紧急 · 已逾期"
    free=delta-minutes-priority.PREP
    if free<0:
        return score,"紧急 · 预留耗时与准备时间后，时间不足"
    remaining=f"{free//1440} 天 {free%1440//60} 小时" if free>=1440 else (
        f"{free//60} 小时 {free%60} 分" if free>=60 else f"{free} 分钟")
    return score,("紧急" if score>=50 else "不紧急")+" · 可用时间约 "+remaining


def explanation():
    a,b,c=(limit for limit,_ in priority.LIMITS)
    return (f"只调整紧急程度，不改变重要程度。\n"
            f"距截止时间减去预计耗时和 {priority.PREP} 分钟准备时间，\n"
            "就是可用时间。耗时留空按 0 分钟算。\n\n"
            f"紧急　　逾期或最多剩 {a} 分钟，立即处理。\n"
            f"　　　　超过 {a} 分钟至 {b//60} 小时，尽快处理。\n"
            f"不紧急　超过 {b//60} 小时至 {c//60} 小时，近期处理。\n"
            "　　　　更久或无截止时间，无需着急。\n\n"
            "随时间和安排更新。点紧急程度或「手动设置」\n"
            "即可锁定，点「自动判断」恢复。")
