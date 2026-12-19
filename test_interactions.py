"""Calendar desktop regression. Tk event dispatch, timers and modal loops, temporary SQLite only."""
import ctypes
import tempfile
from datetime import date,timedelta
from pathlib import Path
from time import perf_counter,sleep
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
import app,core,flow,notes,composer
from visual_check import populate
from test_today import walk

def pump(a,ms=0):
    stop=perf_counter()+ms/1000
    a.update()
    while perf_counter()<stop:
        sleep(.005)
        a.update()

def run():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"sample.db"
        a=app.DirectorDeskApp(path)
        errors=[]
        a.report_callback_exception=lambda *e:errors.append(e)
        d=a.desk
        c=a.conn
        today=date.today()
        drawer=a.drawer
        def at(box):
            x,y,u,v=box
            return dict(x=round((x+u)/2),y=round((y+v)/2))
        def click_box(box):
            for action in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
                d.event_generate(action,**at(box))
            pump(a)
        def click(name,n=0):
            click_box([b for b,f,l in d.regions if l==name][n])
        def esc(widget):
            widget.focus_force()
            a.update()
            widget.event_generate("<Escape>")
            pump(a,275)
        def back():
            d.focus_force()
            a.update()
            d.event_generate("<Alt-Left>")
            pump(a)
        def select(combo,value):
            combo.set(value)
            combo.event_generate("<<ComboboxSelected>>")
            pump(a)
        def later(cmd):
            # A failing assertion in a modal callback must never strand the test.
            def perform():
                try:cmd()
                except Exception as ex:
                    errors.append(ex)
                    w=a.grab_current()
                    if w and w!=a:w.winfo_toplevel().destroy()
            a.after(150,perform)
        try:
            pump(a,300)
            a.geometry("1364x768+0+0")
            pump(a,300)
            populate(a)
            pump(a,200)
            assert not errors,errors
            click("日历")
            pump(a,170)
            pg=d.page
            positions=pg.cells.copy()
            wallpaper=d.photo
            cell_ids=pg.cell_items.copy()
            steps=[]
            reposition=drawer.reposition
            def record(value=None):
                if value is not None:steps.append(value)
                reposition(value)
            with patch.object(drawer,"reposition",record):
                click_box(pg.cells[today])
                pump(a,280)
            if app.design.motion_allowed():assert any(0<v<1 for v in steps),steps
            assert drawer.visible and drawer.winfo_ismapped()
            assert steps==sorted(steps) and drawer.fraction==1
            print("drawer sampled fractions",[round(v,2) for v in steps])
            assert pg.cells!=positions
            full_positions=positions
            positions=pg.cells.copy()
            for n in [1,2,3,4,8,9,15]:
                day=today.replace(day=n)
                click_box(pg.cells[day])
                assert a.cal_selected==day and drawer.day==day and drawer.fraction==1
                assert d.page is pg and d.photo is wallpaper
                assert pg.cells==positions and pg.cell_items==cell_ids
            drawer.next.invoke()
            assert drawer.day.day==16
            esc(drawer.list)
            assert not drawer.visible and not drawer.winfo_ismapped() and d.page is pg and pg.cells==full_positions
            click("切月",1)
            month=a.cal_year,a.cal_month
            click_box(d.page.cells[date(*month,8)])
            pump(a,275)
            drawer.close_button.invoke()
            pump(a,275)
            assert not drawer.visible and a.cal_selected==date(*month,8)
            click("今天")
            click_box(d.page.cells[today])
            pump(a,255)
            def save():
                w=a.grab_current()
                assert isinstance(w,app.TaskDialog) and w.due_date_var.get()==str(today)
                w.title_var.set("抽屉测试")
                w.remind_var.set("不提醒")
                w._save()
            later(save)
            drawer.new.invoke()
            pump(a,200)
            item=core.list_tasks(c,keyword="抽屉测试")[0]
            key=str(item["id"])
            assert drawer.visible and int(key) in drawer.list.rows and drawer.day==today
            drawer.list.select(int(key))
            pump(a)
            def edit():
                w=a.grab_current()
                assert w.title_var.get()=="抽屉测试"
                w.title_var.set("抽屉已修改")
                w._save()
            later(edit)
            drawer.edit.invoke()
            pump(a)
            assert drawer.list.itemcget(drawer.list.rows[int(key)][3],"text")=="抽屉已修改" and drawer.visible
            drawer.toggle.invoke()
            pump(a)
            assert core.get_task(c,int(key))["status"]=="已完成"
            drawer.toggle.invoke()
            pump(a)
            assert core.get_task(c,int(key))["status"]!="已完成"
            d.event_generate("<ButtonPress-1>",x=6,y=190)
            pump(a,255)
            assert not drawer.visible
            for i in range(8):
                a.open_day(today)
                pump(a,15)
                drawer.hide()
            pump(a,250)
            assert not drawer.winfo_ismapped()
            print("same month object, 7 date clicks, month, create/edit, check/undo, outside click and rapid close OK")
            click("规划")
            pump(a,210)
            d.focus_force()
            d.focus_index=len(d.regions)-1
            d.tab(1)
            pump(a)
            assert a.focus_get() in d.widgets,(a.focus_get(),d.widgets)
            select(d.widgets[1],"手动排序")
            assert core.get_setting(c,"quadrant_sort")=="manual"
            click("显示已完成")
            assert d.show_done
            click("下移")
            assert c.execute("select count(*) from tasks where sort_rank is not null").fetchone()[0]>0
            select(d.widgets[0],"其他")
            click("坐标视图")
            pump(a,190)
            assert a.current_view=="board" and a.quad_canvas.winfo_ismapped()
            assert not hasattr(d,"axes")
            assert not any("刻度" in label for _,_,label in d.regions)
            assert not any(a.quad_canvas.itemcget(i,"text")=="100" for i in a.quad_canvas.find_all() if a.quad_canvas.type(i)=="text")
            click("周期任务")
            assert a.current_view=="cycles"
            select(d.widgets[0],"启用")
            click("今日执行")
            assert a.current_view=="daily"
            a.return_button.invoke()
            pump(a)
            assert a.current_view=="cycles" and d.state_filter=="启用"
            back()
            assert a.current_view=="board" and d.coordinate and d.kind=="其他"
            click("列表视图")
            click("今日")
            click("周期任务")
            assert "‹ 返回" not in [t for _,_,t in d.regions]
            back()
            assert a.current_view=="today"
            click("周期任务")
            click("便利贴")
            click("设置")
            click("日历与时间")
            click("分类管理")
            assert a.current_view=="categories"
            click("‹ 返回")
            assert a.current_view=="preferences" and d.section=="日历与时间"
            click("‹ 返回")
            assert a.current_view=="memo"
            print("board sort/filter/mode/axes, cycles, visible return, Alt+Left, settings state OK")
            click("日历")
            a.open_day(today)
            pump(a,240)
            w=app.TaskDialog(a)
            w.title_var.set("不能丢失的标题")
            pop=composer.choose_date(w,app)
            esc(pop)
            assert w.winfo_exists() and not pop.winfo_exists() and w.grab_current()==w
            with patch.object(app.messagebox,"askyesno",return_value=False) as ask:
                esc(w.title_entry)
                assert ask.called and w.title_var.get()=="不能丢失的标题"
            with patch.object(app.messagebox,"askyesno",return_value=True):esc(w)
            assert not w.winfo_exists() and drawer.visible
            esc(drawer.list)
            assert not drawer.visible
            click("搜索")
            search=d.search_window
            search.word.set("抽屉已修改")
            core.set_setting(c,"sound","0")
            c.execute("UPDATE tasks SET remind_at='2024-01-01 08:00',notified=0 WHERE id=?",(key,))
            c.commit()
            assert core.due_reminders(c)
            with patch.object(app.messagebox,"showinfo") as notify:
                a._do_reminder_check()
                assert not notify.called and a.grab_current()==search and core.due_reminders(c)
            def leave():
                edit=a.grab_current()
                assert isinstance(edit,app.TaskDialog)
                edit.focus_force()
                edit.event_generate("<Escape>")
            search.entry.focus_force()
            pump(a)
            later(leave)
            search.entry.event_generate("<Return>")
            pump(a,255)
            assert search.winfo_ismapped() and search.word.get()=="抽屉已修改" and a.grab_current()==search
            esc(search.entry)
            assert not search.winfo_exists()
            with patch.object(app.messagebox,"showinfo") as notify:
                a._do_reminder_check()
                a._do_reminder_check()
                assert notify.call_count==1 and not core.due_reminders(c)
            print("reminder kept during search, delivered once after closing OK")
            w=d.memo()
            w.body.insert("end","保留")
            with patch.object(app.messagebox,"askyesno",return_value=False) as ask:
                esc(w.body)
                assert ask.called and w.body.get("1.0","end-1c").endswith("保留")
            w.destroy()
            for maker in (d.search,d.reminders):
                for _ in range(2):
                    win=maker()
                    pump(a)
                    win.event_generate("<ButtonPress-1>",x=-24,y=125)
                    pump(a,200)
                    assert not win.winfo_exists()
            print("topmost Escape, unsaved form/notes, nested date picker, search context, light dismiss OK")
            click("今日")
            pump(a,180)
            for box,fn,name in d.nav_regions:
                d.event_generate("<Motion>",**at(box))
                pump(a,38)
                assert all(d.type(i)=="image" for i in d.find_withtag("focus")),name
            d.tab(1)
            assert any(d.type(i)=="polygon" for i in d.find_withtag("focus"))
            from ctypes import wintypes
            if hasattr(a,"_back_proc"):
                click("日历")
                ctypes.windll.user32.SendMessageW(d.winfo_id(),0x20b,1<<16,0)
                pump(a)
                assert a.current_view=="today"
                print("synthetic Win32 XBUTTON1 OK")
            for _ in range(4):
                for name in ("日历","规划","周期任务","便利贴","今日"):click(name)
            pump(a,255)
            assert a.current_view=="today" and len(a.trail)<=16 and len(d.sheets)<=3
            with patch.object(app.design,"motion_allowed",return_value=False):
                a.open_day(today)
                assert drawer.fraction==1
                drawer.hide()
                assert drawer.fraction==0
            assert not errors,errors
            print("hover, keyboard focus, 20 rapid switches, reduced motion OK")
        finally:a._on_close()
        a=app.DirectorDeskApp(path)
        try:
            pump(a,250)
            assert core.get_setting(a.conn,"quadrant_sort")=="manual" and a.desk.show_done and not hasattr(a.desk,"axes")
            assert core.list_tasks(a.conn,keyword="抽屉已修改")
            print("restart OK")
        finally:a._on_close()
if __name__=="__main__":run()
