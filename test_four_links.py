"""Exercise the menu, series exceptions, date rollover and local data links."""
from test_interactions import *
from datetime import datetime
import actions,records,center,worktop,month_view,recurrence as rec


def run():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        a=app.DirectorDeskApp(Path(tmp)/"sync.db")
        c=a.conn
        errors=[]
        a.report_callback_exception=lambda *e:errors.append(e)
        core.set_setting(c,"alerts","0")
        d=a.desk
        today=date.today()
        def invoke(w,text):
            next(b for b in walk(w) if isinstance(b,(tk.Button,ttk.Button)) and b.cget("text")==text).invoke()
        def click(text):
            next(fn for _,fn,l in d.regions if l==text)()
            pump(a,50)
        def later(callback):
            def go():
                try:callback(a.grab_current())
                except Exception as ex:
                    errors.append(ex)
                    if a.grab_current():a.grab_current().destroy()
            a.after(330,go)
        try:
            pump(a,350)
            a.geometry("1440x880+0+0")
            center.change(c,"","读书","♡","#668844")
            k=core.create_task(c,dict(title="春季选书",kind="读书",importance=71,urgency=16,
                                     due_at=str(today)+" 20:15",remind_option="准时",notes="周末选书会"))
            center.change(c,"读书","读书","♡","#885599")
            a.refresh_current()
            pump(a,220)
            assert worktop.kind_color(c,"读书")=="#885599"
            assert month_view.month_data(c,today.year,today.month)[-1]["读书"]["color"]=="#885599"
            a.show_view("categories")
            click("读书")
            click("上移")
            assert core.KINDS[-2]=="读书"
            click("删除分类")
            invoke(a.grab_current(),"确认删除")
            assert core.get_task(c,k)["kind"]=="未分类"
            a.show_view("today")
            pump(a,150)
            box,t=next(pair for pair in d.task_regions if pair[1]["id"]==k)
            d.event_generate("<Button-3>",x=round(box[0]+60),y=round(box[1]+8))
            pump(a,100)
            assert a.task_menu.winfo_ismapped()
            def duplicate(dlg):
                assert not dlg.task and dlg.title_var.get()==t["title"]
                assert dlg.urgency_control.get()==16 and dlg.mode.get()=="manual"
                dlg.title_var.set("复制的春季选书")
                dlg._save()
            later(duplicate)
            invoke(a.task_menu,"复制事项")
            assert core.list_tasks(c,keyword="复制的春季选书"),errors
            w=actions.menu(a,core.get_task(c,k),310,190)
            later(lambda popup:invoke(popup,"12"))
            invoke(w,"自定义日期…")
            assert core.get_task(c,k)["due_at"]==str(today.replace(day=12))+" 20:15",errors
            assert core.get_task(c,k)["remind_at"]==core.get_task(c,k)["due_at"]
            invoke(a.undo_bar,"撤销")
            assert core.get_task(c,k)["due_at"]==str(today)+" 20:15"
            print("category color, order, delete/transfer, right click, prefilled single copy, custom date and undo OK")
            template=rec.create(c,dict(title="晚间阅读",repeat_time="23:30",end_time="01:00"))
            after=today+timedelta(days=1)
            class Tomorrow(datetime):
                @classmethod
                def now(cls):
                    return cls.combine(after,datetime.min.time())
            a._last_date=a.cal_selected=today
            with patch.object(app,"datetime",Tomorrow):
                a._update_clock()
            days=core.list_daily_instances(c,after)
            assert len(days)==1 and days[0]["repeat_template_id"]==template
            assert days[0]["id"]!=core.list_daily_instances(c,today)[0]["id"]
            assert len(core.day_sections(c,after)[3])==2
            rec.edit(c,template,dict(repeat_rule="weekly",weekdays=str(today.isoweekday())))
            assert not core.list_daily_instances(c,after)
            for i in range(65):
                core.create_task(c,dict(title="历史"+str(i),status="已完成"))
            w=actions.browse(a)
            assert len(w.tree.get_children())==50
            invoke(w,"下一页")
            assert len(w.tree.get_children())==15
            w.destroy()
            records.remove(c,k)
            w=actions.browse(a,"回收站")
            with patch.object(actions.messagebox,"askyesno",return_value=False):
                invoke(w,"永久删除")
                assert records.trash(c)
            with patch.object(actions.messagebox,"askyesno",return_value=True):
                invoke(w,"清空回收站")
                assert not records.trash(c)
            w.destroy()
            assert not errors,errors
            print("simulated midnight, overnight repeat, series reschedule, completion paging, purge confirmation OK")
        finally:a._on_close()


if __name__=="__main__":run()
