from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import app as app_module
import core


def main() -> None:
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "ui_test.db"
        app = app_module.DirectorDeskApp(str(db))
        app.withdraw()
        try:
            dialog = app_module.TaskDialog(app, default_date=date.today())
            dialog.title_var.set("UI 测试会议")
            dialog.kind_var.set("会议")
            dialog.source_var.set("张总")
            dialog.location_var.set("三楼会议室")
            dialog.due_date_var.set("2026-12-20")
            dialog.due_time_var.set("10:30")
            dialog.remind_var.set("提前30分钟")
            dialog.importance_var.set(88)
            dialog.urgency_var.set(77)
            dialog.notes_text.insert("1.0", "测试备注")
            dialog._save()
            assert dialog.result
            rows = core.list_tasks(app.conn, keyword="UI 测试会议")
            assert len(rows) == 1
            task = rows[0]
            assert task["remind_at"] == "2026-12-20 10:00"
            assert task["importance"] == 88 and task["urgency"] == 77

            edit = app_module.TaskDialog(app, task=task)
            edit.status_var.set("已完成")
            edit.title_var.set("UI 测试会议（已更新）")
            edit._save()
            assert edit.result
            updated = core.get_task(app.conn, task["id"])
            assert updated["status"] == "已完成"
            assert updated["title"] == "UI 测试会议（已更新）"

            app.show_view("calendar")
            app.update_idletasks()
            calendar_path = str(app.view_area.winfo_children()[0])
            original_refresh = app.refresh_current
            refresh_calls = []
            app.refresh_current = lambda: refresh_calls.append(True)
            try:
                current = app.cal_selected
                other_day = date(current.year, current.month, 1 if current.day != 1 else 2)
                app._select_date(other_day)
                app.update_idletasks()
                assert app.cal_selected == other_day
                assert not refresh_calls
                assert str(app.view_area.winfo_children()[0]) == calendar_path
            finally:
                app.refresh_current = original_refresh

            for view in ("calendar", "quadrant", "all", "settings", "today"):
                app.show_view(view)
                app.update_idletasks()
                app.update()

            span_dialog = app_module.TaskDialog(app, default_date=date.today())
            span_dialog.title_var.set("UI 跨日测试")
            span_dialog.due_date_var.set("2026-12-28")
            span_dialog.due_time_var.set("09:00")
            span_dialog.span_start_var.set("2026-12-28")
            span_dialog.span_end_var.set("2027-01-03")
            span_dialog.span_color_var.set("#336699")
            span_dialog.importance_var.set(90)
            span_dialog.urgency_var.set(85)
            span_dialog._save()
            assert span_dialog.result
            span_task = core.list_tasks(app.conn, keyword="UI 跨日测试")[0]
            assert span_task["span_end"] == "2027-01-03"

            span_edit = app_module.TaskDialog(app, task=span_task)
            assert span_edit.span_start_var.get() == "2026-12-28"
            assert span_edit.span_color_var.get() == "#336699"
            span_edit.span_end_var.set("2027-01-04")
            span_edit._save()
            assert core.get_task(app.conn, span_task["id"])["span_end"] == "2027-01-04"

            app.cal_year = 2026
            app.cal_month = 12
            app.cal_selected = date(2026, 12, 28)
            app.show_view("calendar")
            app.update()
            assert any(item["id"] == span_task["id"] for item in app.cal_month_spans)
            assert "宜" in app.cal_almanac_yi.cget("text")
            assert "忌" in app.cal_almanac_ji.cget("text")
            app._select_date(date(2026, 12, 29))
            app.update_idletasks()
            assert app.cal_selected == date(2026, 12, 29)

            app.show_view("today")
            app.open_sticky_window()
            app.update()
            sticky = app.sticky_window
            assert sticky is not None
            daily_dialog = app_module.DailyTemplateDialog(sticky, app)
            daily_dialog.title_var.set("每日复盘")
            daily_dialog.repeat_time_var.set("18:30")
            daily_dialog.importance_control.set_value(70)
            daily_dialog.urgency_control.set_value(60)
            daily_dialog._save()
            assert daily_dialog.result
            app.refresh_current()
            app.update()
            assert len(core.list_daily_templates(app.conn)) == 1
            daily_instance = core.list_daily_instances(app.conn)[0]
            assert daily_instance["repeat_time"] == "18:30"
            assert daily_instance["due_at"].endswith("18:30")
            sticky.refresh()
            app.update_idletasks()
            assert app.sticky_window is sticky

            app.open_template_manager()
            from visual_check import settle
            settle(app)
            assert app.current_view=="cycles" and app.template_manager_window is None
            assert [label for _,_,label in app.desk.regions].count("查看规则")==1
            assert any(label=="今日执行" for _,_,label in app.desk.regions)
            sticky._close()

            app.show_view("all")
            app.update()
            assert app.all_tasks_by_id
            app._all_select_all()
            assert app.all_selected_ids == set(app.all_tasks_by_id)
            app._all_clear_selection()
            assert not app.all_selected_ids
            batch_id = core.create_task(app.conn, {
                "title": "UI 批量删除测试", "kind": "其他", "status": "待办",
            })
            app.refresh_current()
            app._all_select_single(batch_id)
            original_ask = app_module.messagebox.askyesno
            app_module.messagebox.askyesno = lambda *args, **kwargs: True
            try:
                app._all_delete_selected()
            finally:
                app_module.messagebox.askyesno = original_ask
            assert core.get_task(app.conn, batch_id) is None

            almanac_dialog = app_module.AlmanacDialog(app, date(2026, 12, 17))
            assert "宜" in almanac_dialog.text.get("1.0", "end")
            almanac_dialog.destroy()
            app.show_view("settings")
            app.update()
            assert app.current_view=="preferences"
            next(f for _,f,label in app.desk.regions if label=="主题设置")()
            app.update()
            assert app.page_title["text"]=="主题设置" and app.theme_name=="原木书桌"
            assert not app.sticky_button.winfo_ismapped() and app.desk.preview_image.width()>0
            app.back()
            assert app.current_view=="preferences"
        finally:
            app._on_close()
    print("ui tests passed")


if __name__ == "__main__":
    main()
