"""Single-day occurrence checklist and completion history on the paper surface."""
from datetime import date
import tkinter as tk
from tkinter import ttk
import core
import form_widgets as ui
import wood_ui as wood
from desk_art import CREAM, INK, SAGE, MUTED, GREEN


def progress(tasks):
    done = sum(t["status"]=="已完成" for t in tasks)
    return done, len(tasks)-done


def execution_time(task):
    start = task.get("repeat_time") or task.get("start_time")
    end = task.get("end_time")
    return f"{start} – {end}" if start and end else start or "全天"


def build(app, parent, p):
    core.ensure_daily_instances(app.conn)
    tasks = core.list_daily_instances(app.conn)
    done, left = app.daily_counts = progress(tasks)
    history = app.daily_tab=="完成记录"
    rows = core.daily_completions(app.conn) if history else tasks
    theme = ui.theme(parent)
    panel = tk.Frame(parent,bg=CREAM)
    panel.pack(fill="both",expand=True)
    tabs = tk.Frame(panel,bg=CREAM)
    tabs.pack(fill="x",pady=(5,14))
    selected = tk.StringVar(tabs,app.daily_tab)
    for name in ("今日执行","完成记录"):
        ttk.Radiobutton(tabs,text=name,style="Segment.TRadiobutton",variable=selected,value=name,
                        command=lambda n=name:app.show_daily(n)).pack(side="left",padx=(0,5))
    tabs.selection = selected
    wood.action(tabs,"管理周期任务",app.open_template_manager).pack(side="right",ipadx=12,ipady=5)
    head = tk.Frame(panel,bg=SAGE,padx=18,pady=10)
    head.pack(fill="x")
    today = date.today()
    title = "按完成时间排列" if history else f"{today.month}月{today.day}日  {core.chinese_weekday(today)}"
    tk.Label(head,text=title,bg=SAGE,fg=GREEN,font=theme.font(19,True)).pack(side="left")
    total = f"共 {len(rows)} 条记录" if history else f"已完成 {done} / {len(rows)}    剩余 {left} 项"
    tk.Label(head,text=total,bg=SAGE,fg=GREEN,font=theme.font(17,True)).pack(side="right")
    if not history:
        line=tk.Canvas(panel,height=4,bg="#edeade",bd=0,highlightthickness=0)
        line.pack(fill="x")
        bar=line.create_rectangle(0,0,0,4,fill=GREEN,outline="")
        line.bind("<Configure>",lambda e:line.coords(bar,0,0,e.width*done/max(1,len(rows)),4))
    if not rows:
        text = "还没有完成记录" if history else "今天暂无周期任务，点击「新建周期任务」安排重复计划。"
        tk.Label(panel,text=text,bg=CREAM,fg=MUTED,font=theme.font(18)).pack(expand=True)
        return
    hint = "按完成时间倒序排列，恢复待处理后移出本页" if history else "点击方框或按空格完成或恢复，方向键切换事项"
    tk.Label(panel,text=hint,bg=CREAM,fg=MUTED,font=theme.font(14)).pack(side="bottom",anchor="w",pady=6)
    desc=tk.Label(panel,bg=CREAM,fg=GREEN,font=theme.font(16),justify="left",anchor="w",height=2)
    desc.pack(side="bottom",fill="x",pady=(4,0))
    frame=tk.Frame(panel,bg=CREAM)
    frame.pack(fill="both",expand=True,pady=(6,0))
    style=ttk.Style(parent)
    style.configure("Cycle.Paper.Treeview",font=theme.font(17),rowheight=52,indent=0)
    cols=[("事项",180),("任务日期",155),("完成时间",196)] if history else [
        ("事项",160),("执行时间",152),("优先级",186),("状态",112)]
    tree=app.daily_tree=ttk.Treeview(frame,columns=[k for k,_ in cols],height=1,
        show="headings" if history else "tree",style="Cycle.Paper.Treeview",selectmode="browse")
    tree.pack(fill="both",expand=True)
    wood.auto_bar(frame,tree)
    tree.column("#0",width=50,stretch=False,anchor="center")
    for col,width in cols:
        tree.heading(col,text=col)
        tree.column(col,width=width,stretch=col=="事项",anchor="w" if col=="事项" else "center")
    tree.tag_configure("done",foreground=MUTED)
    tree.tag_configure("late",foreground="#994d38")
    tree.tag_configure("normal",foreground=INK)
    by_id={str(t["id"]):t for t in rows}
    for key,t in by_id.items():
        checked=t["status"]=="已完成"
        late=core.is_overdue(t)
        status=t["status"].replace("待办","待处理")
        values=(t["title"],t["occurrence_date"],t["completed_at"] or "—") if history else (
            t["title"],execution_time(t),p.priority_text(t),"已逾期" if late else status)
        tree.insert("","end",iid=key,values=values,
                    image=theme.icon("todo" if checked else "empty_box",23,GREEN if checked else MUTED),
                    tags=("done" if checked else "late" if late else "normal",))

    def select(event=None):
        if tree.selection():
            t=by_id[tree.selection()[0]]
            desc.configure(text=p.shorten(t["title"],50)+"\n"+p.shorten(t["notes"] or "无备注",55))
    tree.bind("<<TreeviewSelect>>",select)

    def toggle(key):
        if key in by_id:
            app.daily_focus=key
            app.toggle_daily(int(key),by_id[key]["status"]!="已完成")
        return "break"
    if not history:
        def press(e):
            if tree.identify_column(e.x)=="#0" and tree.identify_row(e.y):
                return toggle(tree.identify_row(e.y))
        tree.bind("<Button-1>",press)
        tree.bind("<space>",lambda e:toggle(tree.focus()))
    key=app.daily_focus if app.daily_focus in by_id else next(iter(by_id))
    tree.selection_set(key)
    tree.focus(key)
    tree.see(key)
    if not history and app.daily_focus:tree.focus_set()
