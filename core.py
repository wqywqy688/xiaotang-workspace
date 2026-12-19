from __future__ import annotations

import csv
import safe_files
import json
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

from functools import lru_cache
from typing import NamedTuple
from lunar_python import Solar

import priority
import migration
import records
import recurrence as cycles
APP_NAME = "小棠工作台"
STATUSES = ["待办", "进行中", "已完成", "已暂停", "已归档"]
BASE_KINDS = KINDS = ["会议", "领导交办", "工作下达", "规定动作", "其他"]
KINDS=BASE_KINDS.copy()
REMIND_OPTIONS = ["不提醒", "准时", "提前15分钟", "提前30分钟", "提前1小时", "提前1天"]
REMIND_OFFSETS = {
    "不提醒": None,
    "准时": 0,
    "提前15分钟": 15,
    "提前30分钟": 30,
    "提前1小时": 60,
    "提前1天": 1440,
}
DEFAULT_REMIND = "提前30分钟"
TIME_FMT = "%Y-%m-%d %H:%M"
TODAY_FMT = "%Y-%m-%d"
IMPORTANCE_THRESHOLD = 50
URGENCY_THRESHOLDS = {"立即处理": 80, "尽快处理": 50, "近期处理": 25, "无需着急": 0}
URGENCY_TEXT_VALUES = {"立即处理": 90, "尽快处理": 65, "近期处理": 37, "无需着急": 12}
IMPORTANCE_TEXT_VALUES = {"重要": 75, "一般": 25}
IMPORTANCE_CHOICES = ["重要", "一般"]
URGENCY_CHOICES = ["立即处理", "尽快处理", "近期处理", "无需着急"]
COMPLETION_STATES = ["待完成", "已完成", "已逾期"]
DEFAULT_SPAN_COLOR = "#2F6B7A"

LUNAR_MONTHS = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "腊月"]
LUNAR_DAYS = [
    "",
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]
LUNAR_FESTIVALS = {
    (1, 1): "春节",
    (1, 15): "元宵",
    (5, 5): "端午",
    (8, 15): "中秋",
}
SOLAR_FESTIVALS = {
    (1, 1): "元旦",
    (5, 1): "劳动节",
    (10, 1): "国庆节",
}


def now_str() -> str:
    return datetime.now().strftime(TIME_FMT)


def today_str() -> str:
    return date.today().strftime(TODAY_FMT)


_DATA_DIR: Path | None = None


def _is_writable_dir(path: Path) -> bool:
    from tempfile import TemporaryFile
    try:
        path.mkdir(parents=True, exist_ok=True)
        with TemporaryFile(dir=path):
            return True
    except OSError:
        return False


def _candidate_data_dirs() -> list[Path]:
    # No roaming or machine-wide fallback. An explicit development root is exclusive.
    override = os.environ.get("XIAOTANG_DATA_DIR")
    base = os.environ.get("LOCALAPPDATA")
    if override:
        return [Path(override)]
    return [Path(base or Path.home()) / "XiaotangWorkspace"]


def _select_data_dir(candidates: list[Path]) -> Path:
    # Prefer a writable directory that already contains data, so a fallback
    # database is not abandoned if the usual AppData location becomes writable later.
    for candidate in candidates:
        if (candidate / "workspace.db").exists() and _is_writable_dir(candidate):
            return candidate
    for candidate in candidates:
        if _is_writable_dir(candidate):
            return candidate
    return candidates[0]


def data_dir() -> Path:
    global _DATA_DIR
    if _DATA_DIR is None:
        _DATA_DIR = _select_data_dir(_candidate_data_dirs())
    return _DATA_DIR


def default_db_path() -> Path:
    return data_dir() / "workspace.db"


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else default_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        if conn.execute("PRAGMA user_version").fetchone()[0] > migration.SCHEMA_VERSION:
            raise ValueError("数据库版本高于当前版本，请使用对应的新版本打开。")
        migration.snapshot_before_upgrade(conn,path)
        init_db(conn)
        records.maintain(conn)
        custom=json.loads(get_setting(conn,"categories","{}"))
        KINDS[:]=list(custom) or BASE_KINDS
        if "未分类" not in KINDS:KINDS.append("未分类")
        for row in conn.execute("SELECT DISTINCT kind FROM active_tasks"):
            if row[0] and row[0] not in KINDS:KINDS.append(row[0])
    except Exception:
        conn.close()
        raise
    return conn


SCHEMA_VERSION = migration.SCHEMA_VERSION


def _ensure_task_columns(conn: sqlite3.Connection) -> None:
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()}
    additions = {
        "repeat_rule": "TEXT NOT NULL DEFAULT ''",
        "repeat_template_id": "INTEGER",
        "repeat_time": "TEXT NOT NULL DEFAULT ''",
        "occurrence_date": "TEXT NOT NULL DEFAULT ''",
        "span_start": "TEXT",
        "span_end": "TEXT",
        "span_color": "TEXT",
    }
    for name, definition in additions.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE tasks ADD COLUMN {name} {definition}")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        BEGIN;
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT '其他',
            status TEXT NOT NULL DEFAULT '待办',
            source TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            due_at TEXT,
            remind_option TEXT NOT NULL DEFAULT '提前30分钟',
            remind_at TEXT,
            importance INTEGER NOT NULL DEFAULT 50 CHECK (importance BETWEEN 0 AND 100),
            urgency INTEGER NOT NULL DEFAULT 50 CHECK (urgency BETWEEN 0 AND 100),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            completed_at TEXT,
            notified INTEGER NOT NULL DEFAULT 0,
            repeat_rule TEXT NOT NULL DEFAULT '',
            repeat_template_id INTEGER,
            repeat_time TEXT NOT NULL DEFAULT '',
            occurrence_date TEXT NOT NULL DEFAULT '',
            span_start TEXT,
            span_end TEXT,
            span_color TEXT
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS daily_skips (
            template_id INTEGER NOT NULL,
            occurrence_date TEXT NOT NULL,
            PRIMARY KEY (template_id, occurrence_date)
        );
        """
    )
    _ensure_task_columns(conn)
    for statement in """
        CREATE INDEX IF NOT EXISTS idx_tasks_due_at ON tasks(due_at);
        CREATE INDEX IF NOT EXISTS idx_tasks_remind_at ON tasks(remind_at);
        CREATE INDEX IF NOT EXISTS idx_tasks_repeat ON tasks(repeat_template_id, occurrence_date);
        CREATE INDEX IF NOT EXISTS idx_tasks_span ON tasks(span_start, span_end);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_repeat_unique
            ON tasks(repeat_template_id, occurrence_date)
            WHERE repeat_template_id IS NOT NULL AND occurrence_date != '';
        """.split(";"):
        if statement.strip():conn.execute(statement)
    migration.upgrade(conn)
    priority.refresh(conn)
    conn.commit()


def get_setting(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()


def as_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def normalize_int(value: Any, default: int = 50) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return default


def parse_due_input(due_date: str, due_time: str = "") -> str | None:
    """Combine the date/time fields used by the dialog into a stored timestamp.

    Accepts YYYY-MM-DD or YYYY/MM/DD. A date without a time defaults to 17:00.
    """
    date_text = (due_date or "").strip()
    if not date_text:
        return None
    time_text = (due_time or "").strip() or "17:00"
    cleaned_date = date_text.replace("/", "-").replace(".", "-")
    cleaned_time = time_text.replace("：", ":").strip()
    if len(cleaned_time) == 5:
        cleaned_time = f"{cleaned_time}:00"
    try:
        dt = datetime.strptime(f"{cleaned_date} {cleaned_time}", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            dt = datetime.strptime(f"{cleaned_date} {cleaned_time}", "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise ValueError("日期格式应为 YYYY-MM-DD，时间格式应为 HH:MM") from exc
    return dt.strftime(TIME_FMT)


def combine_due(due_date: str, due_time: str = "") -> str | None:
    try:
        return parse_due_input(due_date, due_time)
    except ValueError:
        return None


def split_due(due_at: str | None) -> tuple[str, str]:
    if not due_at:
        return "", ""
    try:
        dt = datetime.strptime(due_at, TIME_FMT)
        return dt.strftime(TODAY_FMT), dt.strftime("%H:%M")
    except ValueError:
        return "", ""


def remind_at_for(due_at: str | None, option: str) -> str | None:
    if not due_at or option not in REMIND_OFFSETS or REMIND_OFFSETS[option] is None:
        return None
    try:
        due_dt = datetime.strptime(due_at, TIME_FMT)
    except ValueError:
        return None
    remind_dt = due_dt - timedelta(minutes=REMIND_OFFSETS[option])
    return remind_dt.strftime(TIME_FMT)


def format_due(due_at: str | None) -> str:
    if not due_at:
        return "无期限"
    try:
        dt = datetime.strptime(due_at, TIME_FMT)
    except ValueError:
        return due_at
    return dt.strftime("%Y-%m-%d %H:%M")


def format_date_full(value: date | datetime | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime(TODAY_FMT)
    return str(value)[:10]


def format_task_due(task: dict[str, Any]) -> str:
    if task.get("span_start"):
        return cycles.plan(task)
    if task.get("day_only") or (task.get("repeat_template_id") and not task.get("repeat_time")):
        day = (task.get("due_at") or "")[:10] or task.get("occurrence_date")
        return f"{day} 全天"
    return format_due(task.get("due_at"))


def importance_label(value: Any) -> str:
    return "重要" if normalize_int(value) >= IMPORTANCE_THRESHOLD else "一般"


def urgency_label(value: Any) -> str:
    score = normalize_int(value)
    if score >= URGENCY_THRESHOLDS["立即处理"]:
        return "立即处理"
    if score >= URGENCY_THRESHOLDS["尽快处理"]:
        return "尽快处理"
    if score >= URGENCY_THRESHOLDS["近期处理"]:
        return "近期处理"
    return "无需着急"


def is_overdue(task: dict[str, Any], now: datetime | None = None) -> bool:
    if task.get("status") in ("已完成","已归档","已暂停") or task.get("deleted_id"):
        return False
    due = cycles.deadline(task)
    return bool(due and due < (now or datetime.now()).strftime(TIME_FMT))


def completion_state(task: dict[str, Any], now: datetime | None = None) -> str:
    if task.get("status") == "已完成":
        return "已完成"
    if is_overdue(task, now):
        return "已逾期"
    return "待完成"


def task_labels(task: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    return {
        "kind": task.get("kind", "其他"),
        "importance": importance_label(task.get("importance", 50)),
        "urgency": urgency_label(task.get("urgency", 50)),
        "completion": completion_state(task, now),
        "is_overdue": is_overdue(task, now),
    }


def get_task(conn: sqlite3.Connection, task_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM active_tasks WHERE id = ?", (task_id,)).fetchone()
    return as_dict(row)


def _normalize_span(payload: dict[str, Any]) -> dict[str, str | None]:
    start_raw = payload.get("span_start")
    end_raw = payload.get("span_end")
    start = str(start_raw).strip() if start_raw is not None else ""
    end = str(end_raw).strip() if end_raw is not None else ""
    if not start and not end:
        color=payload.get("span_color")
        if color and not re.fullmatch(r"#[0-9a-fA-F]{6}",color):
            raise ValueError("色标无效")
        return {"span_start": None, "span_end": None, "span_color": color if color and color!=DEFAULT_SPAN_COLOR else None}
    if not start or not end:
        raise ValueError("时间段需要同时填写开始日期和结束日期")
    try:
        start_date = datetime.strptime(start, TODAY_FMT).date()
        end_date = datetime.strptime(end, TODAY_FMT).date()
    except ValueError as exc:
        raise ValueError("时间段日期格式应为 YYYY-MM-DD") from exc
    if end_date < start_date:
        raise ValueError("时间段结束日期不能早于开始日期")
    color = str(payload.get("span_color") or "").strip() or DEFAULT_SPAN_COLOR
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("时间段颜色格式无效")
    return {"span_start": start, "span_end": end, "span_color": color}


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title", "")).strip()
    if not title:
        raise ValueError("事项标题不能为空")
    kind = payload.get("kind", "其他")
    status = payload.get("status", "待办")
    if kind not in KINDS:
        kind = '未分类' if '未分类' in KINDS else '其他'
    if status == "待处理":
        status = "待办"
    if status not in STATUSES:
        status = "待办"
    due_at = payload.get("due_at")
    if due_at:
        try:
            due_at = datetime.strptime(str(due_at), TIME_FMT).strftime(TIME_FMT)
        except ValueError:
            raise ValueError("截止时间格式无效")
    else:
        due_at = None
    remind_option = payload.get("remind_option", DEFAULT_REMIND)
    if remind_option not in REMIND_OPTIONS:
        remind_option = DEFAULT_REMIND
    if not due_at and not (payload.get("span_start") and payload.get("start_time")):
        remind_option = "不提醒"
    remind_at = remind_at_for(due_at, remind_option)
    span = _normalize_span(payload)
    start=cycles.clock(payload.get("start_time"))
    if span["span_start"] and due_at:
        if due_at.endswith(" 00:00") and span["span_start"]<due_at[:10]==span["span_end"]:
            span["span_end"]=str(date.fromisoformat(due_at[:10])-timedelta(days=1))
        if start and span["span_start"]+" "+start>due_at:
            raise ValueError("结束时间不能早于开始时间")
    if start and span["span_start"]:
        remind_at=remind_at_for(span["span_start"]+" "+start,remind_option)
    return {
        "title": title,
        "kind": kind,
        "status": status,
        "source": str(payload.get("source", "")).strip(),
        "location": str(payload.get("location", "")).strip(),
        "due_at": due_at,
        "remind_option": remind_option,
        "remind_at": remind_at,
        "importance": normalize_int(payload.get("importance", 25)),
        "urgency": normalize_int(payload.get("urgency", 12)),
        "notes": str(payload.get("notes", "")).strip(),
        **span,
    }


def create_task(conn: sqlite3.Connection, payload: dict[str, Any]) -> int:
    data = _normalize_payload(payload)
    now = now_str()
    completed_at = now if data["status"] == "已完成" else None
    cur = conn.execute(
        """
        INSERT INTO tasks (title, kind, status, source, location, due_at, remind_option, remind_at,
                           importance, urgency, notes, created_at, updated_at, completed_at, notified,
                           span_start, span_end, span_color)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
        """,
        (
            data["title"], data["kind"], data["status"], data["source"], data["location"],
            data["due_at"], data["remind_option"], data["remind_at"], data["importance"],
            data["urgency"], data["notes"], now, now, completed_at,
            data["span_start"], data["span_end"], data["span_color"],
        ),
    )
    conn.execute("UPDATE tasks SET start_time=?,day_only=? WHERE id=?",
                 (cycles.clock(payload.get("start_time")),int(bool(payload.get("day_only"))),cur.lastrowid))
    priority.save(conn,cur.lastrowid,data,payload)
    if completed_at: records.snapshot(conn,cur.lastrowid)
    conn.commit()
    return int(cur.lastrowid)


def update_task(conn: sqlite3.Connection, task_id: int, payload: dict[str, Any]) -> None:
    existing = get_task(conn, task_id)
    if not existing:
        raise ValueError("事项不存在")
    effective = {**existing, **payload}
    data = _normalize_payload(effective)
    if all(existing[k]==data[k] for k in ("due_at","remind_option","span_start")) and effective.get("start_time")==existing["start_time"]:
        data["remind_at"]=existing["remind_at"]
    completed_at = existing.get("completed_at")
    if data["status"] == "已完成" and existing.get("status") != "已完成":
        completed_at = now_str()
    elif data["status"] != "已完成":
        completed_at = None
    conn.execute(
        """
        UPDATE tasks
        SET title = ?, kind = ?, status = ?, source = ?, location = ?, due_at = ?,
            remind_option = ?, remind_at = ?, importance = ?, urgency = ?, notes = ?,
            updated_at = ?, completed_at = ?, notified = CASE WHEN remind_at IS ? AND due_at IS ? AND remind_option IS ? THEN notified ELSE 0 END,
            span_start = ?, span_end = ?, span_color = ?
        WHERE id = ?
        """,
        (
            data["title"], data["kind"], data["status"], data["source"], data["location"],
            data["due_at"], data["remind_option"], data["remind_at"], data["importance"],
            data["urgency"], data["notes"], now_str(), completed_at, data["remind_at"], data["due_at"], data["remind_option"],
            data["span_start"], data["span_end"], data["span_color"], task_id,
        ),
    )
    time = cycles.clock(effective.get("start_time"))
    day_only = int(bool(effective["day_only"]))
    if existing["repeat_template_id"]:
        when = "" if day_only else time or (data["due_at"] or "")[11:]
        conn.execute("UPDATE tasks SET exception=1, repeat_time=? WHERE id=?",(when,task_id))
    conn.execute("UPDATE tasks SET start_time=?,day_only=?,original_plan=? WHERE id=?",
                 (time,day_only,effective["original_plan"],task_id))
    priority.save(conn,task_id,data,payload,existing)
    if data["status"] in ("已暂停","已完成","已归档"):
        conn.execute("UPDATE tasks SET notified=1 WHERE id=? AND notified=2",(task_id,))
    if completed_at and not existing['completed_at']: records.snapshot(conn,task_id)
    conn.commit()


def update_priority(conn: sqlite3.Connection, task_id: int, importance: int, urgency: int) -> None:
    imp = normalize_int(importance)
    urg = normalize_int(urgency)
    conn.execute(
        "UPDATE tasks SET exception=(repeat_template_id IS NOT NULL), urgency_mode = CASE WHEN urgency <> ? THEN 'manual' ELSE urgency_mode END, importance = ?, urgency = ?, updated_at = ? WHERE id = ?",
        (urg, imp, urg, now_str(), task_id),
    )
    conn.commit()


def set_status(conn: sqlite3.Connection, task_id: int, status: str) -> None:
    if status == "待处理":
        status = "待办"
    if status not in STATUSES:
        raise ValueError("状态无效")
    existing = get_task(conn, task_id)
    if not existing:
        return
    if existing["status"] == status:
        return
    completed_at = now_str() if status == "已完成" else None
    conn.execute(
        "UPDATE tasks SET status = ?, updated_at = ?, completed_at = ? WHERE id = ?",
        (status, now_str(), completed_at, task_id),
    )
    if status in ("已暂停","已完成","已归档"):
        conn.execute("UPDATE tasks SET notified=1 WHERE id=? AND notified=2",(task_id,))
    if completed_at: records.snapshot(conn,task_id)
    conn.commit()
    priority.refresh(conn)


delete_task=records.remove


def delete_tasks(conn,ids):
    return sum(bool(delete_task(conn,k)) for k in dict.fromkeys(ids))


# Keep the daily entry points used by older views.
list_daily_templates = cycles.templates
create_daily_template = cycles.create
update_daily_template = cycles.edit
def ensure_daily_instances(conn,through_date=None):
    return cycles.ensure(conn,through_date)


def delete_daily_template(conn, template_id):
    task=get_task(conn,template_id)
    if task and task["repeat_rule"]:
        return delete_task(conn,template_id)


def list_daily_instances(conn: sqlite3.Connection, day: date | None = None) -> list[dict[str, Any]]:
    target = (day or date.today()).isoformat()
    rows = conn.execute(
        """
        SELECT * FROM active_tasks
        WHERE repeat_rule = '' AND status != '已归档' AND repeat_template_id IS NOT NULL AND coalesce(span_start,substr(due_at,1,10),occurrence_date) = ?
        ORDER BY due_at, importance DESC, urgency DESC, id
        """,
        (target,),
    ).fetchall()
    return [dict(row) for row in rows]


def list_tasks(
    conn: sqlite3.Connection,
    keyword: str = "",
    status: str = "全部",
    kind: str = "全部",
    importance_filter: str = "全部",
    urgency_filter: str = "全部",
    completion_filter: str = "全部",
) -> list[dict[str, Any]]:
    query = "SELECT * FROM active_tasks WHERE repeat_rule = ''"
    if status == "待处理":
        status = "待办"
    if status != "已归档":
        query += " AND status != '已归档'"
    params: list[Any] = []
    if status and status != "全部":
        query += " AND status = ?"
        params.append(status)
    if kind and kind != "全部":
        query += " AND kind = ?"
        params.append(kind)
    if importance_filter == "重要":
        query += " AND importance >= ?"
        params.append(IMPORTANCE_THRESHOLD)
    elif importance_filter == "一般":
        query += " AND importance < ?"
        params.append(IMPORTANCE_THRESHOLD)
    if urgency_filter in URGENCY_THRESHOLDS:
        upper = {
            "立即处理": 101,
            "尽快处理": URGENCY_THRESHOLDS["立即处理"],
            "近期处理": URGENCY_THRESHOLDS["尽快处理"],
            "无需着急": URGENCY_THRESHOLDS["近期处理"],
        }[urgency_filter]
        query += " AND urgency >= ? AND urgency < ?"
        params.extend([URGENCY_THRESHOLDS[urgency_filter], upper])
    if completion_filter == "已完成":
        query += " AND status = '已完成'"
    elif completion_filter in ("已逾期","待完成"):
        expired="""(status NOT IN ('已完成','已暂停','已归档') AND
          CASE WHEN span_end>span_start AND span_end>ifnull(substr(due_at,1,10),'') THEN span_end||' 23:59' ELSE ifnull(due_at,'9999') END < ?)"""
        query+=" AND "+(expired if completion_filter=="已逾期" else "status!='已完成' AND NOT "+expired)
        params.append(now_str())
    keyword = (keyword or "").strip()
    if keyword:
        # Parameterized substring search, including literal %, _ and backslashes.
        fields = ("title","source","location","notes")
        query += " AND (" + " OR ".join(f"instr(lower({field}),lower(?))>0" for field in fields) + ")"
        params.extend([keyword]*len(fields))
    query += (
        " ORDER BY CASE status WHEN '已完成' THEN 1 ELSE 0 END,"
        " (due_at IS NULL), due_at, importance DESC, urgency DESC"
    )
    return [dict(row) for row in conn.execute(query, params).fetchall()]


def filtered_items(conn,scope,order,**filters):
    """Filter stored occurrences only. Visiting this view must never expand rules."""
    rows=list_tasks(conn,**filters)
    today=date.today()
    first=today if scope=="今天" else today-timedelta(days=today.weekday())
    last=today if scope=="今天" else first+timedelta(days=6)

    def matches(t):
        start=t["span_start"] or (t["due_at"] or "")[:10]
        if scope=="无日期":return not start
        if scope=="单次事项":return not t["repeat_template_id"]
        if scope=="周期执行":return bool(t["repeat_template_id"])
        if scope=="跨日事项":return t["span_start"] and t["span_start"]!=t["span_end"]
        if scope in ("今天","本周"):return start<=str(last) and (t["span_end"] or start)>=str(first)
        return True

    if scope!="全部":rows=[t for t in rows if matches(t)]
    sort={"最新创建":lambda t:-t["id"],"截止在前":lambda t:cycles.deadline(t) or "9999",
          "重要在前":lambda t:-t["importance"],"紧急在前":lambda t:-t["urgency"]}.get(order)
    if sort:rows.sort(key=sort)
    return rows


def _date_part(value: str | None) -> str:
    return (value or "")[:10]


def list_today(conn: sqlite3.Connection, today: date | None = None) -> list[dict[str, Any]]:
    day = (today or date.today()).strftime(TODAY_FMT)
    rows = conn.execute("SELECT * FROM active_tasks WHERE repeat_rule = '' AND status != '已归档'").fetchall()
    result = []
    for row in rows:
        task = dict(row)
        if task["repeat_template_id"]:
            start = task["span_start"] or _date_part(task["due_at"])
            if not start or not start <= day <= (task["span_end"] or start):
                continue
        if task["status"] != "已完成":
            if (task["due_at"] and _date_part(task["due_at"]) <= day) or (task["span_start"] and task["span_start"]<=day<=task["span_end"]):
                result.append(task)
        elif _date_part(task["completed_at"]) == day:
            result.append(task)
    if day == str(date.today()):
        # Completed undated items were already counted by completion date.
        result.extend(t for t in home_undated(conn,day) if t["status"]!="已完成")
    result.sort(key=lambda t: (t["status"] == "已完成", t["due_at"] is None, t["due_at"] or "", -t["importance"], -t["urgency"]))
    return result


def start_of_month(year: int, month: int) -> datetime:
    return datetime(year, month, 1)


def add_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def section_index(t):
    if t["repeat_template_id"]:return 3
    if t["span_start"] and t["span_start"]!=t["span_end"]:return 0
    if not t["start_time"] and (t["day_only"] or not t["due_at"]):return 2
    return 1


def home_window(c,first,last):
    """Fetch once for the whole desk calendar. Never advance recurrence cursors."""
    rows=c.execute("""SELECT * FROM active_tasks WHERE repeat_rule='' AND status!='已归档'
        AND (span_start<=? AND span_end>=? OR span_start IS NULL AND due_at>=? AND due_at<?)
        ORDER BY coalesce(span_start||' '||start_time,due_at),id""",
        (str(last),str(first),str(first),str(last+timedelta(days=1))))
    yield from map(dict,rows)
    yield from cycles.projections(c,first,last)


def home_undated(c,today):
    return [dict(row) for row in c.execute("""SELECT * FROM active_tasks WHERE repeat_rule=''
        AND repeat_template_id IS NULL AND span_start IS NULL AND due_at IS NULL
        AND status!='已归档' AND (status!='已完成' OR substr(completed_at,1,10)=?) ORDER BY id""",
        (str(today),))]


def day_sections(c, day):
    stamp=str(day)
    cycles.window(c,day,day)
    rows=c.execute("""SELECT * FROM active_tasks WHERE repeat_rule='' AND status!='已归档'
        AND (span_start<=? AND span_end>=? OR span_start IS NULL AND
        ((due_at>=? AND due_at<?) OR (? AND due_at IS NULL AND repeat_template_id IS NULL AND
        (status!='已完成' OR substr(completed_at,1,10)=?))))
        ORDER BY coalesce(span_start||' '||start_time,due_at),id""",
        (stamp,stamp,stamp,str(day+timedelta(days=1)),day==date.today(),stamp))
    result=[[],[],[],[]]
    for row in rows:
        t=dict(row)
        result[section_index(t)].append(t)
    return result


def list_month_tasks(conn: sqlite3.Connection, year: int, month: int) -> list[dict[str, Any]]:
    start = start_of_month(year, month)
    next_year, next_month = add_month(year, month, 1)
    end = start_of_month(next_year, next_month)
    cycles.window(conn,start.date(),end.date()-timedelta(days=1))
    rows = conn.execute(
        "SELECT * FROM active_tasks WHERE repeat_rule = '' AND status != '已归档' AND span_start IS NULL AND due_at >= ? AND due_at < ? "
        "ORDER BY due_at, importance DESC",
        (start.strftime(TIME_FMT), end.strftime(TIME_FMT)),
    ).fetchall()
    return [dict(row) for row in rows]


def list_quadrant_tasks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM active_tasks WHERE repeat_rule = '' AND status NOT IN ('已完成','已暂停','已归档') AND (repeat_template_id IS NULL OR coalesce(span_start,substr(due_at,1,10))<=date('now','localtime') AND coalesce(span_end,substr(due_at,1,10))>=date('now','localtime')) "
        "ORDER BY importance DESC, urgency DESC"
    ).fetchall()
    return [dict(row) for row in rows]


def list_month_spans(conn: sqlite3.Connection, year: int, month: int) -> list[dict[str, Any]]:
    start = date(year, month, 1).isoformat()
    next_year, next_month = add_month(year, month, 1)
    end_exclusive = date(next_year, next_month, 1).isoformat()
    cycles.window(conn,date.fromisoformat(start),date.fromisoformat(end_exclusive)-timedelta(days=1))
    rows = conn.execute(
        """
        SELECT * FROM active_tasks
        WHERE repeat_rule = '' AND status != '已归档' AND span_start IS NOT NULL AND span_end IS NOT NULL
          AND span_start < ? AND span_end >= ?
        ORDER BY span_start, span_end DESC, importance DESC, urgency DESC, id
        """,
        (end_exclusive, start),
    ).fetchall()
    return [dict(row) for row in rows]


# The inbox is independent of popup delivery (notified). A read receipt
# belongs to a specific reminder time, not to every future reminder of that task.
_INBOX = """ FROM active_tasks t LEFT JOIN settings receipt ON receipt.key='read.'||t.id
    WHERE t.repeat_rule='' AND t.remind_at IS NOT NULL AND t.remind_at!=''
      AND t.status NOT IN ('已暂停','已完成','已归档')"""
_UNREAD = "t.remind_at<=? AND receipt.value IS NOT t.remind_at"


def unread_messages(conn):
    return conn.execute("SELECT count(*)"+_INBOX+" AND "+_UNREAD,(now_str(),)).fetchone()[0]


def inbox(conn, stamp):
    return [dict(r) for r in conn.execute("SELECT t.*, ("+_UNREAD+") AS unread"+_INBOX,(stamp,))]


# notified: 0 scheduled, 1 delivered, 2 explicit recurring snooze.
# A bounded grace period survives a short restart without replaying old requests.
SNOOZE_GRACE = timedelta(minutes=30)


def snooze(conn, key, now=None):
    when = ((now or datetime.now()) + timedelta(minutes=10)).strftime(TIME_FMT)
    with conn:
        changed = conn.execute("""UPDATE tasks SET remind_at=?,
            notified=CASE WHEN repeat_template_id IS NULL THEN 0 ELSE 2 END
            WHERE id=? AND id IN (SELECT id FROM active_tasks WHERE repeat_rule=''
              AND status NOT IN ('已完成','已暂停','已归档'))""", (when,key))
        if changed.rowcount:
            return when


def due_reminders(conn: sqlite3.Connection, now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or datetime.now()
    moment = now.strftime(TIME_FMT)
    rows = conn.execute(
        """
        SELECT * FROM active_tasks
        WHERE repeat_rule = '' AND status NOT IN ('已完成','已暂停','已归档')
          AND remind_at IS NOT NULL AND remind_at <= ?
          AND ((notified=0 AND (repeat_template_id IS NULL OR due_at>=?))
               OR (notified=2 AND remind_at>=? AND EXISTS (
                   SELECT 1 FROM active_tasks r WHERE r.id=active_tasks.repeat_template_id
                   AND r.status NOT IN ('已暂停','已归档','已完成'))))
        ORDER BY remind_at ASC
        """,
        (moment,moment,(now-SNOOZE_GRACE).strftime(TIME_FMT)),
    ).fetchall()
    return [dict(row) for row in rows]


def mark_notified(conn: sqlite3.Connection, ids: Iterable[int]) -> None:
    ids = list(ids)
    if not ids:
        return
    conn.executemany("UPDATE tasks SET notified = 1 WHERE id = ?", [(task_id,) for task_id in ids])
    conn.commit()


class LunarDay(NamedTuple):
    month: int
    day: int
    leap: bool


@lru_cache(maxsize=1024)
def _lunar(d: date) -> LunarDay | None:
    try:
        value = Solar.fromYmd(d.year, d.month, d.day).getLunar()
        m = value.getMonth()
        return LunarDay(abs(m), value.getDay(), m < 0)
    except (ValueError, IndexError, OverflowError):
        return None


def lunar_short(d: date) -> str:
    solar_festival = SOLAR_FESTIVALS.get((d.month, d.day))
    if solar_festival:
        return solar_festival
    lunar = _lunar(d)
    if lunar is None:
        return ""
    if lunar.leap:
        month = f"闰{LUNAR_MONTHS[lunar.month - 1]}"
    else:
        month = LUNAR_MONTHS[lunar.month - 1]
    festival = LUNAR_FESTIVALS.get((lunar.month, lunar.day))
    if festival and not lunar.leap:
        return festival
    next_lunar = _lunar(d + timedelta(days=1))
    if next_lunar and not next_lunar.leap and next_lunar.month == 1 and next_lunar.day == 1:
        return "除夕"
    if lunar.day == 1:
        return month
    return LUNAR_DAYS[lunar.day]


def lunar_full(d: date) -> str:
    lunar = _lunar(d)
    if lunar is None:
        return ""
    prefix = "闰" if lunar.leap else ""
    return f"农历{prefix}{LUNAR_MONTHS[lunar.month - 1]}{LUNAR_DAYS[lunar.day]}"


def almanac_for(d: date) -> dict[str, Any]:
    """Return 宜/忌 from the bundled offline almanac library, never from AI."""
    from importlib import metadata
    from lunar_python import Solar

    lunar = Solar.fromYmd(d.year, d.month, d.day).getLunar()
    try:
        source = f"lunar-python {metadata.version('lunar-python')}"
    except Exception:
        source = "lunar-python"
    return {
        "yi": list(lunar.getDayYi()),
        "ji": list(lunar.getDayJi()),
        "tian_shen": lunar.getDayTianShen(),
        "luck": lunar.getDayTianShenLuck(),
        "source": source,
    }


def chinese_weekday(d: date) -> str:
    return "星期" + "一二三四五六日"[d.weekday()]


def export_json(conn, path, *, approved=None):
    return safe_files.publish(conn, path, ".json", lambda tmp: _write_json(conn, tmp), approved=approved)


def _write_json(conn, path):
    tasks = [dict(row) for row in conn.execute("SELECT * FROM active_tasks ORDER BY id").fetchall()]
    Path(path).write_text(
        json.dumps({"app": APP_NAME, "exported_at": now_str(), "tasks": tasks}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return len(tasks)


def export_csv(conn, path, *, approved=None):
    return safe_files.publish(conn, path, ".csv", lambda tmp: _write_csv(conn, tmp), approved=approved)


def _csv_value(value):
    """Keep formula-like text literal when opened by spreadsheet applications."""
    if isinstance(value, str):
        clean = value.lstrip(" \r\n\t\ufeff\u00a0")
        if clean.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) or value.startswith(("\t", "\r", "\n")):
            return "'" + value
    return value


def _write_csv(conn, path):
    tasks = list_tasks(conn)
    headers = [
        ("id", "编号"), ("title", "事项"), ("kind", "类型"), ("status", "状态"),
        ("source", "来源/交办领导"), ("location", "地点"), ("due_at", "截止时间"),
        ("remind_option", "提醒方式"), ("importance", "重要程度"), ("urgency", "紧要程度"),
        ("notes", "备注"), ("created_at", "创建时间"), ("completed_at", "完成时间"),
    ]
    with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([label for _, label in headers])
        for task in tasks:
            writer.writerow([_csv_value(task.get(key, "")) for key, _ in headers])
    return len(tasks)


def backup_db(conn: sqlite3.Connection, path: str | Path) -> None:
    safe_files.publish(conn, path, ".db", lambda tmp: _backup(conn, tmp))


def _backup(conn, path):
    target = sqlite3.connect(str(path))
    try:
        conn.backup(target)
        if target.execute("pragma integrity_check").fetchone()[0]!="ok":raise ValueError("备份校验失败")
    finally:
        target.close()

def status_history(conn, task_id):
    return [tuple(row) for row in conn.execute(
        "SELECT changed, previous, current FROM transitions WHERE task_id=? ORDER BY rowid DESC",
        (task_id,))]


def daily_completions(conn):
    rows=conn.execute("""SELECT title,id,status,notes,completed_at,occurrence_date FROM active_tasks
        WHERE repeat_template_id IS NOT NULL AND repeat_rule='' AND status='已完成'
        ORDER BY completed_at DESC,id DESC""")
    return [dict(row) for row in rows]

pause_rule = cycles.pause
