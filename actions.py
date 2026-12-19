"""Shared task menus, transient feedback, and record browsers."""
import tkinter as tk
import form_widgets as ui, wood_ui as wood
from tkinter import ttk
from datetime import datetime,date,timedelta
import prompts as messagebox
import core,records,recurrence as rec,flow
from desk_art import CREAM,INK,GREEN,MUTED,SAGE


def toast(a,text,undo=None):
    old=getattr(a,"undo_bar",None)
    if old and old.winfo_exists():
        old.destroy()
    bar=a.undo_bar=tk.Frame(a,bg=GREEN,padx=12,pady=6)
    tk.Label(bar,text=text,bg=GREEN,fg=CREAM,font=(a.desk.family,-17)).pack(side="left",padx=8)
    def reverse():
        bar.destroy()
        try:
            undo()
        except ValueError as ex:
            a.refresh_current()
            a.notice(str(ex))
            return
        a.refresh_current()
        a.notice("已撤销")
    if undo:
        ttk.Button(bar,text="撤销",style="Small.TButton",command=reverse).pack(side="left")
    bar.place(relx=.5,rely=1,y=-10,anchor="s")
    timer=bar.after(5100,bar.destroy)
    bar.bind("<Destroy>",lambda e:bar.after_cancel(timer) if e.widget==bar else None)
    return bar


def removed(a,title,*tokens):
    toast(a,"已删除  "+title[:22],lambda:records.restore(a.conn,tokens))


def delete(a,t,parent=None):
    msg="移入回收站，30 天内可恢复。"
    if t["repeat_rule"]:
        msg="整个系列和未完成实例将移入回收站，停止后续提醒。已完成及归档记录保留。"
    elif t["repeat_template_id"]:
        msg="仅取消本次执行，不影响其他日期。30 天内可恢复。"
    if messagebox.askyesno("确认删除",t["title"][:35]+"\n"+msg,parent=parent or a):
        removed(a,t["title"],records.remove(a.conn,rec.resolve(a.conn,t)))
        if not parent:
            a.refresh_current()
        return True


def copy_task(a,t):
    from app import TaskDialog
    seed=records.duplicate(t)
    if t.get("repeat_rule"):
        seed.update(due_at=str(date.today())+" "+(t["repeat_time"] or "23:59"),day_only=not t["repeat_time"])
    dlg=TaskDialog(a,seed=seed)
    a.wait_window(dlg)
    if dlg.result:
        a.refresh_current()


def postpone(a,t,target):
    try:
        key=rec.resolve(a.conn,t)
        old=records.move(a.conn,key,target)
    except ValueError as ex:
        return messagebox.showwarning("延期",str(ex),parent=a)
    a.refresh_current()
    current=core.get_task(a.conn,key)
    msg="已安排至 "+str(target) if target else "已取消日期"
    if core.is_overdue(current):
        msg+="  ·  调整后仍逾期"
    toast(a,msg,lambda:records.undo_move(a.conn,old))


def custom_date(a,t):
    import app,composer
    target=tk.StringVar(a,str(records.original_day(t) or date.today()))
    popup=composer.choose_date(a,app,target,lambda value:postpone(a,t,value))
    a.wait_window(popup)


def menu(a,t,x=None,y=None,after=None):
    if not t:
        return
    w=a.task_menu=tk.Toplevel(a,bg=CREAM,bd=0,highlightthickness=1,highlightbackground=SAGE)
    w.overrideredirect(True)
    w.transient(a)
    buttons=[]
    def close():
        if w.winfo_exists():
            w.destroy()
            if after:
                after()
    def add(title,fn):
        def go():
            w.destroy()
            if fn:
                fn()
            if after:
                after()
        b=tk.Button(w,text=title,anchor="w",padx=18,pady=5,font=(a.desk.family,-17),
                    fg=INK,bg=CREAM,activebackground=SAGE,activeforeground=GREEN,relief="flat",
                    highlightthickness=1,highlightbackground=CREAM,highlightcolor=GREEN,bd=0,command=go)
        b.pack(fill="x",padx=4)
        b.bind("<Enter>",lambda e:b.configure(bg=SAGE))
        b.bind("<Leave>",lambda e:b.configure(bg=CREAM))
        b.bind("<Return>",lambda e:b.invoke())
        buttons.append(b)
    tk.Label(w,text=t["title"][:16],font=(a.desk.family,-16,"bold"),fg=GREEN,bg=SAGE,
             anchor="w",padx=18,pady=10).pack(fill="x")
    add("编辑本次" if t["repeat_template_id"] else "编辑事项",lambda:a.desk.edit_item(t))
    done=t["status"]=="已完成"
    add("撤销完成" if done else "标记完成",lambda:a.desk.toggle(t))
    if not done and t["status"]!="已归档":
        today=date.today()
        day=records.original_day(t)
        items=[("延期至明天",today+rec.DAY),("延期至后天",today+2*rec.DAY),("延后 7 天",(day or today)+7*rec.DAY)]
        if core.is_overdue(t):
            items.insert(0,("重新安排至今天",today))
        ttk.Separator(w).pack(fill="x",padx=12,pady=3)
        for label,value in items:
            add(label+"    "+value.strftime("%m 月 %d 日"),lambda v=value:postpone(a,t,v))
        add("自定义日期…",lambda:custom_date(a,t))
        if day and not t["repeat_template_id"]:
            add("取消日期",lambda:postpone(a,t,None))
    ttk.Separator(w).pack(fill="x",padx=12,pady=3)
    add("复制为单次事项" if t["repeat_template_id"] else "复制事项",lambda:copy_task(a,t))
    if t["repeat_template_id"]:
        import center
        parent=core.get_task(a.conn,t["repeat_template_id"])
        if parent:
            add("编辑整个系列",lambda:center.rule(a,parent))
    add("仅取消本次" if t["repeat_template_id"] else "移入回收站",lambda:delete(a,t))
    w.update_idletasks()
    x=min(x or a.winfo_pointerx(),w.winfo_screenwidth()-w.winfo_reqwidth()-20)
    y=min(y or a.winfo_pointery(),w.winfo_screenheight()-w.winfo_reqheight()-60)
    w.geometry(f"+{max(0,x)}+{max(0,y)}")
    w.update_idletasks()
    ui.rounded_window(w,14)
    w.bind("<Escape>",lambda e:close())
    flow.outside(w,close)
    w.grab_set()
    def step(n):
        current=getattr(w,"active",-1)
        if current>=0:
            buttons[current].configure(bg=CREAM)
        w.active=(current+n)%len(buttons)
        buttons[w.active].configure(bg=SAGE)
        return "break"
    w.bind("<Up>",lambda e:step(-1))
    w.bind("<Down>",lambda e:step(1))
    w.bind("<Return>",lambda e:buttons[max(0,getattr(w,"active",0))].invoke())
    w.focus_set()
    return w


def browse(a,mode="完成记录",series=None):
    from overlays import overlay,label,frame
    from records import ranges
    trash=mode=="回收站"
    done=mode=="完成记录"
    overdue=mode=="逾期事项"
    w=a.records_window=overlay(a,mode,1120,760)
    if w.winfo_screenwidth()>=1060:
        w.minsize(912,420)
    header=frame(w,padx=22,pady=16)
    title=label(header,mode,28,True,GREEN)
    title.pack(side="left")
    ui.moveable(w,title,header)
    def button(box,text,fn,side="left",primary=False):
        b=ttk.Button(box,text=text,style="Primary.TButton" if primary else "Small.TButton",command=fn)
        b.pack(side=side,padx=4)
        return b
    wood.action(header,"关闭",w.dismiss,"subtle","close").pack(side="right",ipadx=5,ipady=6)
    label(header,"默认保留 30 天" if trash else "按完成时间倒序  ·  永久保留" if done else "保留原计划日期",16,color=MUTED).pack(side="left",padx=18)
    filters=frame(w,padx=22)
    q=w.q=tk.StringVar(w)
    entry=ui.Field(filters,w.s,q,"搜索名称或内容")
    entry.leading="search"
    entry.configure(width=180,height=41)
    entry.pack(side="left",fill="x",expand=True,padx=(0,9))
    w.entry=entry.widget
    def combo(values,width=9):
        v=tk.StringVar(w,values[0])
        import center
        palette={k:meta["color"] for k,meta in center.registry(a.conn).items()} if "未分类" in values else {}
        wood.Choice(filters,textvariable=v,values=values,palette=palette,width=width,state="readonly").pack(side="left",padx=5,ipady=5)
        return v
    typ=combo(["全部","普通事项","跨日期","周期单次","周期系列","便利贴"] if trash else ["全部","普通事项","周期任务"]) if trash or done else tk.StringVar(w,"全部")
    kind=combo(["全部",*core.KINDS]) if not trash else tk.StringVar(w,"全部")
    when=combo(["全部时间","今天","昨天","本周","本月","本年","自定义"],9) if done else tk.StringVar(w,"全部时间")
    w.when=when
    dates=tk.Frame(w,bg=CREAM)
    bounds=[tk.StringVar(w,str(date.today())) for i in range(2)]
    import pickers
    w.fields={}
    w.field_names={}
    w.clear_date=lambda v:v.set("")
    w.bounds_vars=bounds
    for caption,v in zip(("完成日期从","至"),bounds):
        label(dates,caption,16,color=MUTED).pack(side="left",padx=6)
        field=ui.Field(dates,w.s,v,"选择日期",icon="calendar",open_panel=lambda v=v:pickers.choose_date(w,target=v))
        field.configure(width=168,height=39)
        field.pack(side="left",padx=3)
        w.fields[str(v)]=field
        w.field_names[str(v)]="起始日期" if v==bounds[0] else "截止日期"
    error=label(dates,"",15,color=w.s.error)
    error.pack(side="left",padx=13)
    foot=frame(w,"bottom",padx=18,pady=12)
    status=label(foot,"",16,color=MUTED)
    detail=tk.Text(w,bg=SAGE,fg=INK,relief="flat",height=3,width=1,padx=12,pady=9,
                   wrap="char",font=(a.desk.family,-17))
    detail.pack(side="bottom",fill="x",padx=22)
    detail.bind("<MouseWheel>",lambda e:detail.yview_scroll(-1 if e.delta>0 else 1,"units"))
    box=tk.Frame(w,bg=CREAM)
    box.pack(fill="both",expand=True,padx=22,pady=14)
    columns=["名称","类型","原分类","删除时间","剩余时间"] if trash else ["事项","分类","计划时间","完成时间" if done else "状态","类型"]
    tree=w.tree=ttk.Treeview(box,style="Paper.Treeview",columns=columns,show="headings",height=4,selectmode="extended" if trash else "browse")
    for col,width in zip(columns,(290,128,192,194,128)):
        tree.heading(col,text=col,anchor="w")
        tree.column(col,width=width,minwidth=65,anchor="w")
    wood.auto_bar(box,tree)
    tree.tag_configure("tint",background="#f4f3e9")
    tree.tag_configure("hover",background="#e8eddd")
    def hover(e):
        key=tree.identify_row(e.y) if e else ""
        if key==getattr(tree,"hot",""):return
        for i in (getattr(tree,"hot",""),key):
            if i and tree.exists(i):tree.item(i,tags=("hover",) if i==key else ("tint",) if tree.index(i)%2 else ())
        tree.hot=key
    tree.bind("<Motion>",hover)
    tree.bind("<Leave>",lambda e:hover(None))
    tree.pack(fill="both",expand=True)
    empty=label(box,"没有符合条件的记录",18,color=MUTED)
    rows={}
    page=0
    def chosen():
        return [rows[i] for i in tree.selection() if i in rows]
    controls={}
    def info(e=None):
        items=chosen()
        for op,b in controls.items():
            enabled=bool(rows) if op=="清空" else bool(items)
            b.configure(state="normal" if enabled else "disabled")
        detail.configure(state="normal")
        detail.delete("1.0","end")
        if items:
            t=items[0]
            text=t["title"]
            if not trash:
                plan=t.get("arrangement",rec.plan(t))
                text+="   ·   "+plan
                if t["original_plan"]:text+="   原计划 "+t["original_plan"]
                if t["occurrence_date"]:text+="   周期执行日 "+t["occurrence_date"]
                text+="\n"+t["notes"]
            detail.insert("1.0",text)
        elif rows:
            detail.insert("1.0","选择一行查看详情")
        detail.configure(state="disabled")
    def refresh(*args,reset=True):
        nonlocal page
        if reset:page=0
        if when.get()=="自定义":
            dates.pack(fill="x",after=filters,padx=22,pady=(8,0))
        else:
            dates.pack_forget()
        query=q.get().strip()
        if done:
            start,end=ranges(when.get(),[v.get() for v in bounds])
            error.configure(text="")
            try:
                if when.get()=="自定义" and not (start and end):raise ValueError
                if start and date.fromisoformat(start)>date.fromisoformat(end):raise ValueError
            except ValueError:
                error.configure(text="请检查日期及起止顺序")
                data=[]
            else:
                data=list(records.completed(a.conn,start,end,kind.get(),typ.get(),query,50*page))
        elif trash:
            data=[t for t in records.trash(a.conn) if typ.get() in ("全部",t["type"]) and query.casefold() in (t["title"]+t["kind"]+t["payload"]).casefold()][50*page:]
        else:
            data=[t for t in core.list_tasks(a.conn,keyword=query,kind=kind.get()) if
                  (not t["repeat_template_id"] and core.is_overdue(t) if overdue else
                   t["repeat_template_id"]==series and t["occurrence_date"]<=str(date.today()))][50*page:]
        rows.clear()
        tree.delete(*tree.get_children())
        for t in data[:50]:
            if trash:
                left=datetime.fromisoformat(t["deleted_at"])+records.RETENTION-datetime.now()
                vals=[t["title"],t["type"],t["kind"] or "—",t["deleted_at"].replace("T"," "),f"{max(0,left.days+1)} 天" if left.days>=0 else "待清理"]
            else:
                vals=[t["title"],t["kind"],t["original_plan"] or t.get("arrangement",rec.plan(t)),
                      t["completed_at"] if done else t["status"],"周期任务" if t["repeat_template_id"] else "普通事项"]
            rows[tree.insert("","end",values=vals,tags=("tint",) if len(rows)%2 else ())]=t
        if rows:empty.place_forget()
        else:empty.place(relx=.5,rely=.55,anchor="center")
        status.configure(text=f"第 {page+1} 页")
        prev.configure(state="normal" if page else "disabled")
        nxt.configure(state="normal" if len(data)>50 else "disabled")
        if rows:tree.selection_set(next(iter(rows)))
        info()
    def turn(step):
        nonlocal page
        page+=step
        refresh(reset=False)
    nxt=button(foot,"下一页",lambda:turn(1),"right")
    status.pack(side="right",padx=6)
    prev=button(foot,"上一页",lambda:turn(-1),"right")
    def changed():
        a.refresh_current()
        refresh()
        w.lift()
        w.grab_set()
    def act(op):
        items=chosen()
        if not items and op!="清空":return
        if trash:
            tokens=[t["token"] for t in (records.trash(a.conn) if op=="清空" else items)]
            if op=="恢复":
                try:
                    records.restore(a.conn,tokens)
                except ValueError as exc:
                    return messagebox.showwarning("恢复",str(exc),parent=w)
            elif messagebox.askyesno("确认永久删除",f"将永久删除 {len(tokens)} 项，无法恢复。确定继续？",parent=w):
                records.purge(a.conn,tokens)
            changed()
            return
        t=items[0]
        if op=="撤销完成":
            core.set_status(a.conn,t["id"],"待办")
        elif op=="删除":
            if delete(a,t,w):
                w.destroy()
                a.refresh_current()
                return
        else:
            w.grab_release()
            w.withdraw()
            def back():
                if w.winfo_exists():
                    w.deiconify()
                    changed()
            if op=="更多":
                return menu(a,t,after=back)
            try:
                if op=="复制":copy_task(a,t)
                else:a.edit_task(t["id"])
            finally:back()
            return
        changed()
    ops=["恢复","永久删除","清空"] if trash else ["撤销完成","复制","删除"] if done else ["更多","编辑"]
    for i,op in enumerate(ops):
        controls[op]=button(foot,{"清空":"清空回收站","恢复":"恢复所选","复制":"复制为单次事项"}.get(op,op),lambda op=op:act(op),primary=not i)
    for v in (q,kind,typ,when,*bounds):v.trace_add("write",refresh)
    tree.bind("<<TreeviewSelect>>",info)
    if not trash and not done:
        tree.bind("<Double-1>",lambda e:act("编辑"))
        tree.bind("<Button-3>",lambda e:(tree.selection_set(tree.identify_row(e.y)),act("更多")) if tree.identify_row(e.y) else None)
    refresh()
    return w
