"""Measure real Tk widgets against constrained work areas. No OS setting changes."""
from test_form_ux import app, pump, tempfile, Path, capture, sys, traceback, core


def run(out=None):
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as base:
        a=app.DirectorDeskApp(Path(base)/"sizes.db")
        errors=[]
        a.report_callback_exception=lambda *args:errors.append(traceback.format_exception(*args))
        try:
            a.geometry("1040x660+65+32")
            pump(a,320)
            print("native",a.winfo_screenwidth(),a.winfo_screenheight(),round(a.winfo_fpixels("1i"),1))
            for dpi in (96,120,144):
                a.tk.call("tk","scaling",dpi/72)
                for w,h in [(2560,1600),(1920,1080),(1366,768)]:
                    a.test_area=(0,0,w,h-round(40*dpi/96))
                    d=app.TaskDialog(a)
                    d.title_var.set("整理本月的报销单据")
                    pump(a,240)
                    x,y=d.winfo_rootx(),d.winfo_rooty()
                    cw,ch=d.winfo_width(),d.winfo_height()
                    print(w,h,dpi,"form",cw,ch,"content",d.form.winfo_reqheight(),"view",d.canvas.winfo_height(),
                          "left/right",d.left.winfo_width(),d.right.winfo_width(),"scroll",bool(d.scroll.winfo_ismapped()))
                    assert x>=0 and y>=0 and x+cw<=w and y+ch<=a.test_area[3]
                    assert .46<d.left.winfo_width()/(d.left.winfo_width()+d.right.winfo_width())<.5
                    for item in [d.status,d.title_entry,d.create,d.cancel,d.summary_label,d.duration,d.kind_combo,
                                 d.fields[str(d.due_date_var)],d.fields[str(d.due_time_var)]]:
                        assert item.winfo_ismapped() and item.winfo_rootx()>=x and item.winfo_rootx()+item.winfo_width()<=x+cw
                    assert d.create.winfo_rooty()+d.create.winfo_height()<=y+ch
                    assert not d.scroll.winfo_ismapped() or d.form.winfo_reqheight()>d.canvas.winfo_height()
                    assert not d.scroll.winfo_ismapped()
                    if w==1366 and dpi==144:
                        d.due_date_var.set("2028-03-26")
                        capture(a,out,errors,"small",d)
                        d.geometry("950x490+87+100")
                        d.repeat.set("每周")
                        d.week[1].set(1)
                        pump(a,270)
                        assert d.scroll.winfo_ismapped()
                        d.duration.focus_force()
                        pump(a,100)
                        assert d.canvas.yview()[0]>0
                        assert d.duration.winfo_rooty()+d.duration.winfo_height()<=d.footer.winfo_rooty()
                        capture(a,out,errors,"scroll",d)
                    d.destroy()
                    pump(a,55)
            assert not errors,errors
        finally:a._on_close()


if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
