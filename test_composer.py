from test_calendar import *
import composer
from test_today import walk
def test():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        a=app.DirectorDeskApp(Path(tmp)/"form.db")
        errors=[]
        a.report_callback_exception=lambda *e:errors.append(e)
        try:
            a.geometry("1100x740+0+0")
            a.update()
            d=app.TaskDialog(a)
            a.update()
            assert d.create.instate(["disabled"]) and d.notes_text.winfo_ismapped()
            assert not d.importance_control.entry.winfo_ismapped()
            assert d.mode.get()=="auto"
            if "--shots" in sys.argv:
                a.after(150,a.quit)
                a.mainloop()
                shot(d,"create-after")
            d.title_var.set("整理青禾读书会纪要")
            for w in walk(d):
                if isinstance(w,app.ttk.Radiobutton) and w.winfo_ismapped() and w.cget("text")=="重要":w.invoke()
                if isinstance(w,app.ttk.Combobox) and "60" in w["values"]:w.set("60")
            assert d.importance_control.get()==75 and d.minutes.get()=="60"
            popup=composer.choose_date(d,app)
            next(w for w in walk(popup) if isinstance(w,app.ttk.Button) and str(w.cget("text"))=="12").invoke()
            assert d.due_date_var.get().endswith("-12")
            for w in walk(d):
                if isinstance(w,app.ttk.Radiobutton) and w.winfo_ismapped() and w.cget("text")=="紧急":
                    w.invoke()
            assert d.mode.get()=="manual" and d.urgency_control.get()==65
            d._clear_date()
            assert d.urgency_control.get()==65
            d.mode.set("auto")
            assert not hasattr(d,"expand")
            a.update()
            assert d.notes_text.winfo_ismapped()
            d.notes_text.insert("1.0","虚构会议记录")
            d.title_entry.focus_force()
            a.update()
            d.title_entry.event_generate("<Control-Return>")
            a.update()
            t=core.list_tasks(a.conn)[0]
            assert t["minutes"]==60 and not t["due_at"] and t["urgency"]==12 and t["importance"]==75
            for size in ("390x844","768x1024","1040x660","1366x768","1440x880"):
                a.geometry(size)
                for view in ("today","calendar","quadrant","all","settings"):
                    a.show_view(view)
                    a.update()
                    assert a.workspace.winfo_width()>=1040 and a.workspace.winfo_height()>=660
                print(size,"five views OK")
            assert not errors,errors
            print("composer passed")
        finally:a.conn.close();a.destroy()
if __name__=="__main__":test()
