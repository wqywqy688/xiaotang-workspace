"""Real Tk event regression for the visible calendar. All data is temporary."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import app
import core
import month_view
from test_interactions import pump


def check(page, mounted=True):
    grid, panel = page.bounds
    l,t,r,b = grid
    x,y,u,v = panel
    assert l<r and t<b and x<=u and y<=v
    if page.side:
        assert r<=x and t==y and b==v
    else:
        assert b<=y and l==x and r==u
    widths = []
    for week in page.weeks:
        assert len(week)==7
        for i,value in enumerate(week):
            a,h,c,k = page.cells[value]
            assert l<=a<c<=r and t<=h<k<=b
            widths.append(c-a)
            if i:
                assert abs(page.cells[week[i-1]][2]-a)<.001
            xy = page.d.coords(page.cell_items[value])
            assert all(abs(v1-v2)<.01 for v1,v2 in zip(xy,(a,h,c,k)))
    assert max(widths)-min(widths)<.001
    frame = page.a.drawer
    if mounted and frame.winfo_ismapped():
        fx,fy = frame.winfo_x(),frame.winfo_y()
        assert x<=fx and y<=fy and fx+frame.winfo_width()<=u and fy+frame.winfo_height()<=v


def run():
    app.enable_dpi_awareness()
    with TemporaryDirectory() as temp:
        db = Path(temp)/"calendar-demo.db"
        a = app.DirectorDeskApp(db)
        c,d,detail = a.conn,a.desk,a.drawer
        errors = []
        a.report_callback_exception=lambda *args:errors.append(args)
        def resize(w,h):
            a.geometry(f"{w}x{h}+0+0")
            pump(a,240)
            a.geometry(f"{2*w-a.winfo_width()}x{2*h-a.winfo_height()}+0+0")
            pump(a,245)
            assert abs(d.winfo_width()-a.winfo_width())<=1
            check(d.page)

        def click(value):
            x,y,u,v = d.page.cells[value]
            px,py = round((x+u)/2),round((y+v)/2)
            for action in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
                d.event_generate(action,x=px,y=py)
            assert detail.day==value and a.cal_selected==value

        def task(title,**data):
            return core.create_task(c,dict(title=title,remind_option="不提醒",**data))

        try:
            pump(a,240)
            core.set_setting(c,"alerts","0")
            core.set_setting(c,"start.view","month")
            a.cal_selected = date(2026,8,1)
            a.cal_year,a.cal_month=2026,8
            a.show_view("month")
            resize(1584,990)
            assert not detail.visible and not detail.winfo_ismapped()
            assert len(d.page.weeks)==6
            before = d.page.cells.copy()
            title = "小棠读书会夏季分享会材料与志愿者时间安排"*18
            first = task(title,due_at="2026-08-08 08:00")
            for i in range(80):
                task(f"小组活动 {i+1}",due_at="2026-08-08 14:20")
            for i in range(6):
                task(f"跨周资料整理 {i+1}",span_start=f"2026-08-0{i+1}",span_end="2026-08-13")
            a.refresh_current()
            page = d.page
            assert page.cells==before
            check(page)
            bg = d.photo
            nav = d.find_withtag("bar")
            cell_ids = page.cell_items.copy()
            steps = []
            original = detail.reposition

            def record(value):
                original(value)
                check(d.page,False)
                steps.append(round(value,3))

            with patch.object(detail,"reposition",record), patch.object(
                    month_view,"month_data",side_effect=AssertionError("month reloaded")):
                click(date(2026,8,8))
                pump(a,320)
                check(page)
                assert page.side and detail.visible and detail.fraction==1
                assert d.photo is bg and nav==d.find_withtag("bar")
                assert len(detail.groups[0])==6 and len(detail.groups[1])==81
                assert len(detail.list.rows)==87
                top,bottom,left,caption = detail.list.rows[first]
                assert detail.list.itemcget(caption,"text")==title
                assert bottom-top>70 and detail.list.bbox(caption)[2]<=detail.list.row_width
                assert detail.scroll.winfo_ismapped()
                detail.list.event_generate("<MouseWheel>",delta=-120,x=22,y=75)
                pump(a,25)
                pos = detail.position()[0]
                assert pos>0
                widths = page.cells.copy()
                count = len(steps)
                for n in [9,15,16,22,23,29,30,8]:
                    click(date(2026,8,n))
                    pump(a,12)
                    check(page)
                    assert page is d.page and widths==page.cells and cell_ids==page.cell_items
                    assert detail.fraction==1 and len(steps)==count
                assert abs(detail.position()[0]-pos)<.01
                assert d.itemcget(page.cell_items[date(2026,8,8)],"fill")=="#e3edd0"
                print("full, 6 rows, 6 spans, 81 appointments, long wrap, separate scroll, weekends, retained calendar OK")
                print("open",steps)
                steps.clear()
                detail.close_button.invoke()
                pump(a,280)
                assert page.cells==before and not detail.winfo_ismapped()
                print("close",steps)
                for n in range(6):
                    click(date(2026,8,n+1))
                    pump(a,43)
                    detail.hide()
                    pump(a,33)
                click(date(2026,8,9))
                pump(a,325)
                assert detail.fraction==1 and detail.day==date(2026,8,9)
                check(page)
            a._shift_month(1)
            pump(a,100)
            check(d.page)
            assert len(d.page.weeks)==5 and detail.day==date(2026,9,1) and detail.visible
            # Click the painted row and its check mark, then verify both views.
            selected = date(2026,9,1)
            key = task("会议提纲",due_at="2026-09-01 16:30")
            a.refresh_current()
            pump(a,100)
            def row_click(mark=False):
                top,_,left,_ = detail.list.rows[key]
                detail.list.event_generate("<ButtonPress-1>",
                    x=12 if mark else left+4,y=round(top+12-detail.list.canvasy(0)))
                pump(a,110)
            def rename():
                dialog = a.grab_current()
                if isinstance(dialog,app.TaskDialog):
                    dialog.title_var.set("交付提纲")
                    dialog._save()
            a.after(180,rename)
            row_click()
            item = d.page.ids[("event",selected,0)]
            assert d.itemcget(item,"text")=="交付提纲"
            assert detail.list.itemcget(detail.list.rows[key][3],"text")=="交付提纲"
            row_click(True)
            assert core.get_task(c,key)["status"]=="已完成" and "✓" in d.itemcget(item,"text")
            row_click(True)
            assert d.itemcget(item,"text")=="交付提纲" and detail.visible
            print("painted title click -> edit, completion and undo in both calendar and agenda OK")
            a.open_day(date(2026,12,31))
            detail.next.invoke()
            assert detail.day==date(2027,1,1) and detail.visible
            a._go_today()
            assert detail.day==date.today()
            another_day = date.today().replace(day=2 if date.today().day!=2 else 3)
            click(another_day)
            assert ("today",date.today()) in d.page.ids and ("chosen" in d.page.ids)
            assert d.itemcget(d.page.ids["chosen"],"outline")
            with patch.object(month_view,"month_data",side_effect=AssertionError("query on resize")):
                for dims in ((1040,660),(768,840),(390,700),(330,380),(1440,880)):
                    resize(*dims)
                    assert detail.visible and d.page.side==(dims[0]>1040)
                    assert detail.title.winfo_reqwidth()<=detail.title.winfo_width()
                    assert d.page.selected==another_day and detail.day==another_day
                    assert all(b.winfo_ismapped() for b in (detail.close_button,detail.new,detail.toggle))
                    print("client",dims,"side" if d.page.side else "stack",d.page.bounds)
            for dpi,side in ((96,True),(144,False)):
                a.tk.call("tk","scaling",dpi/72)
                resize(1180,760)
                assert d.page.side==side
            a.show_view("memo")
            assert not detail.visible
            a.back()
            pump(a,210)
            assert detail.visible and detail.day==another_day
            assert not errors,errors
            print("month/year, today vs selected, rapid interruption, resize, DPI threshold, return OK")
        finally:
            a._on_close()
        for opened in (True,False):
            a = app.DirectorDeskApp(db)
            try:
                pump(a,350)
                assert a.current_view=="month" and a.drawer.visible==opened
                assert a.drawer.winfo_ismapped()==opened
                if opened:
                    a.desk.focus_force()
                    pump(a,50)
                    a.desk.event_generate("<Escape>")
                    pump(a,290)
                    assert not a.drawer.visible and a.drawer.fraction==0
            finally:
                a._on_close()
        print("restart open, Esc, restart closed OK")


if __name__=="__main__":
    run()
