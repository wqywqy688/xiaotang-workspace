from visual_check import *
from unittest.mock import patch
import notes,worktop
from test_today import walk

def run():
    app.enable_dpi_awareness()
    original=app.tk.Tk.__init__
    for dpi in (96,120,144):
        def init(self,*args,**kw):
            original(self,*args,**kw)
            self.tk.call("tk","scaling",dpi/72)
        with tempfile.TemporaryDirectory() as tmp,patch.object(app.tk.Tk,"__init__",init):
            a=app.DirectorDeskApp(Path(tmp)/"layout.db")
            errors=[]
            a.report_callback_exception=lambda *args:errors.append(args)
            try:
                a.maxsize(4400,3200)
                settle(a)
                populate(a)
                for width,height in [(1040,660),(1366,768),(1920,1080),(2560,1600)]:
                    a.geometry(f"{width}x{height}+0+0")
                    settle(a)
                    a.geometry(f"{width*2-a.winfo_width()}x{height*2-a.winfo_height()}+0+0")
                    settle(a)
                    assert (a.winfo_width(),a.winfo_height())==(width,height)
                    for page in ["today","month","board","memo","preferences","categories","cycles","all","todos","theme"]:
                        a.show_view(page)
                        a.update()
                        d=a.desk
                        assert all(-1<=x<u<=width+1 and -1<=y<v<=height+1 for (x,y,u,v),_,_ in d.regions),(page,width,height)
                        nav=sorted((b[0],b[2],label) for b,_,label in d.nav_regions)
                        assert [label for _,_,label in nav[:6]]==["今日","日历","规划","周期任务","便利贴","全部事项"]
                        assert all(left[1]<=right[0] for left,right in zip(nav,nav[1:])),(width,dpi,nav)
                        if page=="todos":
                            assert a.library.title=="待办事项" and a.library.day==d.home_day
                            assert a.keyword_entry.winfo_ismapped()
                            assert all(b.winfo_ismapped() and b.winfo_width()>=b.winfo_reqwidth() for b in a.library.boxes.values())
                        if page=="theme":
                            assert a.page_title.cget("text")=="主题设置" and d.preview_image.width()>0
                        if page=="month":
                            widths=[u-x for x,y,u,v in d.page.cells.values()]
                            assert max(widths)-min(widths)<1
                            with patch.object(app.design,"motion_allowed",return_value=False):
                                a.open_day(date.today())
                                a.update()
                                for b in (a.drawer.edit,a.drawer.delete,a.drawer.new,a.drawer.toggle,a.drawer.close_button):
                                    assert b.winfo_ismapped() and b.winfo_x()+b.winfo_width()<=b.master.winfo_width()
                                    assert b.winfo_width()>=b.winfo_reqwidth(),(dpi,width,b.cget("text"))
                                a.drawer.hide()
                        if page=="board":
                            assert len(d.page.targets)==4
                        for widget in d.widgets:
                            assert widget.winfo_ismapped()
                    print(dpi,width,height,"10 canvas views OK",flush=True)
                    if width!=1040:continue
                    for make in [lambda:app.TaskDialog(a),lambda:app.TaskDialog(a,core.list_tasks(a.conn)[0]),lambda:app.AlmanacDialog(a,date.today()),d.memo,d.search,d.reminders]:
                        dialog=make()
                        settle(dialog)
                        if isinstance(dialog,app.TaskDialog):
                            assert dialog.create.winfo_ismapped()
                            assert dialog.create.winfo_rooty()+dialog.create.winfo_height()<=dialog.winfo_rooty()+dialog.winfo_height()
                        if "--shots" in sys.argv and dpi==144:shot(dialog,"dpi-"+dialog.title().split(" ")[0])
                        dialog.destroy()
                    print(dpi,"six dialogs OK",flush=True)
                assert not errors,errors
            finally:a._on_close()
if __name__=="__main__":run()
