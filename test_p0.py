from datetime import datetime,timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
import sqlite3, app, core, priority
from test_today import walk

def checks(root):
    values = [0,24,25,49,50,79,80,100]
    assert [core.urgency_label(x) for x in values]==["无需着急"]*2+["近期处理"]*2+["尽快处理"]*2+["立即处理"]*2
    assert [core.importance_label(x) for x in values]==["一般"]*4+["重要"]*4
    now=datetime(2026,12,31,23,55)
    for n,v in [(-1,90),(30,90),(31,65),(240,65),(241,37),(2880,37),(2881,12)]:
        assert priority.evaluate((now+timedelta(minutes=n+priority.PREP+50)).isoformat(),50,now)[0]==v
    db=root/"demo.db"
    c=core.connect(db)
    k=core.create_task(c,dict(title="预约茶室",due_at="2020-01-01 12:00"))
    assert core.get_task(c,k)["urgency"]==90
    core.mark_notified(c,[k])
    core.update_task(c,k,{"notes":"备注"})
    assert core.get_task(c,k)["notified"]==1
    core.update_priority(c,k,93,7)
    assert core.is_overdue(core.get_task(c,k))
    core.update_task(c,k,{"due_at":"2021-01-01 12:00"})
    c.close()
    c=core.connect(db)
    assert core.get_task(c,k)["urgency"]==7
    core.update_task(c,k,{"urgency_mode":"auto"})
    assert core.get_task(c,k)["urgency"]==90
    for status in ["进行中","已暂停","已完成","已归档","待处理"]:
        core.set_status(c,k,status)
        assert bool(core.list_quadrant_tasks(c))==(status in ["进行中","待处理"])
        if status=="已暂停": assert not core.due_reminders(c)
        if status=="已完成": assert core.get_task(c,k)["completed_at"]
    assert c.execute("select count(*) from transitions").fetchone()[0]==5
    t=core.create_daily_template(c,dict(title="浇花",repeat_time="09:00"))
    core.ensure_daily_instances(c)
    assert core.ensure_daily_instances(c)==0
    item=core.list_daily_instances(c)[0]["id"]
    core.set_status(c,item,"已完成")
    core.delete_daily_template(c,t)
    assert core.get_task(c,item)["status"]=="已完成"
    core.backup_db(c,root/"backup.db")
    c.close()
    c=core.connect(root/"backup.db")
    assert core.get_task(c,k)["importance"]==93
    c.execute("pragma user_version=99")
    core.init_db(c)
    assert c.execute("pragma user_version").fetchone()[0]==99
    c.close()
    print("rules, persistence, reminders, lifecycle, repeats and backup passed")

def ui(root,dpi):
    original=app.tk.Tk.__init__
    def scaled(self,*args,**kw):
        original(self,*args,**kw)
        self.tk.call("tk","scaling",dpi/72)
    app.tk.Tk.__init__=scaled
    a=app.DirectorDeskApp(root/f"{dpi}.db")
    app.tk.Tk.__init__=original
    errors=[]
    def alert(*args,**kwargs): raise AssertionError(args)
    app.messagebox.showwarning=app.messagebox.showerror=alert
    a.report_callback_exception=lambda *e:errors.append(e)
    try:
        a.geometry("1040x660")
        c=a.conn
        k=core.create_task(c,dict(title="社区共读计划"*12,notes="会议纪要"*500))
        j=core.create_task(c,dict(title="领取书签"))
        d=app.TaskDialog(a,task=core.get_task(c,k))
        u=d.urgency_control
        assert d.mode.get()=="auto"
        for v in (0,24,25,49,50,79,80,100):
            u.entry_var.set(str(v))
            assert u.choice_var.get()==core.urgency_label(v)
        assert d.mode.get()=="manual"
        for w in walk(u):
            if isinstance(w,app.ttk.Radiobutton) and w.cget("text") in core.URGENCY_CHOICES:
                w.invoke()
                assert u.get()==core.URGENCY_TEXT_VALUES[w.cget("text")]
        d.mode.set("auto")
        assert u.get()==12
        print("dialog"); d._save()
        print("quad"); a.show_view("quadrant")
        a.update()
        canvas=a.quad_canvas
        def point(key):
            x,y,r,b=canvas.coords("ring:"+str(key))
            return round((x+r)/2),round((y+b)/2)
        assert point(k)!=point(j)
        def drag(dx,dy,cancel=False):
            canvas.unbind("<Double-Button-1>")
            x,y=point(k)
            canvas.event_generate("<Motion>",x=x,y=y)
            canvas.event_generate("<ButtonPress-1>",x=x,y=y)
            canvas.event_generate("<B1-Motion>",x=x+dx,y=y+dy)
            if cancel: a._cancel_drag(); canvas.event_generate("<ButtonRelease-1>",x=x+dx,y=y+dy)
            else: canvas.event_generate("<ButtonRelease-1>",x=x+dx,y=y+dy)
            a.update()
        drag(80,-80,True)
        assert core.get_task(c,k)["importance"]==25
        drag(0,-170)
        t=core.get_task(c,k)
        assert t["importance"]>=50 and t["urgency_mode"]=="auto",t
        canvas=a.quad_canvas
        drag(220,0)
        t=core.get_task(c,k)
        assert t["urgency"]>=50 and t["urgency_mode"]=="manual",t
        tree=a.quad_side_tree
        key=tree.get_children()[1]
        tree.selection_set(key)
        next(w for w in walk(a.view_area) if isinstance(w,app.ttk.Button) and w.cget("text")=="上移").invoke()
        a.update()
        assert a.quad_side_tree.get_children()[0]==key
        assert core.get_task(c,k)["urgency"]==t["urgency"]
        for size in ("1040x660","1440x880"):
            a.geometry(size)
            a.show_view("all")
            a.update()
            print(dpi,size,[(key,b.winfo_width(),b.winfo_reqwidth()) for key,b in a.all_action_buttons.items()])
            assert all(b.winfo_ismapped() and b.winfo_width()>=b.winfo_reqwidth() for b in a.all_action_buttons.values())
        assert a.theme_name=="原木书桌"
        from unittest.mock import patch
        class NextYear(datetime):
            @classmethod
            def now(cls):
                return cls(datetime.now().year+1,1,1,0,15)
        a._last_date=a.cal_selected=NextYear.now().date()-timedelta(days=1)
        with patch.object(app,"datetime",NextYear):
            a._update_clock()
        assert a.cal_selected==NextYear.now().date() and a.cal_month==1
        assert not errors,errors
    finally:
        a.conn.close()
        a.destroy()

if __name__=="__main__":
    app.enable_dpi_awareness()
    with TemporaryDirectory() as d:
        checks(Path(d))
        for dpi in (96,120,144):
            ui(Path(d),dpi)
    print("P0 passed")
