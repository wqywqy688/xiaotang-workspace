from test_calendar import *
from test_today import walk
from unittest.mock import patch

def test():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"demo.db"
        a=app.DirectorDeskApp(db)
        errors=[]
        a.report_callback_exception=lambda *e:errors.append(e)
        try:
            a.geometry("1040x660+0+0")
            a.show_view("daily")
            a.update()
            assert a.daily_counts==(0,0)
            def save_dialog():
                d=next(w for w in a.winfo_children() if isinstance(w,app.TaskDialog))
                d.title_var.set("核对今日公文")
                d.due_time_var.set("09:30")
                d._save()
            a.after(350,save_dialog)
            a.new_task_button.invoke()
            a.update()
            assert a.daily_counts==(0,1)
            for title,deadline in [("整理会议纪要","11:30"),("更新活动日程","14:00"),("汇总部门工作进度","17:00"),("完成每日复盘","18:30")]:
                core.create_daily_template(a.conn,dict(title=title,repeat_time=deadline))
            a.refresh_current()
            a.open_sticky_window()
            w=a.sticky_window
            a.update()
            def checks():
                return [b for b in walk(w.inner) if isinstance(b,app.tk.Checkbutton)]
            assert len(checks())==5
            checks()[0].invoke()
            a.update()
            assert a.daily_counts==(1,4)
            tree=a.daily_tree
            x,y,width,height=tree.bbox(tree.get_children()[1],"#0")
            tree.event_generate("<Button-1>",x=x+5,y=y+5)
            a.update()
            assert a.daily_counts==(2,3) and "剩余 3" in w.remaining.cget("text")
            checks()[1].invoke()
            a.update()
            assert a.daily_counts==(1,4)
            checks()[1].invoke()
            a.update()
            if "--shots" in sys.argv:
                a.after(1800,a.quit)
                a.mainloop()
                shot(a,"daily")
                shot(w,"sticky")
            w._manage_templates()
            a.update()
            assert a.current_view=="cycles" and a.template_manager_window is None
            labels=[label for _,_,label in a.desk.regions]
            assert all(labels.count(k)==5 for k in ("查看规则","更多","编辑"))
            assert all(k in labels for k in ("今日执行","完成记录","周期清单悬窗"))
            if "--shots" in sys.argv:shot(a,"rules")
            import actions
            first=core.list_daily_templates(a.conn)[0]
            with patch.object(app.messagebox,"askyesno",return_value=True):assert actions.delete(a,first)
            a.update()
            a.show_daily("完成记录")
            a.update()
            assert len(a.daily_tree.get_children())==2
            if "--shots" in sys.argv:shot(a,"log")
            a.show_view("theme")
            a.back()
            a.update()
            assert len(a.daily_tree.get_children())==2 and a.theme_name=="原木书桌"
            assert not errors,errors
        finally:a.conn.close();a.destroy()
        c=core.connect(db)
        assert len(core.daily_completions(c))==2
        assert len(core.list_daily_templates(c))==4
        c.close()
        print("daily create, two-way completion, restore, rule deletion, appearance return, restart OK")
if __name__=="__main__":test()
