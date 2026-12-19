"""Regression checks with isolated databases and real Tk events."""
from visual_check import app, core, desk, date, timedelta, Path, tempfile, settle, shot
import sys
from types import SimpleNamespace

def test_home():
    app.enable_dpi_awareness()
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"desk.db"
        a=app.DirectorDeskApp(path)
        a.report_callback_exception=lambda *args:errors.append(args)
        day=date.today()
        c=a.conn
        d=a.desk
        def click(label,index=0):
            box=[b for b,f,l in d.regions if l==label][index]
            click_box(box)
        def click_box(box):
            x,y,u,v=box
            for e in ("<ButtonPress-1>","<ButtonRelease-1>"):
                d.event_generate(e,x=round((x+u)/2),y=round((y+v)/2))
            settle(a)
        try:
            settle(a)
            a.geometry("1040x660+20+20")
            settle(a)
            assert not any(d.rows)
            if "--shots" in sys.argv:shot(a,"empty")
            width,height=a.winfo_width(),a.winfo_height()
            x0,y0=a.winfo_x(),a.winfo_y()
            d.press(SimpleNamespace(x=8,y=18,x_root=x0+8,y_root=y0+18))
            for n in (12,36,60):
                d.move(SimpleNamespace(x_root=x0+8+n,y_root=y0+58))
            d.release(SimpleNamespace(x=8,y=18))
            assert d.drag_job is None and d.drag is None
            settle(a)
            print("move",x0,y0,a.winfo_x(),a.winfo_y(),width,height,a.winfo_width(),a.winfo_height())
            assert a.winfo_x()>x0 and a.winfo_y()>y0
            assert (a.winfo_x(),a.winfo_y())==(x0+60,y0+40)
            assert (width,height)==(a.winfo_width(),a.winfo_height())
            if sys.platform=="win32":
                for state in ("zoomed","normal"):
                    click("最大化")
                    assert a.state()==state
                click("最小化")
                assert a.state()=="iconic"
                a.deiconify()
                for _ in range(6):
                    settle(a)
                    if a.winfo_ismapped() and d.winfo_width()>300:break
            tid=core.create_task(c,dict(title="待办甲"))
            a.refresh_current()
            settle(a)
            assert list(map(len,d.rows))==[0,1,0]
            for done in (True,False):
                click("完成或恢复")
                assert (core.get_task(c,tid)["status"]=="已完成")==done
            for i in range(24):
                core.create_task(c,dict(title="调研长期计划"*24+str(i),due_at=f"{day} {23-i:02d}:15",remind_option="不提醒"))
            for i in range(5):
                core.create_daily_template(c,dict(title="练字"+str(i)))
                core.create_task(c,dict(title="资料校订"+str(i),span_start=str(day-timedelta(days=1)),span_end=str(day+timedelta(days=1))))
            a.refresh_current()
            settle(a)
            assert list(map(len,d.rows))==[29-len(d.late),1,5]
            assert len({t["id"] for rows in (*d.rows,d.late) for t in rows})==35
            assert all(len(desk.sections(c,day+timedelta(days=n))[0])==5 for n in (-1,1))
            assert (d.late or d.rows[0][5:])[0]["due_at"].endswith("00:15")
            click("完成或恢复",1)
            assert d.rows[2][0]["status"]=="已完成"
            click("翻页",1)
            assert d.offset[0]==d.capacities[0]
            w=d.memo()
            note="周末计划：带上画本，去河边写生。"*18
            next(t for t in w.winfo_children() if isinstance(t,desk.tk.Text)).insert("1.0",note)
            w.focus_force()
            a.update()
            w.event_generate("<Control-Return>")
            settle(a)
            assert core.get_setting(c,"desk.memo","")==note
            d.month=2023,12
            d.draw()
            click("下月")
            assert d.month==(2024,1)
            click("下月")
            assert len(d.days)==29
            d.month=2026,3
            d.draw()
            assert len(d.days)==31 and len({b[1] for b in d.days.values()})==6
            for dpi in (96,120,144):
                a.tk.call("tk","scaling",dpi/72)
                d.draw()
                settle(a)
                assert all(0<=x<u<=d.winfo_width() and 0<=y<v<=d.winfo_height() for (x,y,u,v),_,_ in d.regions)
            if "--shots" in sys.argv:shot(a,"dense")
            click_box(d.days[date(2026,3,31)])
            assert a.current_view=="today" and not a.drawer.visible and d.home_day==date(2026,3,31)
            click("日历")
            assert a.current_view=="month"
            a.open_day(date(2026,3,31))
            assert a.drawer.visible and a.cal_selected==date(2026,3,31)
            if "--shots" in sys.argv:shot(a,"calendar-small")
            click("今日")
            click("搜索")
            assert d.search_window.winfo_ismapped()
            d.search_window.destroy()
            a.show_all_tasks()
            assert a.current_view=="all"
            assert not errors,errors
        finally:a._on_close()
        a=app.DirectorDeskApp(path)
        try:
            settle(a)
            for attempt in range(8):
                if hasattr(a.desk,"rows"):break
                settle(a)
            print("restart",a.current_view,a.state(),a.desk.winfo_width())
            assert core.get_setting(a.conn,"desk.memo","")==note
            assert len(a.desk.rows[2])==5 and a.desk.rows[2][0]["status"]=="已完成"
        finally:a._on_close()
        print("desk OK")

if __name__=="__main__":test_home()
