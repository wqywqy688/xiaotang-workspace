from pathlib import Path
import tempfile, math, sys
import app,core,priority,design
from test_today import walk
from datetime import date
from unittest.mock import patch

def shot(w,name):
    if "--shots" in sys.argv:
        from PIL import ImageGrab
        import ctypes
        w.update()
        im=ImageGrab.grab(window=ctypes.windll.user32.GetParent(w.winfo_id()))
        Path("test-output").mkdir(exist_ok=True)
        im.save(Path("test-output")/(name+".png"))
        im.thumbnail((560,380))

def dense():
    tasks=[dict(id=k,importance=(k*37)%101,urgency=(k*47)%101) for k in range(1200)]
    tasks.extend(dict(id=k,importance=50,urgency=50) for k in range(1200,1600))
    for width,height in [(335,300),(820,610)]:
        groups=priority.clusters(tasks,(0,0,width,height),68)
        assert sorted(t["id"] for x,y,g in groups for t in g)==list(range(len(tasks)))
        for n,(x,y,g) in enumerate(groups):
            assert all(math.hypot(x-u,y-v)>=32 for u,v,_ in groups[:n])
            assert all((x>=width/2)==(t["urgency"]>=50) and (y<=height/2)==(t["importance"]>=50) for t in g)
        print("dense",len(tasks),len(groups),"markers")

def run(folder,dpi):
    original=app.tk.Tk.__init__
    def init(self,*args,**kw):
        original(self,*args,**kw)
        self.tk.call("tk","scaling",dpi/72)
    with patch.object(app.tk.Tk,"__init__",init):
        a=app.DirectorDeskApp(folder/f"demo{dpi}.db")
    c=a.conn
    errors=[]
    a.report_callback_exception=lambda *e:errors.append(e)
    try:
        a.geometry("1040x660+0+0")
        keys=[]
        for i in range(45):
            k=core.create_task(c,dict(title="核对春季读书会场地清单及各组志愿者报名信息与活动物资预算明细" if not i else f"青禾书社 · 校对第{i}期活动手册",
                notes="核对分会场名单。"*100,importance=78,urgency=81,due_at=str(date.today())+" 19:00",remind_option="不提醒"))
            keys.append(k)
        for name,u,i in [("安排下周选书会",15,75),("整理旧刊",21,32),("通知印刷社",70,22),("补充书目",38,60)]:
            core.create_task(c,dict(title=name,importance=i,urgency=u))
        k=keys[0]
        for state in ("进行中","已暂停","待处理","已完成","待处理"):
            core.set_status(c,k,state)
        a.show_view("quadrant")
        a.update()
        def click_group():
            cv=a.quad_canvas
            x,y,r,b=cv.coords("ring:"+str(k))
            x,y=round((x+r)/2),round((y+b)/2)
            for e in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
                cv.event_generate(e,x=x,y=y)
            a.update()
            return x,y
        if dpi==120:shot(a,"quadrant")
        x,y=click_group()
        w=a.picker
        assert len(w.tree.get_children())==45
        w.tree.selection_set(str(keys[12]))
        w.tree.focus_force()
        a.update()
        if dpi==120:shot(w,"group")
        w.tree.event_generate("<Return>")
        a.update()
        assert a.quad_side_tree.selection()==(str(keys[12]),)
        cv=a.quad_canvas
        cv.focus_force()
        a.update()
        # Move 45 score units across the centre irrespective of canvas width.
        dx=round((a.quad_bounds[2]-a.quad_bounds[0])*.45)
        def move(t,cancel=False):
            cv.event_generate("<Motion>",x=x,y=y,time=t)
            cv.event_generate("<ButtonPress-1>",x=x,y=y,time=t+10)
            cv.event_generate("<B1-Motion>",x=x-dx,y=y+130,time=t+40)
            if cancel: cv.event_generate("<Escape>")
            cv.event_generate("<ButtonRelease-1>",x=x-dx,y=y+130,time=t+70)
            a.update()
        move(5000,True)
        assert core.get_task(c,keys[12])["urgency"]==81
        move(9000)
        assert core.get_task(c,keys[12])["urgency"]<50
        assert all(core.get_task(c,v)["urgency"]==81 for v in keys if v!=keys[12])
        # Tk recognizes double clicks by position and timestamp.
        cv=a.quad_canvas
        x0,y0,x1,y1=cv.coords("ring:"+str(keys[12]))
        with patch.object(a,"edit_task") as edit:
            for tick in (12000,12100):
                for event in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
                    cv.event_generate(event,x=round((x0+x1)/2),y=round((y0+y1)/2),time=tick)
            a.update()
            edit.assert_called_once_with(keys[12])
        a.show_view("all")
        a.update()
        a._all_select_single(k)
        a.update()
        if dpi==120: shot(a,"all")
        a.all_action_buttons["history"].invoke()
        a.update()
        w=a.history_window
        assert len(w.tree.get_children())==5
        assert w.tree.item(w.tree.get_children()[0],"values")[1:]==("已完成","待处理")
        if dpi==120:shot(w,"history")
        w.close()
        d=app.TaskDialog(a,task=core.get_task(c,k))
        a.update()
        if dpi==120:shot(d,"edit")
        assert not d.urgency_control.entry.winfo_ismapped()
        assert d.urgency_control.get()==core.get_task(c,k)["urgency"]
        history=next(w for w in walk(d) if isinstance(w,app.ttk.Button) and w.cget("text")=="状态历史")
        history.invoke()
        a.update()
        child=d.grab_current()
        assert child is not d and len(child.tree.get_children())==5
        child.close()
        assert d.grab_current()==d
        d._save()
        assert len(core.status_history(c,k))==5
        assert core.get_task(c,k)["urgency"]==81
        for size in ("1040x660","1440x880"):
            a.geometry(size)
            a.update()
            for b in a.all_action_buttons.values():
                assert b.winfo_ismapped() and b.winfo_width()>=b.winfo_reqwidth()
            assert a.all_detail.notes.winfo_height()>100
            for b in walk(a.view_area):
                if isinstance(b,app.ttk.Combobox):
                    assert b.winfo_ismapped() and b.winfo_width()>=b.winfo_reqwidth(),(dpi,b.winfo_width(),b.winfo_reqwidth())
        assert not errors,errors
        print("RC2",dpi,"ok")
    finally:
        c.close()
        a.destroy()

if __name__=="__main__":
    app.enable_dpi_awareness()
    dense()
    with tempfile.TemporaryDirectory() as folder:
        for dpi in (120,96,144):run(Path(folder),dpi)

def check_data(folder):
    db=folder/"protection.db"
    c=core.connect(db)
    from datetime import datetime,timedelta
    now=datetime.now().replace(second=0,microsecond=0)
    test_keys=[]
    for n,duration in [(600,5),(300,90),(-1,1),(40,5)]:
        due=(now+timedelta(minutes=n)).strftime(core.TIME_FMT)
        test_keys.append(core.create_task(c,dict(title="排程测试",minutes=duration,due_at=due)))
    actual=[t["id"] for t in sorted(core.list_quadrant_tasks(c),key=priority.order)]
    assert actual==[test_keys[i] for i in (2,3,1,0)]
    for task in test_keys:
        core.set_status(c,task,"已归档")
    assert not core.list_tasks(c) and not core.list_today(c) and not core.list_quadrant_tasks(c)
    assert len(core.list_tasks(c,status="已归档"))==4
    assert not core.list_month_tasks(c,now.year,now.month)
    print("automatic ordering and archive filters passed")
    key=core.create_daily_template(c,{"title":"每日核对","repeat_time":"15:30"})
    item=core.list_daily_instances(c)[0]["id"]
    core.update_task(c,item,{"importance":43,"urgency":7,"urgency_mode":"manual"})
    core.update_daily_template(c,key,{"repeat_time":"16:00"})
    t=core.get_task(c,item)
    assert (t["importance"],t["urgency"],t["urgency_mode"])==(43,7,"manual")
    core.set_status(c,item,"已归档")
    core.delete_daily_template(c,key)
    assert core.get_task(c,item)["status"]=="已归档"
    c.close()
    c=core.connect(db)
    assert core.status_history(c,item)[0][2]=="已归档"
    c.execute("pragma user_version=55")
    c.close()
    before=db.read_bytes()
    try:
        core.connect(db)
    except ValueError:
        assert db.read_bytes()==before
    else:
        raise AssertionError("future schema accepted")
    print("daily override, archive, history restart and future schema protected")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:check_data(Path(folder))
