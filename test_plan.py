"""Live Windows/Tk regression. Optional argument is the screenshot directory."""
from test_form_ux import (app, core, tk, date, datetime, timedelta, Path, patch, sys,
                           tempfile, pump, perf_counter, capture, traceback)
import actions, records, recurrence as rec, home_days, json, statistics, notes
from test_wood import front

TABS=["今日","日历","规划","周期任务","便利贴","全部事项"]
ROUTES=["today","month","board","cycles","memo","all"]


def run(out=None):
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"plan.db"
        today=date.today()
        tomorrow=today+rec.DAY
        yesterday=today-rec.DAY
        a=app.DirectorDeskApp(path)
        d,c=a.desk,a.conn
        errors=[]
        a.report_callback_exception=lambda *exc:errors.append(traceback.format_exception(*exc))
        def settle(ms=120):
            pump(a,ms)
            assert not errors,errors
        def photo(name,w=None):
            if not out:return
            w=w or a
            settle(205)
            if w!=a:
                w.attributes("-topmost",True)
                w.lift()
            settle(90)
            assert front(w),name
            capture(a,out,errors,name,w)
        def point(b):
            x,y,u,v=b
            return dict(x=round((x+u)/2),y=round((y+v)/2))
        def click(b):
            for event in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
                d.event_generate(event,**point(b))
        def hit(label):
            click(next(b for b,_,t in d.regions if t==label))
            settle(210)
        def choose(day):
            if day not in d.days and day not in d.fillers:
                d.month=day.year,day.month
                d.refresh_home(True)
            click((d.days|d.fillers)[day])
            assert d.home_day==day and a.current_view=="today" and not a.drawer.visible
        def add(title,day=None,**data):
            if day:data.update(span_start=str(day),span_end=str(day))
            return core.create_task(c,dict(title=title,remind_option="不提醒",**data))
        def ids():
            return [t["id"] for row in d.rows for t in row]
        def quick(name):
            d.quick_show()
            d.quick_value.set(name)
            d.quick_save()
            settle()
            return core.list_tasks(c,keyword=name)[0]
        def select(k,v):
            b=a.library.boxes[k]
            b.set(v)
            b.event_generate("<<ComboboxSelected>>")
            settle()
        def navigate_test():
            nav=d.nav_regions
            assert [t for b,f,t in nav[:6]]==TABS
            assert all(left[0][2]<=right[0][0] for left,right in zip(sorted(nav),sorted(nav)[1:]))
            assert [t for b,f,t in nav[6:9]]==["搜索","提醒","设置"]
            assert [t for b,f,t in nav[-3:]]==["最小化","最大化","关闭"] or not d.custom
            for name,key in zip(TABS,ROUTES):
                hit(name)
                assert a.current_view==key and d.nav_key[4]==key
            hit("今日")
        try:
            core.set_setting(c,"alerts","0")
            core.set_setting(c,"board.axes","0")
            if out:
                out.mkdir(exist_ok=True)
                a.attributes("-topmost",True)
            a.geometry("1584x990+24+20")
            settle(560)
            assert d.home_day==today
            hit("全部事项")
            assert not a.all_tasks
            photo("empty")
            one=add("核对预算清单",today)
            a.refresh_current()
            settle()
            assert [t["id"] for t in a.all_tasks]==[one]
            hit("今日")
            tomorrow_id=add("确认明日讲座嘉宾",tomorrow,importance=76,urgency=61)
            yesterday_id=add("归还展览物料",yesterday)
            undated=add("给家里打电话")
            past=add("寄回借用的摄影器材",due_at=str(yesterday)+" 17:00")
            span=add("年度资料整理",span_start=str(yesterday),span_end=str(tomorrow))
            future=add("提交清单",due_at=str(today+7*rec.DAY)+" 18:00")
            add("整理报销单据",kind="工作下达",due_at=str(today)+" 13:30")
            add("项目例会",kind="会议",due_at=str(today)+" 14:00")
            add("散步",due_at=str(today)+" 19:30")
            core.set_setting(c,"desk.memo","周末去看展")
            a.refresh_current()
            settle(240)
            assert undated in ids() and past in {t["id"] for t in d.late}
            mark_day=today.replace(day=14 if today.day!=14 else 12)
            move_day=mark_day.replace(day=16 if abs(today.day-16)>1 else 8)
            marker=add("仅用来核对日期圆点",mark_day)
            a.refresh_current()
            assert mark_day in d.marked
            records.move(c,marker,move_day)
            a.refresh_current()
            assert mark_day not in d.marked and move_day in d.marked
            core.delete_task(c,marker)
            a.refresh_current()
            assert move_day not in d.marked
            print("T16 date dots updated after insert, move and delete")
            rule=rec.create(c,dict(title="背单词",repeat_time="07:00"))
            rec.create(c,dict(title="复习初级会计"))
            rec.create(c,dict(title="睡前阅读",repeat_time="22:00"))
            current=next(t for t in core.list_daily_instances(c) if t["repeat_template_id"]==rule)
            core.set_status(c,current["id"],"已完成")
            a.refresh_current()
            settle(240)
            photo("home")
            memo=d.find_withtag("memo_static")
            wall=d.photo
            bar=d.find_withtag("bar")
            select_before=c.total_changes
            choose(yesterday)
            assert yesterday_id in ids() and tomorrow_id not in ids() and not d.late
            assert undated not in ids() and ids().count(span)==1
            choose(tomorrow)
            assert tomorrow_id in ids() and yesterday_id not in ids() and ids().count(span)==1 and undated not in ids()
            assert d.find_withtag("memo_static")==memo and memo and d.photo is wall and d.find_withtag("bar")==bar
            assert len(d.rows[2])==3 and all(t.get("preview") for t in d.rows[2])
            assert c.total_changes==select_before
            photo("other")
            left=d.rows
            hit("下月")
            assert d.rows is left and d.home_day==tomorrow
            chosen=date(*d.month,14)
            choose(chosen)
            assert d.home_day==chosen and d.rows is not left
            hit("回到今天")
            assert d.home_day==today and d.month==(today.year,today.month)
            choose(tomorrow)
            hit("今日")
            assert d.home_day==today
            hit("下月")
            hit("回到今天")
            assert d.month==(today.year,today.month)
            print("T01–06 T09–11 yesterday, tomorrow, month only, adjacent dates, two returns, one span, undated and memo OK")
            choose(tomorrow)
            with patch.object(a,"wait_window") as wait:
                a.new_task()
                form=wait.call_args.args[0]
                assert form.span_start_var.get()==str(tomorrow) and not form.due_date_var.get()
                assert not form.start_time.get() and not form.due_time_var.get()
                photo("create",form)
                form.clear_date(form.span_start_var)
                assert not form.span_start_var.get() and not form.due_date_var.get()
                form.span_start_var.set(str(tomorrow))
                form.title_var.set("提交场地申请")
                form._save()
                created=core.list_tasks(c,keyword="提交场地申请")[0]
                assert created["span_start"]==str(tomorrow) and not created["due_at"]
                a.edit_task(undated)
                form=wait.call_args.args[0]
                assert not form.span_start_var.get() and not form.due_date_var.get()
                form.destroy()
            t=quick("取展览宣传册")
            assert t["span_start"]==str(tomorrow) and not t["due_at"]
            hit("今日")
            t=quick("查询开放时间")
            assert not t["due_at"] and not t["span_start"]
            with patch.object(a,"wait_window") as wait:
                a.new_task()
                form=wait.call_args.args[0]
                assert not form.span_start_var.get() and not form.due_date_var.get()
                form.destroy()
            print("T07–08 context, clear, title only, no due, quick add, edit retained OK")
            choose(tomorrow)
            preview=next(t for t in d.rows[2] if t["repeat_template_id"]==rule)
            writes=c.total_changes
            with patch.object(a,"wait_window") as wait:
                d.edit_item(preview)
                wait.call_args.args[0].destroy()
            assert c.total_changes==writes
            actions.postpone(a,preview,tomorrow+rec.DAY)
            assert not any(t["repeat_template_id"]==rule for t in d.rows[2])
            choose(tomorrow+rec.DAY)
            pair=[t for t in d.rows[2] if t["repeat_template_id"]==rule]
            assert len(pair)==2 and len({t["occurrence_date"] for t in pair})==2
            d.toggle(next(t for t in pair if t.get("preview")))
            assert sum(t["status"]=="已完成" for t in d.rows[2])==1
            assert core.get_task(c,current["id"])["status"]=="已完成"
            assert core.get_task(c,rule)["title"]=="背单词"
            next_preview=next(t for t in d.rows[2] if t.get("preview"))
            with patch.object(actions.messagebox,"askyesno",return_value=True):actions.delete(a,next_preview)
            assert not any(t["repeat_template_id"]==next_preview["repeat_template_id"] for t in d.rows[2])
            other=next(t for t in d.rows[2] if t.get("preview"))
            with patch.object(a,"wait_window") as waiting:
                d.edit_item(other)
                edit=waiting.call_args.args[0]
                edit.title_var.set("仅本次调整")
                edit._save()
            assert core.get_task(c,other["repeat_template_id"])["title"]==other["title"]
            assert len(core.list_tasks(c,keyword="仅本次调整"))==1
            print("T12–13 preview cancel, moved and ordinary slots same date, single edit, completion and cancellation OK")
            writes=c.total_changes
            due=core.due_reminders(c)
            far=date(today.year+3,2,10)
            choose(far)
            assert not core.is_overdue(core.get_task(c,future)) and not d.late
            assert core.due_reminders(c)==due and c.total_changes==writes
            assert all(t.get("preview") for t in d.rows[2])
            print("T14–15 no clock shift, no writes, unchanged reminders")
            choose(date(2028,2,29))
            assert len(d.days)==29 and len(d.rows[2])==3
            hit("下月")
            assert d.month==(2028,3) and d.home_day==date(2028,2,29)
            choose(next(iter(d.fillers)))
            choose(date(2027,12,31))
            hit("下月")
            assert d.month==(2028,1)
            before=d.home_day
            d.rollover(today,tomorrow)
            assert d.home_day==before
            hit("今日")
            d.rollover(today,tomorrow)
            assert d.home_day==tomorrow
            for i in range(-2,3):
                stamp=today+i*rec.DAY
                assert home_days.heading(stamp,today)==("今天" if not i else "",
                    f"{stamp.year}年{stamp.month}月{stamp.day}日 星期"+"一二三四五六日"[stamp.weekday()])
            print("T18 leap day, filler click, new year, midnight follow vs preserve OK")
            hit("今日")
            choose(today.replace(day=11))
            times=[]
            trace=[]
            writes=c.total_changes
            c.set_trace_callback(lambda q:trace.append(q))
            with patch.object(d,"draw",side_effect=AssertionError("full desk rebuild")):
                for i in range(60):
                    value=today.replace(day=i%25+1)
                    start=perf_counter()
                    choose(value)
                    a.update_idletasks()
                    times.append(round(1000*(perf_counter()-start),2))
            c.set_trace_callback(None)
            assert writes==c.total_changes and not errors,errors
            assert not any("FROM daily_skips" in s for s in trace)
            assert len(trace)<=90,trace[:5]
            print("T17 60 clicks ms median/max",statistics.median(times),max(times),"SQL",len(trace),"desk rebuilds 0")
            if out:(out.parent/"日期连点.json").write_text(json.dumps(times))
            hit("日历")
            if getattr(a,"undo_bar",None) and a.undo_bar.winfo_exists():a.undo_bar.destroy()
            a.open_day(today)
            settle(360)
            assert a.drawer.visible and a.drawer.fraction==1
            assert len(a.desk.page.cells)>=28
            photo("month")
            print("T19 full calendar and day panel OK")
            navigate_test()
            assert d.home_day==today
            print("six routes and selected state OK")
            for u,v,name in [(92,93,"确认场地预订"),(23,67,"读书会选题"),(68,25,"分发材料"),(98,100,"提交春季活动场地及读者交流材料的最终修订清单")]:
                add(name,kind="工作下达",urgency=u,importance=v)
            for i in range(45):add("检查展览资料 "+str(i),importance=76,urgency=76)
            hit("规划")
            photo("plan")
            hit("坐标视图")
            settle(240)
            chart_test(a,photo,settle)
            assert core.get_setting(c,"board.axes")=="0"
            hit("全部事项")
            library_test(a,add,select,hit,photo,settle)
            assert not errors,errors
            print("chart, legacy preference and all items OK")
        finally:a._on_close()
        a=app.DirectorDeskApp(path)
        try:
            pump(a,450)
            assert a.current_view=="today" and a.desk.home_day==date.today()
            assert core.get_task(a.conn,undated)["title"]=="给家里打电话"
            assert not hasattr(a.desk,"axes") and core.get_setting(a.conn,"board.axes")=="0"
            print("T20 restart preserved database, default actual today OK")
        finally:a._on_close()


def chart_test(a,photo,settle):
    c=a.quad_canvas
    assert not any("刻度" in t for b,f,t in a.desk.regions)
    assert len(c.find_withtag("area_title"))==8
    texts=[c.itemcget(k,"text") for k in c.find_all() if c.type(k)=="text" and not c.gettags(k)]
    assert "重要程度" in texts and "紧急程度" in texts and not any(x.isdigit() for x in texts)
    photo("coordinates")
    first=next(k for k,v in a.quad_groups.items() if len(v)==1)
    x,y,u,v=c.coords(f"ring:{first}")
    pos=dict(x=round((x+u)/2),y=round((y+v)/2))
    a.quad_side_tree.selection_set(str(first))
    settle()
    c.event_generate("<Motion>",**pos)
    settle()
    assert c.find_withtag("peek") and a.quad_side_tree.selection()==(str(first),)
    photo("selected")
    c.event_generate("<Leave>")
    assert not c.find_withtag("peek")
    first,items=max(a.quad_groups.items(),key=lambda pair:len(pair[1]))
    assert len(items)>=45
    x,y,u,v=c.coords(f"ring:{first}")
    for ev in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
        c.event_generate(ev,x=round((x+u)/2),y=round((y+v)/2))
    settle()
    w=a.picker
    assert len(w.tree.get_children())==len(items)
    w.tree.selection_set(str(items[-1]["id"]))
    w.tree.focus_force()
    settle()
    w.tree.event_generate("<Return>")
    settle()
    assert a.quad_side_tree.selection()==(str(items[-1]["id"]),)
    a.geometry("1040x660+18+18")
    settle(520)
    photo("small-plan")
    buttons=a.quad_side_tree.master.master.winfo_children()[0].winfo_children()
    assert len(buttons)==4 and all(b.winfo_ismapped() and b.winfo_width()>=b.winfo_reqwidth() for b in buttons)
    assert all(b.winfo_x()+b.winfo_width()<=b.master.winfo_width() for b in buttons)
    a.geometry("1584x990+22+18")
    settle(540)


def library_test(a,add,select,hit,photo,settle):
    c=a.conn
    item=add("梨花书社 · 周报",date.today(),importance=80,urgency=86,notes="复核清单并填写摘要。"*45)
    a.refresh_current()
    settle()
    a.library.word.set("梨花")
    settle(280)
    assert len(a.all_tasks)==1
    a._all_select_single(item)
    a._all_toggle_one()
    settle()
    assert core.get_task(c,item)["status"]=="已完成"
    a._all_toggle_one()
    settle()
    assert core.get_task(c,item)["status"]=="待办"
    with patch.object(a,"wait_window") as wait:
        a._all_edit_one()
        form=wait.call_args.args[0]
        form.title_var.set("梨花书社 · 周报定稿")
        form._save()
    a.refresh_current()
    settle()
    assert a.all_tasks[0]["title"].endswith("定稿")
    cv=a.all_canvas
    cv.event_generate("<Button-3>",x=110,y=18)
    settle()
    assert a.task_menu.winfo_ismapped()
    photo("menu",a.task_menu)
    a.task_menu.focus_force()
    a.task_menu.event_generate("<Escape>")
    settle()
    actions.postpone(a,a.all_tasks[0],date.today()+rec.DAY)
    settle()
    assert a.all_tasks[0]["span_start"]==str(date.today()+rec.DAY)
    with patch.object(app.messagebox,"askyesno",return_value=True):
        a._all_select_single(item)
        a._all_delete_selected()
    settle()
    assert not a.all_tasks and not core.get_task(c,item)
    if a.undo_bar.winfo_exists():a.undo_bar.destroy()
    photo("no-matches")
    a._reset_filters()
    settle()
    select("range","跨日事项")
    assert a.all_tasks and all(t["span_start"]!=t["span_end"] for t in a.all_tasks)
    select("range","周期执行")
    assert all(t["repeat_template_id"] for t in a.all_tasks)
    select("range","事项范围")
    select("completion","已逾期")
    assert a.all_tasks and all(core.is_overdue(t) for t in a.all_tasks)
    select("completion","完成情况")
    select("status","已完成")
    assert a.all_tasks and all(t["status"]=="已完成" for t in a.all_tasks)
    select("status","全部状态")
    select("kind","工作下达")
    select("importance","重要")
    select("urgency","立即处理")
    assert a.all_tasks and all(t["importance"]>=50 and t["urgency"]>=80 and t["kind"]=="工作下达" for t in a.all_tasks)
    select("status","已暂停")
    assert not a.all_tasks
    photo("no-filter")
    a._reset_filters()
    settle()
    row=next(t for t in a.all_tasks if t["title"]=="项目例会")
    a._all_select_single(row["id"])
    photo("all")
    b=a.library.boxes["kind"]
    b.open_choices()
    settle(190)
    if a.attributes("-topmost"):
        b.panel.attributes("-topmost",True)
        b.panel.lift()
        settle()
        assert front(b.panel)
    photo("dropdown")
    b.panel.close(immediate=True)
    for i in range(320):
        add(["准备读书会材料","整理采购清单","归档手稿和插图","校对第六章","走访图书馆"][i%5]+f" · 第 {i+1} 期"+("长期志愿者交流活动分工和计划"*20 if i%6==0 else ""),
            date.today()+timedelta(days=i%38),kind=core.KINDS[i%5],importance=i%101,urgency=(i*9)%101)
    a.refresh_current()
    settle(280)
    select("order","最新创建")
    assert a.all_tasks[0]["id"]>a.all_tasks[1]["id"] and len(a.all_tasks)>320
    a.all_canvas.yview_moveto(198/len(a.all_tasks))
    settle()
    expected=a.all_canvas.yview()[0]
    assert expected>.44 and len(a.all_canvas.find_all())<400
    photo("dense")
    hit("周期任务")
    hit("全部事项")
    assert abs(a.all_canvas.yview()[0]-expected)<.01 and a.library.boxes["order"].get()=="最新创建"
    a.geometry("1040x660+18+22")
    settle(650)
    assert abs(a.all_canvas.yview()[0]-expected)<.02
    assert all(b.winfo_ismapped() and b.winfo_width()>=b.winfo_reqwidth() for b in a.all_action_buttons.values())
    assert all(b.winfo_width()>=b.winfo_reqwidth() for b in a.library.boxes.values())
    photo("small-all")
    a.desk.zoom()
    settle(780)
    assert a.state()=="zoomed"
    photo("max-all")
    a.desk.zoom()
    settle(580)
    hit("今日")
    photo("small-home")


if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
