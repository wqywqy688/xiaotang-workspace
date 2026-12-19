"""Fourth round extension. Real Tk widgets and event loop, disposable SQLite files only."""
from test_form_ux import app,core,Path,tempfile,pump,capture,traceback,patch,sys,date,timedelta
import actions,center,sqlite3,notes,tkinter as tk
from time import perf_counter


def run(out=None):
    app.enable_dpi_awareness()
    if out:out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        db=Path(temp)/"sample.db"
        a=app.DirectorDeskApp(db)
        d,c=a.desk,a.conn
        day=date.today()
        tomorrow=day+timedelta(days=1)
        errors=[]
        a.report_callback_exception=lambda *exc:errors.append(traceback.format_exception(*exc))
        def settle(ms=230):
            pump(a,ms)
            assert not errors,errors
        def shot(key,w=None):
            if not out:return
            w=w or a
            w.attributes("-topmost",True)
            w.lift()
            settle(205)
            capture(a,out,errors,key,w)
        def at(x,y):
            for event in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
                d.event_generate(event,x=round(x),y=round(y))
            settle()
        def labels():
            return [t for b,f,t in d.regions]
        def hit(label):
            assert label in labels(),(label,labels()[:26])
            x,y,u,v=next(b for b,f,t in d.regions if t==label)
            at((x+u)/2,(y+v)/2)
        def esc(w):
            w.focus_force()
            settle(25)
            w.event_generate("<Escape>")
            settle()
        def select(day):
            if day not in d.days and day not in d.fillers:
                d.month=day.year,day.month
                d.refresh_home(True)
            x,y,u,v=(d.days|d.fillers)[day]
            at((x+u)/2,(y+v)/2)
            assert d.home_day==day
        def add(title,stamp=None,**kw):
            if stamp:kw.update(span_start=str(stamp),span_end=str(stamp))
            return core.create_task(c,dict(title=title,remind_option="不提醒",**kw))
        def filtered(key,name):
            b=a.library.boxes[key]
            b.set(name)
            assert b.current()>=0
            b.event_generate("<<ComboboxSelected>>")
            settle()
        def check_rows(stamp):
            before={t["id"] for t in d.rows[1]}
            hit("待办事项")
            assert a.current_view=="todos" and a.library.day==stamp and a.library.title=="待办事项"
            assert a.title().startswith("待办事项") and "range" not in a.library.boxes
            assert before==set(a.all_tasks_by_id)
            return before
        try:
            a.geometry("1584x990+26+16")
            if out:a.attributes("-topmost",True)
            core.set_setting(c,"alerts","0")
            core.set_setting(c,"desk.memo","周末去看展")
            undated=add("给家里打电话")
            today_id=add("核对展览借用清单",day,kind="会议")
            span=add("年度资料整理",span_start=str(day),span_end=str(tomorrow))
            timed=add("项目例会",due_at=str(day)+" 23:54")
            deleted=add("取消的报名",day)
            core.delete_task(c,deleted)
            rule=core.create_daily_template(c,dict(title="背单词",repeat_time="08:00"))
            moved=add("归还摄影器材",day)
            core.records.move(c,moved,tomorrow)
            old=day-timedelta(days=4)
            future=day+timedelta(days=47)
            past_id=add("整理旧资料",old)
            future_id=add("确认活动场地",future)
            next_id=add("准备读书会材料",tomorrow)
            more=[add(f"核对第 {n+1} 期展览预算",day,kind="其他") for n in range(36)]
            core.set_status(c,more[-1],"已完成")
            a.refresh_current()
            settle(660)
            assert [t for b,f,t in d.nav_regions][:6]==["今日","日历","规划","周期任务","便利贴","全部事项"]
            assert "小棠菜单" not in labels()
            x,y=round(143*d.g.s),round(55*d.g.s)
            assert d.hit(x,y) is None
            at(x,y)
            d.event_generate("<Button-3>",x=x,y=y)
            settle()
            assert not hasattr(a,"desk_menu") and a.current_view=="today"
            pos=a.winfo_x()
            d.event_generate("<ButtonPress-1>",x=x,y=y)
            d.event_generate("<B1-Motion>",x=x+31,y=y)
            d.event_generate("<ButtonRelease-1>",x=x+31,y=y)
            settle()
            assert a.winfo_x()>pos
            shot("today")
            hit("今日列表")
            assert a.current_view=="list"
            shot("list")
            a.return_button.invoke()
            settle()
            hit("编辑便利贴")
            memo=a.grab_current()
            assert memo and memo.winfo_toplevel()!=a
            esc(memo.winfo_toplevel())
            hit("周期任务")
            assert a.current_view=="cycles" and not any("返回" in v for v in labels())
            shot("cycles")
            hit("周期清单悬窗")
            assert a.sticky_window.winfo_ismapped()
            shot("floating",a.sticky_window)
            a.sticky_window._close()
            hit("今日执行")
            assert a.current_view=="daily"
            shot("executions")
            a.return_button.invoke()
            settle()
            assert a.current_view=="cycles"
            with patch.object(a,"wait_window") as wait:
                hit("查看规则")
                dlg=wait.call_args.args[0]
                assert dlg.title_var.get()=="背单词"
                esc(dlg)
                assert not dlg.winfo_exists() and a.current_view=="cycles"
            assert core.get_task(c,rule)["title"]=="背单词"
            history=actions.browse(a,"执行历史",rule)
            settle()
            shot("history",history)
            esc(history)
            assert a.current_view=="cycles"
            print("brand left/right inert, drag, list and memo, cycles, execution, floating window, rule editor and history OK")
            hit("设置")
            assert a.current_view=="preferences"
            shot("preferences")
            startup=d.widgets[0]
            startup.set("今日")
            startup.event_generate("<<ComboboxSelected>>")
            assert core.get_setting(c,"start.view")=="today"
            hit("显示便利贴")
            assert core.get_setting(c,"show.memo")=="0"
            hit("便利贴")
            assert "首页便利贴" in labels()
            hit("首页便利贴")
            esc(a.grab_current().winfo_toplevel())
            hit("设置")
            hit("显示便利贴")
            hit("主题设置")
            assert a.current_view=="theme" and a.page_title["text"]=="主题设置" and a.title().startswith("主题设置")
            assert not a.sticky_button.winfo_ismapped() and a.theme_name=="原木书桌" and "周期任务管理" not in labels()
            shot("theme")
            esc(d)
            assert a.current_view=="preferences" and a.page_title["text"]=="通用设置"
            hit("主题设置")
            hit("设置")
            hit("‹ 返回")
            assert a.current_view=="memo",a.trail
            hit("设置")
            for section,title in zip(center.SECTIONS,["general","time","categories","alerts","backup","about"]):
                hit(section)
                assert a.page_title["text"]==section and a.title().startswith(section)
                assert not a.sticky_button.winfo_ismapped()
                shot(title)
                if title=="categories":
                    hit("‹ 返回")
                    assert a.page_title["text"]=="日历与时间"
                if title=="alerts":
                    hit("到时弹窗")
                    assert core.get_setting(c,"alerts")=="1"
                    hit("到时弹窗")
                if title=="backup":
                    with patch.object(a,"_export_path",return_value=str(Path(temp)/"copy.db")),patch.object(app.messagebox,"showinfo"):
                        hit("备份")
                    with sqlite3.connect(Path(temp)/"copy.db") as backup:
                        assert backup.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
                        assert backup.execute("SELECT * FROM tasks ORDER BY id").fetchall()==list(map(tuple,c.execute("SELECT * FROM tasks ORDER BY id")))
                        assert backup.execute("SELECT * FROM settings ORDER BY key").fetchall()==list(map(tuple,c.execute("SELECT * FROM settings ORDER BY key")))
                    backup.close()
            hit("回收站")
            trash=a.grab_current().winfo_toplevel()
            shot("trash",trash)
            esc(trash)
            assert a.page_title["text"]=="关于小棠"
            hit("通用设置")
            print("settings 6 sections, theme and Esc, toggles, trash, backup and reopen compare tasks and settings OK")

            hit("今日")
            d.page_rows(1,1)
            hit("下月")
            offset=d.offset[:]
            month=d.month
            ids=check_rows(day)
            assert ids==set([today_id,undated,*more])
            assert not {span,timed,rule,moved,deleted}.intersection(ids)
            assert len(ids)>d.capacities[1]
            shot("todos")
            a.library.word.set("核对")
            settle()
            filtered("kind","会议")
            assert set(a.all_tasks_by_id)=={today_id}
            shot("filtered")
            a._reset_filters()
            settle()
            assert set(a.all_tasks_by_id)==ids
            a._all_select_single(today_id)
            a._all_toggle_one()
            settle()
            assert a.all_tasks_by_id[today_id]["status"]=="已完成"
            a._all_select_single(today_id)
            a._all_toggle_one()
            settle()
            assert a.all_tasks_by_id[today_id]["status"]=="待办"
            with patch.object(a,"wait_window") as wait:
                a._all_select_single(today_id)
                a._all_edit_one()
                w=wait.call_args.args[0]
                w.title_var.set("核对展览借用清单 · 定稿")
                w._save()
            a.refresh_current()
            settle()
            assert a.all_tasks_by_id[today_id]["title"].endswith("定稿")
            a.all_canvas.yview_moveto(.39)
            settle()
            pos=a.all_canvas.yview()[0]
            assert pos>.3
            back=next(b for b in a.library.winfo_children()[0].winfo_children() if b.cget("text")=="‹ 返回")
            back.invoke()
            settle()
            assert a.current_view=="today" and d.offset==offset and d.month==month and d.home_day==day
            assert any(t["title"].endswith("定稿") for t in d.rows[1])
            print("T01 T05 T06 T07 T08 T09 today, all pages, no-date, deletion, span, schedule, rule, search/clear, toggle, undo, edit and desk offset OK")
            check_rows(day)
            assert abs(a.all_canvas.yview()[0]-pos)<.01
            hit("全部事项")
            assert a.library.title=="全部事项" and {timed,moved,future_id,span}.issubset(a.all_tasks_by_id)
            assert not a.library.filters and a.all_canvas.yview()[0]==0 and not a.all_selected_ids
            filtered("order","最新创建")
            a.all_canvas.yview_moveto(.58)
            settle()
            pos2=a.all_canvas.yview()[0]
            shot("all")
            hit("今日")
            assert d.month==(day.year,day.month)
            check_rows(day)
            assert abs(a.all_canvas.yview()[0]-pos)<.01 and not a.library.filters
            a.library.word.set("读书会")
            settle()
            assert not a.all_tasks
            shot("empty-filter")
            hit("全部事项")
            assert abs(a.all_canvas.yview()[0]-pos2)<.01 and a.library.boxes["order"].get()=="最新创建"
            assert a.library.word.get()=="" and next_id in a.all_tasks_by_id
            hit("今日")
            for stamp,key,case in [(tomorrow,next_id,"T02"),(old,past_id,"T03"),(future,future_id,"T04")]:
                select(stamp)
                current=check_rows(stamp)
                assert key in current and undated not in current and today_id not in current
                if stamp==tomorrow:
                    assert moved in current and span not in current
                    shot("tomorrow")
                    with patch.object(a,"wait_window") as wait:
                        a.new_task()
                        w=wait.call_args.args[0]
                        assert w.span_start_var.get()==str(tomorrow) and not w.due_date_var.get()
                        w.destroy()
                esc(a.all_canvas)
                assert a.current_view=="today" and d.home_day==stamp
                print(case,stamp,len(current),"matched desk, no undated, return OK")
            hit("待办事项")
            hit("今日")
            assert d.home_day==day
            a.geometry("1040x660+15+10")
            settle(650)
            for route in ("today","todos","all","cycles","preferences","theme"):
                a.show_view(route)
                settle()
                if route=="todos":
                    assert all(b.winfo_ismapped() for b in a.library.boxes.values())
                shot("small-"+route)
            print("T10 T11 T12 independent word, order, scroll and selection, full all route, return today OK")
            assert not errors,errors
        finally:a._on_close()
        a=app.DirectorDeskApp(db)
        try:
            pump(a,430)
            assert a.current_view=="today" and a.theme_name=="原木书桌"
            assert core.get_task(a.conn,today_id)["title"].endswith("定稿")
            assert core.get_setting(a.conn,"show.memo")=="1"
            assert core.get_setting(a.conn,"alerts")=="0"
            assert core.get_task(a.conn,rule)["title"]=="背单词"
            print("T13 restart on actual today, task changes, rule and preferences retained OK")
        finally:a._on_close()


if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
