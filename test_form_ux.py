"""Isolated Tk events and Windows captures. python -B test_form_ux.py [empty-output-dir]."""
import sys
import os
import traceback
from datetime import datetime
from test_interactions import *
import composer, pickers, form_rules as rules, windows_input, priority, month_view, actions
from PIL import ImageGrab


def capture(a,out,errors,name,d):
    assert not errors,errors
    if not out:return
    pump(a,310)
    x,y=d.winfo_rootx(),d.winfo_rooty()
    w,h=d.winfo_width(),d.winfo_height()
    # Capture the visible form and its own floating panels. No background desktop.
    assert x>=0 and y>=0 and x+w<=a.winfo_screenwidth() and y+h<=a.winfo_screenheight()
    if sys.platform=="win32":
        from ctypes import wintypes as wt
        user=ctypes.windll.user32
        user.WindowFromPoint.restype=wt.HWND
        def owned(px,py):
            pid=wt.DWORD()
            user.GetWindowThreadProcessId(wt.HWND(user.WindowFromPoint(wt.POINT(px,py))),ctypes.byref(pid))
            return pid.value==os.getpid()
        # A notification can briefly overlap an automated capture. Recheck before saving.
        for attempt in range(8):
            if all(owned(px,py) for px in range(x+15,x+w-14,45) for py in range(y+15,y+h-14,45)):
                break
            d.lift()
            if getattr(d,"popup",None):d.popup.lift()
            pump(a,250)
        else:
            raise AssertionError("another window covers the test form")
    im=ImageGrab.grab((x,y,x+w,y+h))
    im.save(out/(name+".png"))
    print("capture",name,im.size,flush=True)


def run(out=None):
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as folder:
        db=Path(folder)/"forms.db"
        a=app.DirectorDeskApp(db)
        errors=[]
        a.report_callback_exception=lambda *args:errors.append(traceback.format_exception(*args))
        c=a.conn
        core.set_setting(c,"alerts","0")
        a.geometry("1582x990+0+0")
        pump(a,350)
        def shot(name,d):
            capture(a,out,errors,name,d)
        def test_empty(d):
            for v in ("title_var","span_start_var","span_end_var","start_time","due_date_var","due_time_var","source_var","location_var","minutes"):
                assert not getattr(d,v).get(),v
            assert d.kind_var.get()=="未分类" and d.mode.get()=="auto" and d.remind_var.get()=="不提醒"
            assert d.repeat.get()=="不重复" and d.status_var.get()=="待处理" and not d.notes_text.get("1.0","end-1c")
            assert d.summary.get()=="未设置日期和时间" and "已逾期" not in d.reason.get()
            assert d.create.instate(["disabled"]) and d.urgency_control.get()==12 and d.importance_control.get()==25
        def invoke(w,label):
            next(btn for btn in walk(w) if isinstance(btn,(ttk.Button,ttk.Radiobutton)) and str(btn.cget("text"))==label and btn.winfo_ismapped()).invoke()
            pump(a,125)
        def press(w,key):
            w.focus_force()
            pump(a,25)
            w.event_generate("<"+key+">")
            pump(a,135)
        def wheel(w,amount=120):
            w.event_generate("<MouseWheel>",delta=amount,x=8,y=8)
            pump(a,28)
        def popup(d,var):
            f=d.fields[str(var)]
            f.event_generate("<Button-1>",x=f.winfo_width()-10,y=12)
            pump(a,170)
            assert d.popup and d.popup.winfo_exists() and d.popup.grab_current()==d.popup
            return d.popup
        def ordinary():
            d=app.TaskDialog(a)
            pump(a,105)
            test_empty(d)
            return d
        try:
            d=ordinary()
            assert not d.scroll.winfo_ismapped() and d.focus_get()==d.title_entry
            shot("blank",d)
            d.title_entry.insert(0,"   ")
            assert d.create.instate(["disabled"])
            d.title_var.set("给家里打电话")
            shot("title",d)
            assert d.create.instate(["!disabled"])
            if sys.platform=="win32":
                from ctypes import wintypes as wt
                # Inject composition boundaries into this test entry, not a system IME.
                assert hasattr(d.title_entry,"_ime_handler")
                hwnd=wt.HWND(d.title_entry.winfo_id())
                ctypes.windll.user32.SendMessageW(hwnd,0x010D,0,0)
                assert windows_input.confirming(d.title_entry)
                d.title_entry.event_generate("<Return>")
                ctypes.windll.user32.SendMessageW(hwnd,0x010E,0,0)
                d.title_entry.event_generate("<Return>")
                assert not core.list_tasks(c)
                pump(a,240)
            d.title_entry.event_generate("<Return>")
            d._save()
            pump(a,50)
            tasks=core.list_tasks(c)
            assert len(tasks)==1 and tasks[0]["kind"]=="未分类"
            assert not any(tasks[0][k] for k in ("due_at","span_start","span_end","remind_at"))
            print("defaults, simulated IME boundaries, title-only Return, double submit guard OK",flush=True)
            d=ordinary()
            d.title_var.set("春季共读会")
            d.kind_var.set("会议")
            d.source_var.set("青禾书社")
            d.location_var.set("二楼阅读室")
            d.notes_text.insert("1.0","带上本月的读书笔记。")
            press(d.notes_text,"Return")
            assert "\n" in d.notes_text.get("1.0","end-1c") and len(core.list_tasks(c))==1
            d.notes_text.insert("end","会后整理大家推荐的书单。")
            invoke(d,"重要")
            d.span_start_var.set("2028-02-29")
            d.start_time.set("19:08")
            d.due_date_var.set("2028-02-29")
            d.due_time_var.set("20:37")
            d.remind_var.set("提前15分钟")
            d.minutes.set("75")
            assert d.summary.get()=="2028年2月29日  19:08 — 20:37",d.summary.get()
            shot("filled",d)
            p=popup(d,d.span_start_var)
            shot("date",d)
            wheel(p,-120)
            assert p.current==date(2028,2,28)
            combos=[w for w in walk(p) if isinstance(w,ttk.Combobox)]
            wheel(combos[0],120)
            assert p.current.year==2029
            wheel(combos[1],120)
            assert p.current.month==3
            press(p,"Escape")
            assert not p.winfo_exists() and d.grab_current()==d and d.span_start_var.get()=="2028-02-29"
            p=popup(d,d.start_time)
            shot("time",d)
            wheel(p.wheels[0],-120)
            wheel(p.wheels[1],-120)
            assert p.values==[20,9]
            press(p.wheels[0],"Up")
            p.wheels[1].event_generate("<Button-1>",x=18,y=round(p.wheels[1].winfo_height()*.7))
            invoke(p,"确定")
            assert d.start_time.get()=="19:10"
            p=popup(d,d.due_time_var)
            invoke(p,"清空")
            assert not d.due_time_var.get()
            d.due_time_var.set("18:00")
            assert d.issue and "早于" in str(d.issue) and d.create.instate(["disabled"])
            shot("invalid",d)
            d.due_time_var.set("20:37")
            d.info_btn.focus_force()
            pump(a,170)
            assert d.help.tip
            shot("help",d)
            press(d.info_btn,"Escape")
            assert not d.help.tip and d.winfo_exists()
            d.title_entry.focus_force()
            pump(a,45)
            d.info_btn.event_generate("<Enter>")
            pump(a,315)
            assert d.help.tip
            d.info_btn.event_generate("<Leave>")
            pump(a,140)
            d.info_btn.invoke()
            assert d.help.tip
            d.help.close()
            invoke(d,"紧急")
            assert d.mode.get()=="manual"
            invoke(d,"自动判断")
            assert d.mode.get()=="auto" and d.urgency_control.get()<50
            invoke(d,"紧急")
            d.due_date_var.set("2028-03-02")
            d.span_color_var.set("#885599")
            d._save()
            t=core.list_tasks(c,keyword="共读会")[0]
            assert t["remind_at"]=="2028-02-29 18:55" and t["urgency"]==65 and t["urgency_mode"]=="manual"
            assert t["span_color"]=="#885599"
            assert any(x["id"]==t["id"] for x in core.day_sections(c,date(2028,3,1))[0])
            print("date/month/year wheel, leap day, time wheel/click/keyboard, error, help, manual, reminder, span OK",flush=True)
            d=app.TaskDialog(a,t)
            shot("edit",d)
            assert d.start_time.get()=="19:10" and d.due_time_var.get()=="20:37"
            d.title_var.set("被取消的编辑")
            with patch.object(app.messagebox,"askyesno",return_value=False) as guard:
                press(d.title_entry,"Escape")
                assert guard.called and d.winfo_exists()
            with patch.object(app.messagebox,"askyesno",return_value=True):
                d._cancel()
                pump(a,200)
            assert core.get_task(c,t["id"])==t
            import records
            core.set_status(c,t["id"],"已完成")
            done=core.get_task(c,t["id"])
            d=app.TaskDialog(a,done)
            d.notes_text.insert("end"," 已归还图书。")
            d._save()
            edited=core.get_task(c,t["id"])
            assert all(done[k]==edited[k] for k in ("status","completed_at","uid","span_color","remind_at"))
            d=app.TaskDialog(a,seed=records.duplicate(edited))
            assert d.status_var.get()=="待处理" and not d.task and d.color()=="#885599"
            d.title_var.set("周末讨论")
            d.color_button.invoke()
            pump(a,170)
            invoke(d.popup,"跟随分类")
            assert d.color()==d.kinds["会议"]["color"]
            d._save()
            copied=core.list_tasks(c,keyword="周末讨论")[0]
            assert not copied["completed_at"] and copied["uid"]!=done["uid"]
            print("completed edit, copy identity, color reset OK")
            d=ordinary()
            d.title_var.set("每周复习初级会计")
            d.repeat.set("每周")
            assert d.issue.field=="pattern" and d.create.instate(["disabled"])
            for i in (0,2,4):d.week[i].set(1)
            d.forever.set("指定日期结束")
            d.due_date_var.set("2028-01-03")
            d.until.set("2028-03-31")
            d.due_time_var.set("19:00")
            d.finish_time.set("20:00")
            d.remind_var.set("提前30分钟")
            d.minutes.set("60")
            d.notes_text.insert("1.0","每次复习一个章节，记录错题。")
            assert not d.issue and "一、三、五" in d.summary.get()
            shot("repeat",d)
            d._save()
            assert core.list_daily_templates(c)[-1]["weekdays"]=="135"
            # Drive the actual header entry. A hidden calendar must not leak its date.
            a.show_view("month")
            a.open_day(date(2026,12,3))
            pump(a,280)
            with patch.object(a,"wait_window") as wait:
                a.new_task()
                d=wait.call_args.args[0]
                assert d.due_date_var.get()=="2026-12-03"
                d.destroy()
                a.drawer.hide(immediate=True)
                a.new_task()
                d=wait.call_args.args[0]
                test_empty(d)
                d.destroy()
            a.show_view("today")
            d=app.TaskDialog(a,default_date=date(2026,12,3))
            assert d.due_date_var.get()=="2026-12-03" and not d.due_time_var.get()
            assert "已逾期" not in d.reason.get()
            d._clear_date()
            test_empty(d)
            d.title_var.set("仅安排日期")
            d.due_date_var.set("2027-02-29")
            assert d.issue.field=="end"
            d.due_date_var.set("2028-02-29")
            d.remind_var.set("准时")
            assert d.issue.field=="reminder"
            d.remind_var.set("不提醒")
            assert not d.issue
            d._save()
            task=core.list_tasks(c,keyword="仅安排日期")[0]
            assert task["day_only"] and not task["remind_at"]
            d=app.TaskDialog(a,task)
            assert not d.due_time_var.get()
            d.clear_date(d.due_date_var)
            d._save()
            assert core.get_task(c,task["id"])["due_at"] is None
            print("edit cancel, reset, weekly dependency and creation, calendar date, reminder dependency, date-only clear OK",flush=True)
            for q in range(4):
                d=app.TaskDialog(a,category="会议",quadrant=q)
                d.title_var.set(f"象限 {q}")
                d.due_date_var.set("2028-02-29")
                d._save()
                t=core.list_tasks(c,keyword=f"象限 {q}")[0]
                assert t["kind"]=="会议" and t["urgency_mode"]=="manual"
                assert (t["importance"]>=50)==(q<2) and (t["urgency"]>=50)==(q%2==0)
            d=ordinary()
            d.title_var.set("长标题"*110)
            d.notes_text.insert("1.0","一起整理明年的阅读计划。\n"*100)
            d.due_date_var.set("2027-12-31")
            d.due_time_var.set("23:05")
            d.remind_var.set("准时")
            d.minutes.set("32")
            d.geometry("1000x530+90+130")
            pump(a,200)
            assert d.scroll.winfo_ismapped()
            old=d.read_input()
            for widget in [d.reminder,d.duration,d.kind_combo,d.status,d.fields[str(d.due_date_var)].widget,d.fields[str(d.due_time_var)].widget]:
                wheel(widget,-120)
            assert d.read_input()==old and d.canvas.yview()[0]>0
            entry=d.fields[str(d.due_date_var)].widget
            entry.focus_force()
            pump(a)
            entry.selection_range(8,10)
            wheel(entry)
            assert d.due_date_var.get()=="2028-01-01"
            entry.selection_range(5,7)
            wheel(entry)
            assert d.due_date_var.get()=="2028-02-01"
            entry.selection_range(0,4)
            wheel(entry)
            assert d.due_date_var.get()=="2029-02-01"
            d.title_entry.focus_force()
            press(d.title_entry,"Tab")
            assert d.focus_get()!=d.title_entry
            d._save()
            d=ordinary()
            d.title_var.set("快捷操作")
            d.target(d.span_start_var)
            d.shortcut("明天")
            assert d.span_start_var.get()==str(date.today()+timedelta(days=1))
            d.start_time.set("11:07")
            d.remind_var.set("准时")
            d.clear_date(d.span_start_var)
            assert not d.start_time.get() and d.remind_var.get()=="不提醒"
            d.target(d.due_date_var)
            for name in ("今天","明天","后天","下周"):
                d.shortcut(name)
                assert d.due_date_var.get()==str(pickers.quick(name))
            d.shortcut("清空")
            d._save()
            print("4 quadrants and category, long input, Tab, scroll protection, date selection, clearing and shortcuts OK",flush=True)
            # Keyboard edits use the same validation as the wheels.
            d=ordinary()
            d.title_var.set("跨年读书分享")
            for v,value in [(d.span_start_var,"2028/12/31"),(d.start_time,"23：00"),
                            (d.due_date_var,"2029-01-01"),(d.due_time_var,"00:00")]:
                field=d.fields[str(v)].widget
                field.focus_force()
                field.insert(0,value)
                press(field,"Return")
                assert d.winfo_exists()
            assert not d.issue,d.issue
            d.event_generate("<ButtonPress-1>",x=-30,y=-20)
            pump(a,40)
            assert d.winfo_exists() and d.title_var.get()=="跨年读书分享"
            for opt in (d.duration,d.status,d.kind_combo):
                opt.event_generate("<ButtonPress-1>",x=opt.winfo_width()-12,y=opt.winfo_height()//2)
                pump(a,65)
                window=opt.tk.call("ttk::combobox::PopdownWindow",str(opt))
                assert opt.tk.call("winfo","ismapped",window),str(opt)
                opt.tk.call("ttk::combobox::Unpost",str(opt))
                pump(a,65)
            d._save()
            old=core.list_tasks(c,keyword="跨年读书分享")[0]
            assert old["span_end"]=="2028-12-31" and old["due_at"]=="2029-01-01 00:00"
            d=app.TaskDialog(a,old)
            assert not d.span_end_var.get() and d.due_time_var.get()=="00:00"
            d.notes_text.insert("end","请准时")
            d._save()
            saved=core.get_task(c,old["id"])
            assert all(saved[k]==old[k] for k in ("uid","span_start","span_end","start_time","due_at"))
            print("manual keyboard dates, outside click, dropdowns, midnight round trip OK")
            d=ordinary()
            d.title_var.set("键盘清空日期")
            d.due_date_var.set("2028-01-01")
            d.due_time_var.set("20:45")
            d.remind_var.set("提前15分钟")
            e=d.fields[str(d.due_date_var)].widget
            e.focus_force()
            pump(a,35)
            e.delete(0,"end")
            d.title_entry.focus_force()
            pump(a,90)
            assert not d.due_time_var.get() and d.remind_var.get()=="不提醒"
            d._save()
            for i,extra in enumerate(({},dict(start_time="08:15"),dict(span_end="2027-01-05"),
                                  dict(span_end="2027-01-05",due_at="2026-12-31 12:00",remind_option="准时"))):
                day=date(2026,12,29)
                key=core.create_task(c,dict(title=f"旧安排{i}",span_start=str(day),span_end=str(day),
                    importance=43,urgency=39,urgency_mode="manual") | extra)
                old=core.get_task(c,key)
                d=app.TaskDialog(a,old)
                assert bool(d.legacy.group.winfo_manager())==(i==3)
                d.notes_text.insert("end","新增备注")
                d._save()
                saved=core.get_task(c,key)
                for k in ("uid","span_start","span_end","start_time","due_at","remind_at","day_only","importance","urgency"):
                    assert saved[k]==old[k],(k,old[k],saved[k])
                assert any(t["id"]==key for t in core.day_sections(c,day)[[2,1,0,0][i]])
                if i<2:
                    assert not core.cycles.deadline(saved)
                    assert saved in month_view.month_data(c,day.year,day.month)[1][day]
                if i==2:
                    d=app.TaskDialog(a,saved)
                    d.clear_date(d.span_start_var)
                    d._save()
                    item=core.get_task(c,key)
                    assert item["day_only"] and item["due_at"][:10]=="2027-01-05"
            print("start only, old date ranges, separate due and reminder, precision, single-day calendar OK")
            assert not errors,errors
        finally:a._on_close()
        a=app.DirectorDeskApp(db)
        try:
            pump(a,260)
            d=app.TaskDialog(a)
            test_empty(d)
            assert core.get_task(a.conn,done["id"])["urgency"]==65
            print("reopen defaults and previous manual score OK")
        finally:a._on_close()


if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
