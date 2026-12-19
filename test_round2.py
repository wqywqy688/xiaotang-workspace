"""End-to-end regression with no external database."""
import tempfile
from pathlib import Path
from datetime import date,timedelta
from unittest.mock import patch
import app,core,center,overlays,notes,worktop
from visual_check import settle
from test_today import walk

def exercise():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"demo.db"
        a=app.DirectorDeskApp(path)
        d,c=a.desk,a.conn
        errors=[]
        a.report_callback_exception=lambda *args:errors.append(args)
        def click(label):
            next(f for box,f,l in d.regions if l==label)()
            a.update()
        def submit(w,title):
            next(item for item in walk(w) if isinstance(item,app.ttk.Button) and item.cget("text")==title).invoke()
            a.update()
        try:
            settle(a)
            core.set_setting(c,"alerts","0")
            today=date.today()
            f=app.TaskDialog(a)
            f.title_var.set("小组例会")
            f.start_time.set("08:20")
            f.span_start_var.set(str(today))
            f.due_date_var.set(str(today))
            f.due_time_var.set("10:00")
            f.remind_var.set("准时")
            f.mode.set("manual")
            f.urgency_control.set_value(37)
            f._save()
            assert f.result
            t=core.list_tasks(c)[0]
            key=t["id"]
            assert t["span_end"]==str(today) and t["urgency"]==37
            when=overlays.snooze(c,key)
            f=app.TaskDialog(a,t:=core.get_task(c,key))
            assert f.start_time.get()=="08:20"
            f.notes_text.insert("1.0","准备测试")
            f._save()
            assert core.get_task(c,key)["remind_at"]==when
            a.show_view("month")
            settle(a)
            cells=d.page.cells.copy()
            for i in range(24):
                core.create_task(c,dict(title="跨周核对"*18+str(i),span_start=str(today-timedelta(days=6)),span_end=str(today+timedelta(days=4)),due_at=str(today)+" 19:30",importance=75,urgency=65,urgency_mode="manual",remind_option="不提醒"))
            a.refresh_current()
            assert d.page.cells==cells
            a._shift_month(1)
            assert today not in d.page.cells or a.cal_month!=today.month
            a._go_today()
            a.show_view("board")
            settle(a)
            def drag(cancel=False):
                pg=d.page
                i=next(i for i,(_,t) in pg.handles.items() if worktop.quadrant(t)==0)
                k=pg.handles[i][1]["id"]
                x,y,u,v=d.regions[i][0]
                b,q=pg.targets[3]
                d.event_generate("<ButtonPress-1>",x=x+20,y=(y+v)//2)
                d.event_generate("<B1-Motion>",x=b[0]+50,y=b[1]+50)
                if cancel:d.cancel_move()
                d.event_generate("<ButtonRelease-1>",x=b[0]+50,y=b[1]+50)
                a.update()
                assert worktop.quadrant(core.get_task(c,k))==(0 if cancel else 3)
            drag(True)
            drag()
            x,y,u,v=d.page.targets[0][0]
            d.event_generate("<MouseWheel>",x=x+70,y=y+100,delta=-120)
            a.update()
            assert d.scrolls["board",0]==1
            print("form, snooze, 24 spans, stable month, drag/cancel, scroll OK")
            core.set_setting(c,"desk.memo","旧便签")
            w=d.memo()
            assert w.body.get("1.0","end-1c")=="旧便签"
            w.destroy()
            a.show_view("memo")
            d.widgets[0].set("淡黄色")
            d.widgets[0].event_generate("<<ComboboxSelected>>")
            a.update()
            assert d.scrolls["board",0]==1
            a.show_view("board")
            assert d.scrolls["board",0]==1
            a.show_view("memo")
            assert d.widgets[0].get()=="淡黄色"
            print("memo filter and board scroll independent OK")
            value="一行\n\n二行\n"+"https://example.org/"+"b"*600+"\n"
            w=notes.edit(d,None)
            w.title_var.set("行程清单")
            w.body.insert("1.0",value)
            submit(w,"保存便签")
            rows=notes.load(c)
            assert len(rows)==2 and rows[1]["body"]==value and core.get_setting(c,"desk.memo")=="旧便签"
            notes.reorder(c,rows[1]["id"],rows[0]["id"])
            w=notes.edit(d,rows[1]["id"])
            w.body.insert("end","尾行")
            submit(w,"保存便签")
            assert notes.load(c)[0]["body"]==value+"尾行"
            w=d.search()
            w.word.set("行程清单")
            a.update()
            assert "行程清单" in w.results.get("1.0","end") and w.results.tag_ranges("match")
            w.word.set("没有的标题")
            assert "未找到" in w.results.get("1.0","end")
            w.destroy()
            a.show_view("categories")
            click("＋ 新建分类")
            field=d.widgets[-1]
            field.insert(0,"学习")
            click("保存修改")
            assert "学习" in core.KINDS
            core.update_task(c,key,dict(kind="学习"))
            center.change(c,"学习","读书","♡","#884433")
            assert core.get_task(c,key)["kind"]=="读书"
            center.change(c,"读书","","♡","#884433")
            assert core.get_task(c,key)["kind"]=="其他"
            rid=core.create_daily_template(c,dict(title="背单词",repeat_time="08:00"))
            a.show_view("cycles")
            click("● 启用")
            core.ensure_daily_instances(c,today+timedelta(days=2))
            assert not core.list_daily_instances(c,today+timedelta(days=1))
            click("○ 暂停")
            assert core.get_task(c,rid)["status"]=="待办"
            a.show_view("preferences")
            click("显示便利贴")
            assert core.get_setting(c,"show.memo")=="0"
            a.show_view("today")
            assert not any(l=="编辑便利贴" for b,f,l in d.regions)
            print("memo migration, save, order, search, categories, pause and settings OK")
            c.execute("UPDATE tasks SET remind_at='2023-02-02 10:00',notified=1 WHERE id=?",(key,))
            c.commit()
            w=d.reminders()
            submit(w,"全部标为已读")
            assert core.get_setting(c,"read."+str(key))=="2023-02-02 10:00"
            submit(w,"10 分钟后提醒")
            assert core.get_task(c,key)["notified"]==0
            w.destroy()
            w=app.AlmanacDialog(a,date(2024,2,28))
            w._shift(1)
            assert w.date_var.get()=="2024-02-29"
            w.destroy()
            w=app.TaskDialog(a,core.get_task(c,key))
            with patch.object(app.messagebox,"askyesno",return_value=False):submit(w,"删除")
            assert core.get_task(c,key)
            with patch.object(app.messagebox,"askyesno",return_value=True):submit(w,"删除")
            assert not core.get_task(c,key)
            assert not errors,errors
            core.backup_db(c,Path(tmp)/"backup.db")
        finally:a._on_close()
        for db in [path,Path(tmp)/"backup.db"]:
            c=core.connect(db)
            assert core.get_setting(c,"show.memo")=="0" and notes.load(c)[0]["body"]==value+"尾行"
            assert c.execute("pragma integrity_check").fetchone()[0]=="ok"
            c.close()
        print("read, delay, leap day, delete/cancel, reopen, backup OK")

if __name__=="__main__":exercise()
