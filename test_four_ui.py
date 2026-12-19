"""Tk integration using real dialogs. Optional output path for local evidence."""
from test_interactions import *
import sys, actions, records, recurrence as rec, center, notes
from PIL import ImageGrab
from visual_check import populate


def run(out=None):
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as folder:
        a=app.DirectorDeskApp(Path(folder)/"four.db")
        a.maxsize(3300,2200)
        errors=[]
        a.report_callback_exception=lambda *e:errors.append(e)
        c=a.conn
        core.set_setting(c,"alerts","0")
        d=a.desk
        def shot(name,w=a):
            pump(a,300)
            assert not errors,errors
            if out:
                im=ImageGrab.grab(window=ctypes.windll.user32.GetParent(w.winfo_id()))
                im.save(out/(name+".png"))
                print(name,im.size,flush=True)
        def invoke(w,name):
            next(b for b in walk(w) if isinstance(b,(tk.Button,ttk.Button)) and b.cget("text")==name).invoke()
            pump(a,70)
        def click(label):
            box,fn,_=next(x for x in d.regions if x[2]==label)
            fn()
            pump(a,80)
        try:
            pump(a,300)
            a.geometry("1582x990+0+0")
            pump(a,240)
            shot("empty")
            populate(a)
            k=core.create_task(c,dict(title="确认志愿者名单",kind="工作下达",due_at=str(date.today()-timedelta(days=2))+" 18:00",remind_option="不提醒"))
            finished=core.create_task(c,dict(title="归档读书会照片",kind="其他",notes="制作一份活动相册，留给周末读书会。"))
            core.set_status(c,finished,"已完成")
            for title,time in (("校对读书会手册","23:45"),("关闭工作室照明","23:59")):
                core.create_task(c,dict(title=title,due_at=str(date.today())+" "+time,remind_option="不提醒"))
            a.refresh_current()
            shot("today")
            assert k in {t["id"] for t in d.late} and all(t["id"]!=k for rows in d.rows for t in rows)
            click("快速添加")
            e=d.quick_entry
            e.focus_force()
            pump(a)
            e.insert(0,"  明天下午三点去银行  ")
            shot("quick")
            with patch("windows_input.composing",return_value=True):
                e.event_generate("<Return>")
                assert not core.list_tasks(c,keyword="银行")
            e.event_generate("<Return>")
            pump(a)
            e.event_generate("<Return>")
            added=core.list_tasks(c,keyword="银行")
            assert len(added)==1 and added[0]["title"]=="明天下午三点去银行" and not added[0]["due_at"]
            e.insert(0,"整理书架")
            e.event_generate("<Return>")
            assert core.list_tasks(c,keyword="整理书架")
            e.event_generate("<Escape>")
            pump(a)
            w=actions.menu(a,core.get_task(c,k),760,240)
            shot("delay",w)
            next(b for b in walk(w) if isinstance(b,tk.Button) and b.cget("text").startswith("延期至明天")).invoke()
            assert k not in {t["id"] for t in d.late}
            invoke(a.undo_bar,"撤销")
            assert k in {t["id"] for t in d.late}
            click("查看全部逾期")
            shot("overdue",a.records_window)
            a.records_window.destroy()
            click("完成记录")
            w=a.records_window
            shot("done",w)
            w.q.set("归档读书会")
            assert len(w.tree.get_children())==1
            invoke(w,"撤销完成")
            assert core.get_task(c,finished)["status"]=="待办" and not w.tree.get_children()
            w.destroy()
            print("quick, IME guard, overdue, move undo, completion undo passed",flush=True)
            for n,name,title in [("weekly","每周","读书会共读"),("monthly","每月","整理家庭账本"),("yearly","每年","春日纪念日")]:
                dlg=app.TaskDialog(a)
                dlg.title_var.set(title)
                dlg.repeat.set(name)
                dlg.due_date_var.set(str(date.today()))
                dlg.due_time_var.set("19:00")
                dlg.finish_time.set("20:30")
                dlg.remind_var.set("提前15分钟")
                dlg.month_num.set(2)
                dlg.day_num.set(29 if n=="yearly" else 31)
                for i,v in enumerate(dlg.week):v.set(int(i in (0,2,4)))
                dlg.notes_text.insert("1.0","准备好下次活动的相关资料。")
                if name=="每周":
                    dlg.forever.set("指定日期结束")
                    dlg.until.set(str(date.today()+timedelta(days=90)))
                shot(n,dlg)
                assert name in dlg.hint.get()
                dlg._save()
                assert dlg.result
                assert core.list_daily_templates(c)[-1]["repeat_rule"]==n
            a.show_view("cycles")
            if out:pump(a,1630)
            shot("cycles")
            click("每周")
            assert sum(l=="查看规则" for b,f,l in d.regions)==1
            click("全部周期")
            item=core.list_daily_templates(c)[3]
            dlg=app.TaskDialog(a,item)
            dlg.title_var.set("每周共读")
            dlg._save()
            assert core.get_task(c,item["id"])["title"]=="每周共读"
            print("dynamic form, rule edit and cycle filter passed",flush=True)
            with patch.object(actions.messagebox,"askyesno",return_value=True):
                actions.delete(a,core.get_task(c,finished))
                assert not core.get_task(c,finished)
                invoke(a.undo_bar,"撤销")
                assert core.get_task(c,finished)
            token=records.remove(c,finished)
            note=notes.load(c)[0]
            records.remove_memo(c,note["id"])
            a.show_view("preferences")
            click("回收站")
            w=a.records_window
            shot("trash",w)
            w.tree.selection_set(*w.tree.get_children())
            invoke(w,"恢复所选")
            assert core.get_task(c,finished) and notes.load(c)[0]["body"]==note["body"]
            w.destroy()
            a.show_view("today")
            w=d.search()
            w.word.set("归档")
            assert w.results.tag_ranges("match")
            w.state_filter.set("已完成")
            assert "未找到" in w.results.get("1.0","end")
            w.state_filter.set("未完成")
            w.category.set("其他")
            shot("search",w)
            w.destroy()
            a.show_view("memo")
            w=notes.edit(d,note["id"])
            def convert():
                form=a.grab_current()
                assert isinstance(form,app.TaskDialog)
                assert note["body"] in form.notes_text.get("1.0","end")
                form._save()
            a.after(380,convert)
            invoke(w,"转为事项")
            assert core.list_tasks(c,keyword=note["body"]) and notes.load(c)[0]["id"]==note["id"]
            print("trash batch restore, search filters and memo conversion passed",flush=True)
            a.show_view("today")
            a.geometry("1038x660+0+0")
            if out:pump(a,1630)
            shot("small")
            a.open_day(date.today())
            shot("month")
            assert a.drawer.visible
            assert not errors,errors
        finally:
            a._on_close()


if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
