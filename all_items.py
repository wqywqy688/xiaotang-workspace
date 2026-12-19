"""All items on the desktop paper. Keep only visible rows in the canvas."""
from datetime import date
import tkinter as tk
from tkinter import ttk, font
import actions, center, core, form_widgets as ui, wood_ui, windows_input
from desk_art import CREAM, GREEN, MUTED, INK, RULE, SAGE


def query(app,filters,day):
    allowed=None
    if day is not None:
        # Use the very same partition as the desk, before pagination. Includes undoable
        # completions, never calendar appointments, spans, rules or unrelated dates.
        today=date.today()
        schedule=app.desk.schedule
        schedule.sync(today)
        todos=schedule.rows(day,today)[1]
        if not todos or not filters:return todos
        allowed={t["id"] for t in todos}
    rows=core.filtered_items(app.conn,filters.get("range","全部"),filters.get("order"),
        keyword=filters.get("keyword",""),kind=filters.get("kind"),
        status=filters.get("status"),importance_filter=filters.get("importance"),
        urgency_filter=filters.get("urgency"),completion_filter=filters.get("completion"))
    return rows if allowed is None else [t for t in rows if t["id"] in allowed]


class Library(tk.Frame):
    def __init__(self,page):
        super().__init__(page.d,bg=CREAM)
        self.a=a=page.a
        a.library=self
        self.day=page.d.home_day if page.k=="todos" else None
        self.scroll_key="todos_canvas" if self.day else "all_canvas"
        state=a.list_state.setdefault(page.k,{})
        if state.get("day")!=self.day:
            state.clear()
            state["day"]=self.day
            a.scroll_memory.pop(self.scroll_key,None)
        self.state=state
        self.filters=state.setdefault("filters",{})
        a.all_selected_ids=state.get("selected",set())
        self.hot=None
        self.pending=None
        self.boxes={}
        self.colors={k:v["color"] for k,v in center.registry(a.conn).items()}
        width=page.d.g.w
        s=self.s=ui.theme(self,min(1.19,max(.82,width/1480)))
        self.row=s.px(59)
        self.face=font.Font(root=self,font=s.font(18))
        self.small=font.Font(root=self,font=s.font(15))
        if self.filters.get("kind") not in self.colors:self.filters.pop("kind",None)
        self.toolbar()
        body=tk.Frame(self,bg=CREAM)
        body.pack(fill="both",expand=True)
        self.side=side=tk.Frame(body,bg="#f2f2e7",width=s.px(285),padx=12,pady=10)
        side.pack(side="right",fill="y",padx=(s.px(19),0))
        side.pack_propagate(False)
        a.all_detail=side
        side.notes=tk.Text(side,width=1,height=1,bg=side["bg"],fg=INK,font=s.font(16),
                           spacing3=5,wrap="char",bd=0,highlightthickness=0)
        side.notes.tag_configure("title",font=s.font(21,True),foreground=GREEN,spacing3=14)
        side.notes.tag_configure("caption",font=s.font(15,True),foreground=GREEN,spacing1=10)
        wood_ui.auto_bar(side,side.notes)
        side.notes.pack(fill="both",expand=True)
        self.main=main=tk.Frame(body,bg=CREAM)
        main.pack(fill="both",expand=True)
        self.heading=tk.Canvas(main,height=s.px(43),bg=CREAM,bd=0,highlightthickness=0)
        self.heading.pack(fill="x")
        cv=self.cv=a.all_canvas=tk.Canvas(main,bg=CREAM,bd=0,highlightthickness=0,
                        width=1,height=1,yscrollincrement=1,takefocus=True)
        self.scroll=ttk.Scrollbar(main,command=cv.yview)
        cv.configure(yscrollcommand=self.scrolled)
        cv.pack(fill="both",expand=True)
        cv.bind("<Configure>",self.resize)
        cv.bind("<MouseWheel>",self.wheel)
        cv.bind("<Motion>",self.hover)
        cv.bind("<Leave>",lambda e:self.hover(None))
        cv.bind("<Button-1>",self.click)
        cv.bind("<Button-3>",self.click)
        cv.bind("<Double-1>",self.double)
        cv.bind("<Return>",lambda e:a._all_edit_one() if len(a.all_selected_ids)==1 else None)
        cv.bind("<space>",lambda e:a._all_toggle_one() if len(a.all_selected_ids)==1 else None)
        cv.bind("<Control-a>",lambda e:a._all_select_all())
        cv.bind("<Delete>",lambda e:a._all_delete_selected() if a.all_selected_ids else None)
        for key,n in (("Up",-1),("Down",1),("Prior",-8),("Next",8)):
            cv.bind("<"+key+">",lambda e,n=n:self.step(n))
        self.bind("<Destroy>",self.dispose)
        self.reload(False)

    def toolbar(self):
        s,a=self.s,self.a
        header=tk.Frame(self,bg=CREAM)
        header.pack(fill="x",pady=(1,s.px(17)))
        if self.day:
            s.button(header,"‹ 返回",a.back,"plain",width=7).pack(side="left",ipady=3,padx=(0,12))
        self.title="待办事项" if self.day else "全部事项"
        s.label(header,self.title,32 if self.day else 36,INK,True).pack(side="left")
        if self.day:
            stamp=self.day.strftime("%Y年%m月%d日")+" 周"+"一二三四五六日"[self.day.weekday()]
            s.label(header,stamp,18,GREEN,True).pack(side="left",padx=(s.px(18),0))
        self.count=s.label(header,"",17,MUTED)
        self.count.pack(side="left",padx=12)
        s.button(header,"＋ 新建事项",a.new_task,"prime",width=12).pack(side="right",ipady=s.px(5))
        self.word=tk.StringVar(self,self.filters.get("keyword",""))
        s.button(header,"清空",lambda:self.word.set(""),"subtle",width=5).pack(side="right",padx=s.px(12))
        search=ui.Field(header,s,self.word,"搜索待办" if self.day else "搜索标题、备注、来源、地点")
        search.leading="search"
        search.pack(side="right",fill="y")
        search.configure(width=s.px(276 if self.day else 350))
        a.keyword_entry=search.widget
        windows_input.guard_composition(search.widget)
        search.widget.bind("<Return>",lambda e:self.run_search() if not windows_input.composing(e.widget) else None)
        self.word.trace_add("write",self.queue)
        strip=tk.Frame(self,bg=CREAM)
        strip.pack(fill="x",pady=(0,s.px(13)))
        specs=[
            ("kind","全部分类",list(self.colors)),
            ("status","全部状态",["待处理",*core.STATUSES[1:]]),
            ("importance","重要程度",core.IMPORTANCE_CHOICES),
            ("urgency","紧急程度",core.URGENCY_CHOICES),
            ("completion","完成情况",core.COMPLETION_STATES),
            ("range","事项范围",["今天","本周","无日期","跨日事项","周期执行","单次事项"]),
            ("order","默认排序",["截止在前","重要在前","紧急在前","最新创建"])]
        if self.day:
            specs=[(key,label,[v for v in items if v!="已归档"] if key=="status" else items)
                   for key,label,items in specs if key!="range"]
        for i,(key,label,items) in enumerate(specs):
            box=wood_ui.Choice(strip,values=[label,*items],state="readonly",skin=s,width=1,
                               palette=self.colors if key=="kind" else None,font=s.font(16))
            box.set(self.filters.get(key,label))
            def choose(e,k=key):
                if e.widget.current()==0:self.filters.pop(k,None)
                else:self.filters[k]=e.widget.get()
                self.run_search()
            box.bind("<<ComboboxSelected>>",choose)
            strip.columnconfigure(i,weight=1,uniform="filter")
            box.grid(row=0,column=i,sticky="nsew",padx=(0,s.px(9)))
            self.boxes[key]=box
        s.button(strip,"重置",a._reset_filters,"plain",width=6).grid(row=0,column=len(specs),sticky="nsew")
        bar=tk.Frame(self,bg=CREAM)
        bar.pack(side="bottom",fill="x",pady=(s.px(12),0))
        a.all_action_buttons={}
        a.all_selected_label=s.label(bar,"",16,GREEN,True)
        a.all_selected_label.pack(side="left",padx=(0,9))
        for k,t,fn in [("select_all","全选",a._all_select_all),("clear","取消选择",a._all_clear_selection),
                       ("delete","删除选中",a._all_delete_selected),("toggle","完成 / 恢复",a._all_toggle_one),
                       ("edit","编辑",a._all_edit_one),("history","状态历史",a._history)]:
            b=s.button(bar,t,fn,"danger" if k=="delete" else "plain",width=1)
            b.pack(side="left" if k in ("select_all","clear") else "right",padx=4,ipady=2,ipadx=s.px(15)+self.small.measure(t)//2)
            a.all_action_buttons[k]=b

    def dispose(self,e):
        if e.widget is not self:return
        if self.pending:self.after_cancel(self.pending)
        self.state["selected"]=set(self.a.all_selected_ids)

    def queue(self,*args):
        if self.word.get():self.filters["keyword"]=self.word.get()
        else:self.filters.pop("keyword",None)
        if self.pending:self.after_cancel(self.pending)
        self.pending=self.after(160,self.run_search)

    def run_search(self):
        if self.pending:self.after_cancel(self.pending)
        self.pending=None
        self.reload(True)

    def reload(self,reset):
        a=self.a
        rows=a.all_tasks=query(a,self.filters,self.day)
        a.all_tasks_by_id={t["id"]:t for t in rows}
        self.pos={t["id"]:i for i,t in enumerate(rows)}
        a.all_selected_ids=set() if reset else getattr(a,"all_selected_ids",set()).intersection(self.pos)
        self.late={t["id"] for t in rows if core.is_overdue(t)}
        self.done=sum(t["status"]=="已完成" for t in rows)
        self.filtered=any(b.current()!=0 for b in self.boxes.values()) or bool(self.word.get().strip())
        self.count.configure(text=("找到 " if self.filtered else "共 ")+str(len(rows))+" 条")
        if reset:
            a.scroll_memory[self.scroll_key]=0
            self.cv.yview_moveto(0)
        self.hot=None
        self.resize()
        a._all_update_actions()

    def resize(self,e=None):
        h=len(self.a.all_tasks)*self.row
        self.cv.configure(scrollregion=(0,0,1,h))
        if h>self.cv.winfo_height():
            if not self.scroll.winfo_manager():self.scroll.pack(side="right",fill="y",before=self.cv)
        else:self.scroll.pack_forget()
        self.paint(True)

    def scrolled(self,lo,hi):
        self.scroll.set(lo,hi)
        self.paint()

    def wheel(self,e):
        self.cv.yview_scroll(-self.row*2 if e.delta>0 else self.row*2,"units")
        return "break"

    def paint(self,header=False):
        from desk import Desk
        c,s,a=self.cv,self.s,self.a
        w=c.winfo_width()
        if w<60:return
        px=s.px
        # Budget dates and actions first. Only the task title uses the flexible space.
        menu=w-px(24)
        stamp=menu-px(171)
        rank=stamp-px(151)
        kind=rank-px(119)
        if header:
            head=self.heading
            head.delete("all")
            Desk.rounded(head,(0,0,w,px(43)),px(12),SAGE)
            for x,text in [(px(16),"事项"),(kind,"分类"),(rank,"重要与紧急"),(stamp,"日期与时间")]:
                head.create_text(x,px(21),anchor="w",text=text,font=s.font(16,True),fill=GREEN)
        c.delete("all")
        if not a.all_tasks:
            y=max(46,c.winfo_height()//2-18)
            label="没有匹配的事项" if self.word.get().strip() else "当前筛选下没有事项" if self.filtered else "当天暂无待办" if self.day else "还没有事项"
            c.create_text(w/2,y-13,text=label,font=s.font(22,True),fill=INK)
            c.create_text(w/2,y+30,text="清除筛选" if self.filtered else "＋ 新建事项",font=s.font(18,True),fill=GREEN)
            self.empty=(w/2-76,y+7,w/2+76,y+56)
            return
        def fit(text,face,limit):
            text=" ".join(text.split())
            if face.measure(text[:96])<=limit and len(text)<=96:return text
            low,high=0,min(96,len(text))
            while low<high:
                n=(low+high+1)//2
                if face.measure(text[:n]+"…")<=limit:low=n
                else:high=n-1
            return text[:low]+"…"
        start=max(0,int(c.canvasy(0)//self.row))
        for i in range(start,min(len(a.all_tasks),start+3+c.winfo_height()//self.row)):
            t=a.all_tasks[i]
            key=t["id"]
            top=i*self.row
            y=top+self.row/2
            selected=key in a.all_selected_ids
            done=t["status"]=="已完成"
            late=key in self.late
            if selected or i==self.hot:Desk.rounded(c,(0,top+1,w,top+self.row-1),10,"#e5ebd9" if selected else "#f1f1e7")
            c.create_line(px(10),top+self.row-1,w-px(10),top+self.row-1,fill=RULE)
            def text(x,v,ink=INK,face=self.small,anchor="w",cy=y):
                return c.create_text(x,cy,text=v,font=face,fill=ink,anchor=anchor)
            x=px(24)
            r=px(9)
            Desk.rounded(c,(x-r,y-r,x+r,y+r),4,GREEN if selected else CREAM,GREEN if selected else "#aea797",1.5)
            if selected:c.create_line(x-5,y,x-1,y+4,x+5,y-4,fill="white",width=2)
            state="已完成" if done else "已逾期" if late else t["status"].replace("待办","待处理")
            tx=px(44)
            text(tx,state,GREEN if done else "#ae493c" if late else MUTED)
            tx+=px(57)
            value=t["title"]
            if t["repeat_template_id"]:value="周期 · "+value
            elif t["span_start"] and t["span_start"]!=t["span_end"]:value="跨日 · "+value
            label=text(tx,fit(value,self.face,kind-tx-px(10)),MUTED if done else INK,self.face)
            if done:c.create_line(tx,y,c.bbox(label)[2],y,fill=MUTED)
            dot=self.colors.get(t["kind"],GREEN)
            badge=fit(t["kind"],self.small,px(81))
            length=self.small.measure(badge)+px(29)
            Desk.rounded(c,(kind-3,y-px(14),kind+length,y+px(14)),px(12),"#f0eee5")
            c.create_oval(kind+5,y-4,kind+13,y+4,fill=dot,outline="")
            text(kind+px(21),badge)
            text(rank,core.importance_label(t["importance"])+" · "+core.urgency_label(t["urgency"]),GREEN if t["importance"]>=50 else MUTED)
            when=core.cycles.plan(t)
            if t["span_start"] and t["span_start"]!=t["span_end"]:
                start,end=t["span_start"],t["span_end"]
                when=start+" 至 "+(end[5:] if start[:4]==end[:4] else end)
            text(stamp,fit(when,self.small,menu-stamp-px(18)),"#ae493c" if late else MUTED)
            text(menu,"···",GREEN,s.font(20,True),"center")

    def index(self,e):
        i=int(self.cv.canvasy(e.y)//self.row)
        return i if 0<=i<len(self.a.all_tasks) else None

    def hover(self,e):
        i=self.index(e) if e else None
        if self.hot!=i:
            self.hot=i
            self.paint()
        self.cv.configure(cursor="hand2" if i is not None or not self.a.all_tasks else "")

    def step(self,delta):
        a=self.a
        if not a.all_tasks:return "break"
        current=next(iter(a.all_selected_ids),None)
        i=max(0,min(len(a.all_tasks)-1,self.pos.get(current,-1 if delta>0 else len(a.all_tasks))+delta))
        a._all_select_single(a.all_tasks[i]["id"])
        top=self.cv.canvasy(0)
        h=self.cv.winfo_height()
        if i*self.row<top or (i+1)*self.row>top+h:
            self.cv.yview_moveto(max(0,i*self.row if delta<0 else (i+1)*self.row-h)/(len(a.all_tasks)*self.row))
        return "break"

    def double(self,e):
        i=self.index(e)
        if i is not None and self.s.px(100)<e.x<self.cv.winfo_width()-self.s.px(47):
            self.a._all_edit_task(self.a.all_tasks[i]["id"])
        else:self.click(e)

    def click(self,e):
        self.cv.focus_set()
        a=self.a
        i=self.index(e)
        if i is None:
            if not a.all_tasks:
                x,y,u,v=self.empty
                if x<=e.x<=u and y<=e.y<=v:
                    a._reset_filters() if self.filtered else a.new_task()
            return
        t=a.all_tasks[i]
        key=t["id"]
        if e.num==3 or e.x>=self.cv.winfo_width()-self.s.px(47):
            a._all_select_single(key)
            actions.menu(a,t,e.x_root,e.y_root)
        elif e.x<=self.s.px(42) or e.state&4:
            a.all_selected_ids.symmetric_difference_update({key})
            a._all_update_actions()
        elif e.x<=self.s.px(99):
            a._all_select_single(key)
            a._all_toggle_one()
        else:a._all_select_single(key)

    def selection(self):
        a=self.a
        self.paint()
        n=len(a.all_selected_ids)
        view=self.side.notes
        view.configure(state="normal")
        view.delete("1.0","end")
        def line(label,value):
            view.insert("end",label+"\n","caption")
            view.insert("end",str(value)+"\n")
        if n==1:
            t=a.all_tasks_by_id[next(iter(a.all_selected_ids))]
            view.insert("end",t["title"]+"\n","title")
            line("分类与状态",t["kind"]+" · "+t["status"].replace("待办","待处理"))
            line("时间安排",core.cycles.plan(t))
            if t["repeat_template_id"]:line("周期执行日",t["occurrence_date"])
            if t.get("original_plan"):line("原计划",t["original_plan"])
            line("重要与紧急",f'{core.importance_label(t["importance"])} {t["importance"]} · {core.urgency_label(t["urgency"])} {t["urgency"]}')
            for k,label in (("remind_at","提醒"),("source","来源"),("location","地点"),("notes","备注")):
                if t[k]:line(label,t[k])
        else:
            view.insert("end",(f"已选 {n} 条" if n else "事项概览")+"\n","title")
            line("当前列表",f"{len(a.all_tasks)} 条事项 · {self.done} 条已完成")
            if self.late:line("已逾期",f"{len(self.late)} 条")
            if n:line("批量处理","可删除所选事项，或取消选择后单独编辑。")
            elif a.all_tasks:line("操作提示","点击标题查看详情，点击状态完成或恢复。勾选左侧方框可多选。")
        view.configure(state="disabled")
