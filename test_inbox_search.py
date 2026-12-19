from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch
from tempfile import TemporaryDirectory
import app,core,overlays
from visual_check import settle
from test_today import walk


def run(db):
    a=app.DirectorDeskApp(db)
    c=a.conn
    core.set_setting(c,"alerts","0")
    errors=[]
    a.report_callback_exception=lambda *e:errors.append(e)
    def dot():
        return a.desk.itemcget("unread_dot","state")=="normal"
    def click(w,name):
        next(b for b in walk(w) if isinstance(b,app.ttk.Button) and b.cget("text")==name).invoke()
    try:
        settle(a)
        titles=["完成80%","完成800","演练_手册","演练A手册","路径\\资料","棠'花",'书"名',"中，英Ab"]
        for title in titles:core.create_task(c,dict(title=title))
        other=core.create_task(c,dict(title="明日80%",span_start=str(date.today()+timedelta(days=1)),span_end=str(date.today()+timedelta(days=1))))
        for page in ("all","todos"):
            a.show_view(page)
            settle(a)
            for term in ("80%","_","%","演练_手册","\\","'",'"',"，英a","%_","' OR 1=1"):
                a.library.word.set(term)
                a.library.run_search()
                expected={t for t in titles+(["明日80%"] if page=="all" else []) if term.lower() in t.lower()}
                assert {t["title"] for t in a.all_tasks}==expected,(page,term)
            a.library.word.set("")
            a.library.run_search()
            assert (other in a.all_tasks_by_id)==(page=="all")
        w=overlays.search(a)
        for term,yes,no in [("80%","完成80%","完成800"),("演练_手册","演练_手册","演练A手册")]:
            w.word.set(term)
            rendered=w.results.get("1.0","end")
            assert yes in rendered and no not in rendered
        w.destroy()
        a.show_view("today")
        settle(a)
        assert not dot()
        def add(title):
            return core.create_task(c,dict(title=title,due_at="2023-01-31 17:45",remind_option="准时"))
        k=add("第一条消息")
        a._do_reminder_check()
        assert dot() and core.unread_messages(c)==1
        core.mark_notified(c,[k])
        assert not core.due_reminders(c) and core.unread_messages(c)==1
        panel=a.desk.reminders()
        with patch.object(a,"edit_task") as edit:
            click(panel,"查看事项")
            assert edit.called and not dot() and not core.unread_messages(c)
        panel.destroy()
        b=add("第二条消息")
        a._do_reminder_check()
        assert dot() and len(core.due_reminders(c))==1
        panel=a.desk.reminders()
        click(panel,"全部标为已读")
        assert not dot() and len(core.due_reminders(c))==1
        panel.destroy()
        core.mark_notified(c,[b])
        core.create_task(c,dict(title="重启未读",due_at="2024-05-12 12:00",remind_option="准时"))
        assert not errors,errors
    finally:a._on_close()
    a=app.DirectorDeskApp(db)
    try:
        settle(a)
        assert dot() and core.unread_messages(a.conn)==1
        panel=a.desk.reminders()
        click(panel,"10 分钟后提醒")
        assert not dot() and not core.unread_messages(a.conn)
        panel.destroy()
    finally:a._on_close()
    print("literal all/todos/global, individual and all-read, delivery independent, restart, snooze OK")


if __name__=="__main__":
    with TemporaryDirectory() as tmp:run(Path(tmp)/"demo.db")
