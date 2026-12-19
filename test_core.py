from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import core


def main() -> None:
    with TemporaryDirectory() as tmp:
        conn = core.connect(Path(tmp) / "test.db")
        task_id = core.create_task(conn, {
            "title": "测试会议",
            "kind": "会议",
            "status": "待办",
            "source": "张三",
            "location": "三楼会议室",
            "due_at": "2026-12-16 10:00",
            "remind_option": "提前30分钟",
            "importance": 80,
            "urgency": 70,
            "notes": "准备材料",
        })
        task = core.get_task(conn, task_id)
        assert task is not None
        assert task["remind_at"] == "2026-12-16 09:30"
        assert task["importance"] == 80

        core.update_priority(conn, task_id, 95, 20)
        assert core.get_task(conn, task_id)["importance"] == 95

        core.set_status(conn, task_id, "已完成")
        assert core.get_task(conn, task_id)["status"] == "已完成"
        core.set_status(conn, task_id, "待办")
        assert core.get_task(conn, task_id)["status"] == "待办"

        due = core.due_reminders(conn, datetime(2026, 12, 16, 9, 31))
        assert len(due) == 1
        core.mark_notified(conn, [task_id])
        assert core.due_reminders(conn, datetime(2026, 12, 16, 9, 32)) == []

        assert core.lunar_full(date(2026, 12, 16)) == "农历冬月初八"
        assert core.lunar_short(date(2026, 12, 16)) == "初八"
        assert core.parse_due_input("2026-12-16", "9:05") == "2026-12-16 09:05"
        assert core.parse_due_input("2026-12-16") == "2026-12-16 17:00"
        assert core.parse_due_input("") is None

        core.create_task(conn, {"title": "无期限日志", "kind": "其他", "status": "待办"})
        assert len(core.list_quadrant_tasks(conn)) == 2
        assert len(core.list_today(conn, date(2026, 12, 16))) == 1+int(date.today()==date(2026,12,16))

        json_path = Path(tmp) / "backup.json"
        csv_path = Path(tmp) / "backup.csv"
        assert core.export_json(conn, json_path) == 2
        assert core.export_csv(conn, csv_path) == 2
        assert json_path.stat().st_size > 0
        assert csv_path.stat().st_size > 0

        # v0.2: full dates, derived labels, ranges, filters, daily templates.
        task = core.get_task(conn, task_id)
        assert core.format_due(task["due_at"]) == "2026-12-16 10:00"
        assert core.importance_label(49) == "一般"
        assert core.importance_label(50) == "重要"
        assert core.urgency_label(79) == "尽快处理"
        assert core.urgency_label(80) == "立即处理"
        assert core.urgency_label(49) == "近期处理"
        assert core.urgency_label(50) == "尽快处理"
        assert core.urgency_label(24) == "无需着急"
        assert core.urgency_label(25) == "近期处理"
        past = (datetime.now() - timedelta(days=1)).strftime(core.TIME_FMT)
        future = (datetime.now() + timedelta(days=1)).strftime(core.TIME_FMT)
        overdue_task = {"status": "待办", "due_at": past}
        assert core.is_overdue(overdue_task)
        assert core.completion_state(overdue_task) == "已逾期"
        assert core.completion_state({**overdue_task, "status": "已完成"}) == "已完成"
        assert core.completion_state({"status": "待办", "due_at": future}) == "待完成"
        assert core.completion_state({"status": "待办", "due_at": None}) == "待完成"

        span_id = core.create_task(conn, {
            "title": "跨月项目", "kind": "工作下达", "status": "待办",
            "importance": 90, "urgency": 90,
            "span_start": "2026-12-28", "span_end": "2027-01-05",
            "span_color": "#336699",
        })
        span = core.get_task(conn, span_id)
        assert span["span_start"] == "2026-12-28"
        assert span["span_end"] == "2027-01-05"
        assert span["span_color"] == "#336699"
        assert len(core.list_month_spans(conn, 2026, 12)) == 1
        assert len(core.list_month_spans(conn, 2027, 1)) == 1
        assert core.list_month_spans(conn, 2027, 2) == []
        try:
            core.create_task(conn, {"title": "错误时间段", "span_start": "2026-12-28"})
            raise AssertionError("one-sided span should be rejected")
        except ValueError:
            pass
        try:
            core.create_task(conn, {
                "title": "错误颜色", "span_start": "2026-12-28", "span_end": "2026-12-29",
                "span_color": "red",
            })
            raise AssertionError("invalid span color should be rejected")
        except ValueError:
            pass

        core.create_task(conn, {
            "title": "逾期筛选测试", "kind": "工作下达", "status": "待办",
            "importance": 20, "urgency": 10, "due_at": past,
        })
        assert len(core.list_tasks(
            conn, keyword="逾期筛选测试", importance_filter="一般", urgency_filter="无需着急",
            completion_filter="已逾期",
        )) == 1
        assert core.list_tasks(conn, keyword="逾期筛选测试", importance_filter="重要") == []
        assert core.list_tasks(conn, keyword="逾期筛选测试", urgency_filter="近期处理") == []
        filter_task = core.list_tasks(conn, keyword="逾期筛选测试")[0]
        core.set_status(conn, filter_task["id"], "已完成")
        assert len(core.list_tasks(conn, keyword="逾期筛选测试", completion_filter="已逾期")) == 0
        assert len(core.list_tasks(conn, keyword="逾期筛选测试", completion_filter="已完成")) == 1

        core.set_setting(conn, "theme", '{"name": "青黛"}')
        assert core.get_setting(conn, "theme") == '{"name": "青黛"}'
        assert core.get_setting(conn, "missing", "fallback") == "fallback"

        tpl_id = core.create_daily_template(conn, {
            "title": "每日整理", "kind": "规定动作", "repeat_time": "9:05",
            "importance": 60, "urgency": 70,
        })
        templates = core.list_daily_templates(conn)
        assert any(item["id"] == tpl_id for item in templates)
        today_instances = core.list_daily_instances(conn)
        assert len(today_instances) == 1
        daily = today_instances[0]
        assert daily["repeat_time"] == "09:05"
        assert daily["due_at"] == f"{date.today().isoformat()} 09:05"
        assert all(item.get("repeat_rule") == "" for item in core.list_tasks(conn))
        assert core.format_task_due(daily).endswith("09:05")
        core.update_daily_template(conn, tpl_id, {
            "title": "每日整理（更新）", "kind": "规定动作", "repeat_time": "",
            "importance": 65, "urgency": 75,
        })
        updated_daily = core.list_daily_instances(conn)[0]
        assert updated_daily["title"] == "每日整理（更新）"
        assert updated_daily["due_at"].endswith("23:59")
        assert core.format_task_due(updated_daily).endswith("全天")
        core.ensure_daily_instances(conn, date.today() + timedelta(days=1))
        assert len(core.list_daily_instances(conn, date.today() + timedelta(days=1))) == 1
        core.delete_task(conn, updated_daily["id"])
        core.ensure_daily_instances(conn)
        assert core.list_daily_instances(conn) == []
        core.delete_daily_template(conn, tpl_id)
        assert core.get_task(conn, tpl_id) is None
        assert core.list_daily_instances(conn, date.today() + timedelta(days=1)) == []

        almanac = core.almanac_for(date(2026, 12, 17))
        assert almanac["yi"] and almanac["ji"]
        assert "lunar-python" in almanac["source"]

        conn.close()

    with TemporaryDirectory() as tmp:
        blocked_parent = Path(tmp) / "blocked"
        blocked_parent.write_text("file, not a directory", encoding="utf-8")
        blocked = blocked_parent / "XiaotangWorkspace"
        good = Path(tmp) / "good"
        assert core._select_data_dir([blocked, good]) == good

        existing = Path(tmp) / "existing"
        existing.mkdir()
        (existing / "workspace.db").write_text("", encoding="utf-8")
        empty = Path(tmp) / "empty"
        # Existing data wins, so a later permission change does not hide it.
        assert core._select_data_dir([empty, existing]) == existing

    print("core tests passed")


if __name__ == "__main__":
    main()
