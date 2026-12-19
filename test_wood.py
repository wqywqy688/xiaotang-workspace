"""Secondary windows, keyboard/pointer interaction and native window visibility."""
from test_form_ux import app, core, tk, ttk, capture, Path, sys, tempfile, pump, walk, date, traceback
from datetime import datetime,timedelta
from visual_check import populate
import actions, notes, wood_ui, prompts, pickers, center


def front(w):
    assert w.winfo_ismapped()
    if sys.platform!="win32":return True
    import ctypes as ct
    from ctypes import wintypes as wt
    api=ct.windll.user32
    api.GetAncestor.restype=api.WindowFromPoint.restype=wt.HWND
    pt=wt.POINT(w.winfo_rootx()+24,w.winfo_rooty()+24)
    return api.GetAncestor(wt.HWND(w.winfo_id()),2)==api.GetAncestor(wt.HWND(api.WindowFromPoint(pt)),2)


def isolate_windows(a):
    """Keep this test and its own dialogs together if another process occludes it."""
    if sys.platform!="win32" or front(a):return
    import ctypes as ct, os
    from ctypes import wintypes as wt
    api=ct.windll.user32
    other=api.WindowFromPoint(wt.POINT(a.winfo_rootx()+24,a.winfo_rooty()+24))
    pid=wt.DWORD()
    api.GetWindowThreadProcessId(wt.HWND(other),ct.byref(pid))
    if pid.value==os.getpid():return
    print("external window detected, isolating only test windows")
    a.attributes("-topmost",True)
    def elevate(e):
        w=e.widget
        if isinstance(w,tk.Toplevel) and not w.attributes("-topmost"):
            w.attributes("-topmost",True)
    a.bind_all("<Map>",elevate,add="+")


def run(out=None):
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as folder:
        a=app.DirectorDeskApp(Path(folder)/"wood.db")
        c,d=a.conn,a.desk
        errors=[]
        a.report_callback_exception=lambda *exc:errors.append(traceback.format_exception(*exc))
        def settle(ms=180):
            pump(a,ms)
            assert not errors,errors
        def snap(n,w=None):
            w=w or a
            settle()
            if not front(w):
                w.lift()
                settle()
            assert front(w),n
            capture(a,out,errors,n,w)
        def key(widget,name):
            widget.focus_force()
            settle(24)
            widget.event_generate("<"+name+">")
            settle(230)  # Wait through the 140 ms close transition plus a Windows timer tick.
        def open_box(box):
            assert isinstance(box,wood_ui.Choice)
            box.event_generate("<Button-1>",x=box.winfo_width()-14,y=13)
            settle(155)
            panel=box.panel
            assert panel and front(panel) and panel.grab_current()==panel
            root=box.winfo_toplevel()
            x,y=panel.winfo_rootx()-root.winfo_rootx(),panel.winfo_rooty()-root.winfo_rooty()
            assert x>=0 and y>=0 and x+panel.winfo_width()<=root.winfo_width()+1 and y+panel.winfo_height()<=root.winfo_height()+1
            return panel
        def choose(box,n):
            p=open_box(box)
            for _ in range(n):key(p.cv,"Down")
            key(p.cv,"Return")
            settle()
        def click(label):
            next(fn for _,fn,name in d.regions if name==label)()
            settle()
        def invoke(w,text):
            next(b for b in walk(w) if isinstance(b,(ttk.Button,tk.Button)) and b.cget("text")==text).invoke()
            settle()
        try:
            core.set_setting(c,"alerts","0")
            a.geometry("1040x660+36+18")
            settle(330)
            isolate_windows(a)
            populate(a)
            a.show_view("board")
            settle(320)
            b=d.widgets[0]
            b.state(["disabled"])
            b.open_choices()
            assert b.panel is None
            b.state(["!disabled"])
            p=open_box(b)
            assert p.down and p.values[0]=="全部分类" and p.box.palette
            p.cv.event_generate("<Enter>",x=30,y=8)
            p.cv.event_generate("<Motion>",x=30,y=p.row+12,state=0)
            settle()
            assert p.index==1
            key(p.cv,"Escape")
            assert not b.panel and b.get()=="全部分类"
            p=open_box(b)
            p.event_generate("<Button-1>",x=-20,y=1)
            settle()
            assert b.panel is None and b.get()=="全部分类"
            choose(b,1)
            assert d.kind=="会议"
            choose(d.widgets[1],3)
            assert d.page.order=="manual"
            snap("board-small")
            click("坐标视图")
            assert d.coordinate
            snap("coordinates")
            click("列表视图")
            a.show_view("memo")
            settle()
            p=open_box(d.widgets[0])
            assert p.box.palette==notes.COLORS
            p.cv.event_generate("<Enter>",x=40,y=9)
            p.cv.event_generate("<Button-1>",x=40,y=p.row+12)
            settle()
            assert d.color==next(iter(notes.COLORS))
            w=d.memo()
            snap("note-edit",w)
            key(w.body,"Escape")
            a.show_view("cycles")
            settle()
            click("更多")
            assert front(a.rule_menu)
            key(a.rule_menu,"Escape")
            assert not a.rule_menu.winfo_exists()
            choose(d.widgets[0],1)
            assert d.state_filter=="启用"
            click("每周")
            assert d.period=="每周"
            click("全部周期")
            print("disabled, hover, keyboard, Escape, outside, board, note colors, switches, filters and menu OK")
            a.show_view("preferences")
            for section in center.SECTIONS:
                d.section=section
                d.draw()
                settle(85)
                if section=="提醒设置":snap("settings-alerts")
            d.section="通用设置"
            a.show_view("today")
            settle(250)
            dlg=app.TaskDialog(a)
            settle()
            p=open_box(dlg.duration)
            remaining=dlg.winfo_rooty()+dlg.winfo_height()-dlg.duration.winfo_rooty()-dlg.duration.winfo_height()
            assert remaining<p.h and not p.down
            snap("upward",dlg)
            key(p.cv,"Escape")
            assert a.grab_current()==dlg
            cal=pickers.choose_date(dlg,target=dlg.due_date_var)
            settle()
            year=next(w for w in walk(cal) if isinstance(w,wood_ui.Choice))
            p=open_box(year)
            first=p.start
            p.cv.event_generate("<MouseWheel>",delta=-120,x=20,y=13)
            settle(100)
            assert p.start>first
            key(p.cv,"Escape")
            assert a.grab_current()==cal
            key(cal,"Escape")
            assert a.grab_current()==dlg
            dlg.destroy()
            print("upward dropdown and nested year wheel, focus and grab restoration OK")
            for i in range(14):
                core.create_task(c,dict(title=f"会计小组讨论 {i+1}",kind="会议",status="已完成" if i<3 else "待办",
                    due_at=(datetime.now()-timedelta(minutes=30+i)).strftime(core.TIME_FMT),remind_option="准时"))
            w=d.search()
            w.word.set("会计")
            snap("search-small",w)
            assert w.results.tag_ranges("match")
            key(w.entry,"Down")
            assert w.index==1
            invoke(w,"清除")
            assert not w.word.get()
            w.word.set("不存在的内容")
            snap("search-empty",w)
            key(w.entry,"Escape")
            w=d.reminders()
            snap("alerts-small",w)
            invoke(w,"全部标为已读")
            next(b for b in walk(w) if isinstance(b,ttk.Radiobutton) and "未读" in str(b.cget("text"))).invoke()
            settle()
            assert any("当前没有" in str(b.cget("text")) for b in walk(w) if isinstance(b,tk.Label))
            key(w,"Escape")
            w=actions.browse(a)
            w.when.set("自定义")
            settle()
            assert w.tree.get_children()
            w.bounds_vars[1].set("2024-02-31")
            settle()
            assert not w.tree.get_children()
            assert next(b for b in walk(w) if isinstance(b,ttk.Button) and b.cget("text")=="撤销完成").instate(["disabled"])
            w.bounds_vars[1].set(str(date.today()))
            w.q.set("会计")
            assert len(w.tree.get_children())==3
            snap("records-dates",w)
            assert w.entry.winfo_width()>100
            key(w.entry,"Escape")
            assert not w.winfo_exists()
            def dismiss():
                dlg=a.grab_current()
                try:
                    snap("confirm",dlg)
                    assert dlg.winfo_height()<250
                finally:dlg.event_generate("<Escape>")
            a.after(210,dismiss)
            assert not prompts.askyesno("确认删除","删除后可在回收站恢复。",a)
            settle()
            print("all settings, search, scrolling, unread, date filter, invalid input, confirmation Escape OK")
            a.show_view("month")
            settle()
            panel=a.drawer
            for width,height,side in [(1040,660,False),(1584,990,True)]:
                a.geometry(f"{width}x{height}+20+20")
                settle(335)
                panel.render(date.today())
                panel.reposition(.48)
                settle(70)
                assert d.page.side==side and panel.slide and not panel.winfo_ismapped()
                items=d.find_withtag("agenda_slide")
                assert items and d.find_withtag("agenda_clip")
                panel.reposition(.62)
                assert items==d.find_withtag("agenda_slide")
                panel.render(date.today()+timedelta(days=1))
                panel.reposition(.78)
                assert d.find_withtag("agenda_slide")!=items
                panel.reposition(1)
                settle()
                assert panel.winfo_ismapped() and not d.find_withtag("agenda_clip")
                panel.reposition(.4)
                panel.hide(immediate=True)
                assert not panel.slide and not d.find_withtag("agenda_slide")
            print("slide reuse, mid-transition day change, live controls, cancellation and cleanup on both axes OK")
        finally:a._on_close()

if __name__=="__main__":run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
