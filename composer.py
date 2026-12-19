"""The same two-column form is used for creation, editing and repeat rules."""
from datetime import date,timedelta
import tkinter as tk
from tkinter import ttk
import core,design,flow,windows_input
import form_rules as rules
import form_widgets as ui
import pickers
from pickers import choose_date,choose_time
import recurrence as rec
import prompts as messagebox


def binary(line,ctl,field,labels):
    pick=tk.IntVar(line)
    def sync(*args,v=pick,c=ctl):v.set(int(c.get()>=50))
    ctl.value_var.trace_add("write",sync)
    sync()
    for j,title in enumerate(labels):
        def select(c=ctl,val=(75,25)[j] if field=="importance" else (65,12)[j]):
            c.on_manual()
            c.set_value(val)
        ttk.Radiobutton(line,text=title,style="Segment.TRadiobutton",variable=pick,value=1-j,command=select).pack(side="left",fill="x",expand=True)


def series(d):
    if messagebox.askyesno("编辑系列","离开本次编辑并打开周期规则？未保存的输入会丢失。",parent=d):
        a=d.app
        d.destroy()
        import center
        rule=core.get_task(a.conn,d.task["repeat_template_id"])
        if rule:center.rule(a,rule)
        else:messagebox.showinfo("已停止","所属规则已删除，仍可编辑本次记录。",parent=a)

class TaskForm(tk.Toplevel):
    default_color=core.DEFAULT_SPAN_COLOR
    inputs=("title_var","kind_var","status_var","source_var","location_var","due_date_var","due_time_var",
            "remind_var","span_start_var","span_end_var","span_color_var","start_time","repeat","mode",
            "minutes","until","forever","finish_time","month_num","day_num")

    def __init__(self,app,api,task,default_date,*,seed=None,category=None,quadrant=None,period=None):
        super().__init__(app,bg=api.WHITE)
        self.withdraw()
        self.app,self.api,self.task=app,api,task
        self.is_rule=bool(task and task.get("repeat_rule"))
        self.instance=bool(task and task.get("repeat_template_id"))
        self.period_entry=bool(period)
        self.saving=self.result=self.ready=False
        self.popup=None
        self.title("编辑整个系列" if self.is_rule else "编辑事项" if task else "新建事项")
        self.transient(app)
        self.overrideredirect(True)
        self.resizable(False,False)
        self.bounds=ui.bounds(app)
        x,y,u,v=self.bounds
        # Use screen work area and the actual Tk DPI, not the monitor's nominal resolution.
        unit=max(.74,min(1.24,.77+self.winfo_fpixels("1i")/560,(u-x-30)/1110,(v-y-34)/735))
        self.s=s=ui.theme(self,unit)
        self.px=s.px
        self.margin=s.px(36)
        self.row_h=s.px(42)
        self.gap=s.px(9 if v-y<=735 else 12)
        self.fields,self.field_names,self.errors={},{},{}
        import center
        self.kinds=center.registry(app.conn)
        for name in self.inputs+("summary","reason","hint","quick_target","title_hint"):
            setattr(self,name,tk.StringVar(self))
        self.week=[tk.IntVar(self) for _ in range(7)]
        self.active_date=self.due_date_var
        self.build()
        self.fill(task or seed or {},default_date,category,quadrant,period)
        self.last_repeat=self.repeat.get()
        self.saved_times={}
        self._layout_job=None
        self.ready=True
        self.urgency_control.on_manual=lambda:self.mode.set("manual")
        for v in [getattr(self,n) for n in self.inputs]+self.week:
            v.trace_add("write",self.changed)
        self.urgency_control.value_var.trace_add("write",lambda *_:self.update_reason() if self.mode.get()=="manual" else None)
        self.render_pattern()
        self.refresh()
        self._preview_job=self.after(30000,self.tick)
        self.bind("<Destroy>",self.cleanup,add="+")
        self.bind("<MouseWheel>",self.scroll_body)
        self.bind("<FocusIn>",self.follow_focus,add="+")
        self.bind("<Control-Return>",self.submit)
        self.title_entry.bind("<Return>",self.submit)
        self.title_entry.bind("<KP_Enter>",self.submit)
        self.bind("<Alt-F4>",lambda e:self._cancel())
        flow.guard(self,lambda:flow.form_data(self))
        self.bind("<Escape>",self.escape)
        self.protocol("WM_DELETE_WINDOW",self._cancel)
        self.update_idletasks()
        self.center()
        self.deiconify()
        self.lift()
        self.update_idletasks()
        ui.rounded_window(self,s.px(22))
        self.grab_set()
        self.title_entry.focus_force()
        self.title_entry.icursor("end")
        windows_input.guard_composition(self.title_entry)
        design.fade(self)

    def build(self):
        s,p=self.s,self.px
        self.surface=surface=tk.Frame(self,bg=s.paper)
        surface.pack(fill="both",expand=True)
        head=tk.Frame(surface,bg=s.paper)
        head.pack(side="top",fill="x",padx=self.margin,pady=(p(21),p(18)))
        title=s.label(head,self.title(),31,bold=True)
        title.grid(row=0,column=0,sticky="w")
        head.columnconfigure(0,weight=1)
        close=s.button(head,"",self._cancel,"subtle","close")
        close.grid(row=0,column=1,sticky="ne",ipadx=p(10),ipady=p(5))
        self.title_hint.set("填写名称并确认重复规则，即可创建周期任务。" if not self.task and self.period_entry else
            "只需填写事项名称即可创建，其他信息均可稍后补充。" if not self.task else
            "修改后应用于整个系列，保留已完成记录和单次调整。" if self.is_rule else
            "仅修改本次执行，不影响其他日期的安排。" if self.instance else "事项名称为必填项，其他信息可随时调整。")
        intro=s.label(head,size=16,color=s.secondary,textvariable=self.title_hint)
        intro.grid(row=1,column=0,columnspan=2,sticky="w",pady=(p(3),p(15)))
        ui.moveable(self,head,title,intro)
        name=tk.Frame(head,bg=s.paper,height=p(56))
        name.grid(row=2,column=0,columnspan=2,sticky="ew")
        name.columnconfigure(1,weight=1)
        cap=tk.Frame(name,bg=s.paper)
        cap.grid(row=0,column=0,padx=(0,p(14)))
        s.label(cap,"事项名称",18,bold=True).pack()
        s.label(cap,"必填",14,s.green).pack(anchor="w")
        title_box=ui.Field(name,s,self.title_var,"输入事项名称……",large=True)
        title_box.grid(row=0,column=1,sticky="ew")
        self.title_entry=title_box.widget
        self.fields[str(self.title_var)]=title_box
        self.status=s.combo(name,self.status_var,["待处理","已暂停"] if self.is_rule else self.api.DISPLAY_STATUS)
        self.status.grid(row=0,column=2,sticky="nsew",padx=(p(14),0),pady=p(5))
        name.columnconfigure(2,minsize=p(156))
        self.footer=bar=tk.Frame(surface,bg=s.paper)
        bar.pack(side="bottom",fill="x",padx=self.margin,pady=(p(12),p(22)))
        tk.Frame(bar,bg=s.line,height=1).pack(fill="x",pady=(0,p(15)))
        self.create=s.button(bar,"保存修改" if self.task else "创建事项",self._save,"prime")
        self.create.pack(side="right",ipadx=p(67),ipady=p(10))
        self.cancel=s.button(bar,"取消",self._cancel)
        self.cancel.pack(side="right",padx=p(13),ipadx=p(47),ipady=p(10))
        if self.task:
            label="删除系列" if self.is_rule else "取消本次" if self.instance else "删除"
            s.button(bar,label,self.remove,"danger","delete").pack(side="left",ipadx=p(38 if len(label)>2 else 28),ipady=p(8))
            s.button(bar,"状态历史",self.history,"subtle").pack(side="left",ipadx=p(35),ipady=p(8),padx=(0,p(10)))
        s.label(bar,image=s.icon("calendar",21)).pack(side="left",padx=(0,p(9)))
        self.summary_label=s.label(bar,size=16,color=s.green,textvariable=self.summary,justify="left")
        self.summary_label.pack(side="left",fill="x",expand=True)
        self.summary_label.bind("<Configure>",lambda e:self.summary_label.configure(wraplength=max(100,e.width-1)))
        wrap=tk.Frame(surface,bg=s.paper)
        wrap.pack(fill="both",expand=True,padx=(self.margin,self.margin))
        self.canvas=cv=tk.Canvas(wrap,highlightthickness=0,bd=0,bg=s.paper,width=1,height=1)
        self.scroll=ttk.Scrollbar(wrap,command=cv.yview)
        cv.configure(yscrollcommand=self.scroll.set)
        cv.pack(side="left",fill="both",expand=True)
        self.form=form=tk.Frame(cv,bg=s.paper)
        self.window=cv.create_window(0,0,anchor="nw",window=form)
        form.columnconfigure(0,weight=48,uniform="fields")
        form.columnconfigure(2,weight=52,uniform="fields")
        form.rowconfigure(0,weight=1)
        self.left,self.right=[tk.Frame(form,bg=s.paper) for _ in range(2)]
        self.left.grid(row=0,column=0,padx=(0,p(29)),sticky="nsew")
        tk.Frame(form,bg=s.line,width=1).grid(row=0,column=1,sticky="ns",pady=4)
        self.right.grid(row=0,column=2,padx=(p(29),0),sticky="nsew")
        for box,caption,icon in [(self.left,"事项信息","tag"),(self.right,"时间与重复","calendar")]:
            row=tk.Frame(box,bg=s.paper)
            row.pack(fill="x",pady=(p(3),p(14)))
            s.label(row,image=s.icon(icon,28)).pack(side="left",padx=(0,p(9)))
            s.label(row,caption,22,s.green,True).pack(side="left")
        self.build_info()
        self.build_times()
        self.form.bind("<Configure>",self.layout)
        self.canvas.bind("<Configure>",self.layout)

    def row(self,box,title,muted=False,key=None):
        s,p=self.s,self.px
        group=tk.Frame(box,bg=s.paper)
        group.pack(fill="x",pady=(0,self.gap))
        line=tk.Frame(group,bg=s.paper,height=self.row_h)
        line.pack(fill="x")
        line.pack_propagate(False)
        label=s.label(line,title,16 if muted else 17,s.secondary if muted else s.ink)
        label.place(x=0,y=0,height=self.row_h,width=p(92))
        area=tk.Frame(line,bg=s.paper)
        area.pack(side="right",padx=(p(97),0),fill="both",expand=True)
        area.caption=label
        area.group=group
        area.line=line
        if key:self.error_slot(group,key)
        return area

    def error_slot(self,group,key):
        self.errors[key]=self.s.label(group,size=14,color=self.s.error)

    def build_info(self):
        s,p,box=self.s,self.px,self.left
        row=self.row(box,"分类")
        self.color_button=s.button(row,"色标",lambda:pickers.colors(self))
        self.color_button.pack(side="right",fill="y",ipadx=p(38),padx=(p(10),0))
        self.kind_combo=s.combo(row,self.kind_var,list(self.kinds))
        self.kind_combo.pack(fill="both",expand=True)
        for name,field,labels in [("重要程度","importance",("重要","一般")),("紧急程度","urgency",("紧急","不紧急"))]:
            row=self.row(box,name)
            ctl=self.api.ScoreControl(self.form,choices=getattr(core,field.upper()+"_CHOICES"),
                        label_for=getattr(core,field+"_label"),value_for_choice=getattr(core,field.upper()+"_TEXT_VALUES"))
            setattr(self,field+"_control",ctl)
            setattr(self,field+"_var",ctl.value_var)
            pick=tk.IntVar(self)
            def sync(*args,c=ctl,v=pick):
                v.set(int(c.get()>=50))
            ctl.value_var.trace_add("write",sync)
            def select(c=ctl,v=pick,f=field):
                c.on_manual()
                c.set_value(((25,75) if f=="importance" else (12,65))[v.get()])
            bar=s.segments(row,pick,[(labels[0],1),(labels[1],0)],select)
            bar.pack(fill="both",expand=True)
            sync()
        row=self.row(box,"判断方式")
        self.info_btn=s.button(row.line,"",None,"subtle","info")
        self.info_btn.place(x=p(68),width=p(28),y=p(5),height=p(32))
        self.help=pickers.Tooltip(self,self.info_btn,"如何判断紧急程度",rules.explanation())
        s.segments(row,self.mode,[("自动判断","auto"),("手动设置","manual")]).pack(fill="both",expand=True)
        s.label(box,size=15,color=s.green,textvariable=self.reason).pack(anchor="w",padx=(p(98),0),pady=(0,self.gap))
        row=self.row(box,"来源",True)
        row.columnconfigure(0,weight=1,uniform="extra")
        row.columnconfigure(2,weight=1,uniform="extra")
        row.rowconfigure(0,weight=1)
        self.source_entry=ui.Field(row,s,self.source_var,"选填")
        self.source_entry.grid(row=0,column=0,sticky="nsew")
        s.label(row,"地点",16,s.secondary).grid(row=0,column=1,padx=p(13))
        self.location_entry=ui.Field(row,s,self.location_var,"选填")
        self.location_entry.grid(row=0,column=2,sticky="nsew")
        s.label(box,"备注",16,s.secondary).pack(anchor="w",pady=(0,p(7)))
        note=ui.Field(box,s,hint="补充说明或备忘……",multiline=True)
        note.configure(height=p(84))
        note.pack(fill="both",expand=True,pady=(0,p(3)))
        self.notes_text=note.widget

    def field(self,box,var,label,clock=False):
        open_panel=(lambda:choose_time(self,var)) if clock else (lambda:choose_date(self,target=var))
        f=ui.Field(box,self.s,var,"时:分" if clock else "选择日期",icon="clock" if clock else "calendar",open_panel=open_panel)
        self.fields[str(var)]=f
        self.field_names[str(var)]=label
        if not clock:
            def activate(e):
                self.target(var)
                f.previous_date=var.get()
            def finish(e):
                # Only clear dependants after leaving the field, never mid-replacement.
                if getattr(f,"previous_date","") and not var.get().strip() and self.ready:
                    self.clear_date(var)
            f.widget.bind("<FocusIn>",activate,add="+")
            f.widget.bind("<FocusOut>",finish,add="+")
        else:
            f.widget.bind("<FocusIn>",lambda e:self.target(self.span_start_var if var==self.start_time else self.due_date_var),add="+")
        return f

    def pair(self,box,caption,dv,tv,key):
        area=self.row(box,caption,key=key)
        area.columnconfigure(0,weight=60,uniform="pair")
        area.columnconfigure(1,weight=40,uniform="pair")
        area.rowconfigure(0,weight=1)
        self.field(area,dv,caption+"日期").grid(row=0,column=0,sticky="nsew",padx=(0,self.px(10)))
        self.field(area,tv,caption+"时间",True).grid(row=0,column=1,sticky="nsew")
        return area

    def build_times(self):
        s,p,box=self.s,self.px,self.right
        self.timing=tk.Frame(box,bg=s.paper)
        self.timing.pack(fill="x")
        self.start=self.pair(self.timing,"开始",self.span_start_var,self.start_time,"start")
        self.end=self.pair(self.timing,"结束",self.due_date_var,self.due_time_var,"end")
        self.legacy=self.row(self.timing,"日历显示至",True,"range")
        self.field(self.legacy,self.span_end_var,"日历显示末日").pack(fill="both",expand=True)
        self.legacy.group.pack_forget()
        self.fast=self.row(self.timing,"结束日期",True)
        self.fast.caption.configure(textvariable=self.quick_target)
        for name in ("今天","明天","后天","下周","清空"):
            cmd=lambda n=name:self.shortcut(n)
            s.button(self.fast,name,cmd,"small").pack(side="left",fill="both",expand=True,padx=2,pady=2)
        self.target(self.due_date_var)
        self.repeat_row=row=self.row(box,"重复" if not self.task or self.is_rule else "修改范围",key="repeat")
        if self.task and not self.is_rule:
            s.label(row,"仅本次执行" if self.instance else "仅此事项",17,s.green).pack(side="left")
            if self.instance:
                s.button(row,"编辑系列",lambda:series(self),"plain").pack(side="right",fill="y",ipadx=p(48))
        else:
            items=([] if self.is_rule else ["不重复"])+list(rec.LABELS.values())
            s.segments(row,self.repeat,items).pack(fill="both",expand=True)
        self.pattern=tk.Frame(box,bg=s.paper)
        self.week_line=s.segments(self.pattern,self.week,list("一二三四五六日"),week=True)
        self.month_line=tk.Frame(self.pattern,bg=s.paper,height=self.row_h)
        self.month_line.pack_propagate(False)
        self.month_select=s.combo(self.month_line,self.month_num,list(range(1,13)))
        self.month_label=s.label(self.month_line,"月")
        self.day_select=s.combo(self.month_line,self.day_num,list(range(1,32)))
        self.day_select.pack(side="left",fill="both",expand=True)
        s.label(self.month_line,"日").pack(side="left",padx=p(8))
        self.error_slot(self.pattern,"pattern")
        self.repeat_end=self.row(box,"结束时刻",True,"rule_time")
        self.field(self.repeat_end,self.finish_time,"执行结束时间",True).pack(side="left",expand=True,fill="both")
        s.label(self.repeat_end,"可选，较早时刻为次日",15,s.secondary).pack(side="left",padx=p(10))
        self.limit=self.row(box,"重复至",key="limit")
        self.forever_select=s.combo(self.limit,self.forever,["长期重复","指定日期结束"])
        self.forever_select.pack(side="left",fill="both",expand=True)
        self.end_field=self.field(self.limit,self.until,"重复截止日期")
        self.reminder_row=self.row(box,"提醒",key="reminder")
        self.reminder=s.combo(self.reminder_row,self.remind_var,core.REMIND_OPTIONS)
        self.reminder.pack(fill="both",expand=True)
        row=self.row(box,"预计耗时",True,"minutes")
        s.label(row,"分钟",16,s.secondary).pack(side="right",padx=(p(12),p(3)))
        self.duration=s.combo(row,self.minutes,["",15,30,60,120,240,480],True)
        self.duration.pack(fill="both",expand=True)
        self.hint_label=s.label(box,size=15,color=s.secondary,textvariable=self.hint,justify="left")
        self.hint_label.pack(anchor="w",pady=p(3))

    def fill(self,t,context,category,quadrant,period):
        self.title_var.set(t.get("title",""))
        self.kind_var.set(t.get("kind",category if category in self.kinds else "未分类"))
        self.status_var.set(t.get("status","待办").replace("待办","待处理") if self.task else "待处理")
        self.source_var.set(t.get("source",""))
        self.location_var.set(t.get("location",""))
        self.notes_text.insert("1.0",t.get("notes",""))
        self.span_color_var.set(t.get("span_color") or self.default_color)
        self.remind_var.set(t.get("remind_option","不提醒"))
        self.minutes.set(t.get("minutes") or "")
        self.mode.set(t.get("urgency_mode","auto"))
        self.importance_control.set_value(t.get("importance",25))
        self.urgency_control.set_value(t.get("urgency",12))
        if quadrant is not None:
            self.importance_control.set_value(75 if quadrant<2 else 25)
            self.mode.set("manual")
            self.urgency_control.set_value(65 if quadrant%2==0 else 12)
        freq=t.get("repeat_rule") or period
        self.repeat.set(rec.LABELS[freq] if freq else "不重复")
        self.forever.set("指定日期结束" if t.get("rule_until") else "长期重复")
        self.until.set(t.get("rule_until") or "")
        self.month_num.set(t.get("month_no") or date.today().month)
        self.day_num.set(t.get("month_day") or date.today().day)
        for i,v in enumerate(self.week):
            v.set(int(str(i+1) in t.get("weekdays","")))
        if freq:
            self.due_date_var.set(t.get("rule_start") or str(date.today()))
            self.due_time_var.set(t.get("repeat_time") or "")
            self.finish_time.set(t.get("end_time") or "")
            return
        end,at=core.split_due(t.get("due_at"))
        start=t.get("span_start") or ""
        self.span_start_var.set(start)
        self.start_time.set(t.get("start_time","") if start else "")
        self.due_date_var.set(end or (str(context) if context and not t else ""))
        self.due_time_var.set("" if t.get("day_only") else at)
        shown=t.get("span_end")
        midnight=(end and start and end>start and at=="00:00" and
                  shown==str(date.fromisoformat(end)-timedelta(days=1)))
        if shown and shown!=(end or start) and not midnight:
            if not end:
                # Old all-day ranges have no explicit deadline.
                self.due_date_var.set(shown)
            else:
                self.span_end_var.set(shown)

    def center(self):
        l,t,r,b=self.bounds
        p=self.px
        width=min(r-l-24,p(1120))
        frame_height=self.surface.winfo_reqheight()-self.canvas.winfo_reqheight()
        height=min(b-t-28,max(p(742),self.form.winfo_reqheight()+frame_height+p(5)))
        self.minsize(min(width,p(945)),min(height,p(426)))
        x=max(l+8,min(r-width-8,self.app.winfo_rootx()+(self.app.winfo_width()-width)//2))
        y=max(t+8,min(b-height-8,self.app.winfo_rooty()+(self.app.winfo_height()-height)//2))
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.update_idletasks()
        self.layout()

    def layout(self,e=None):
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        if min(w,h)<10:return
        req=self.form.winfo_reqheight()
        self.canvas.itemconfigure(self.window,width=w,height=max(h,req))
        self.canvas.configure(scrollregion=(0,0,w,max(h,req)))
        if req>h+1:
            if not self.scroll.winfo_manager():self.scroll.pack(side="right",fill="y")
        elif self.scroll.winfo_manager():
            self.scroll.pack_forget()
            self.canvas.yview_moveto(0)

    def scroll_body(self,e):
        if self.popup and self.popup.modal:return "break"
        if self.scroll.winfo_manager():self.canvas.yview_scroll(-1 if e.delta>0 else 1,"units")
        return "break"

    def follow_focus(self,e):
        if e.widget==self.info_btn:return
        if str(e.widget).startswith(str(self.form)+".") and self.scroll.winfo_manager():
            dy=e.widget.winfo_rooty()-self.canvas.winfo_rooty()
            lower=dy+e.widget.winfo_height()-self.canvas.winfo_height()
            if dy<0 or lower>0:
                pos=self.canvas.canvasy(0)+(dy-5 if dy<0 else lower+5)
                self.canvas.yview_moveto(max(0,pos)/max(1,self.form.winfo_height()))

    def target(self,var):
        self.active_date=var
        self.quick_target.set("起始日期" if self.repeat.get() not in ("","不重复") else
                               "开始日期" if var==self.span_start_var else
                               "显示末日" if var==self.span_end_var else "结束日期")

    def shortcut(self,name):
        if name=="清空":
            self.clear_date(self.active_date)
        else:
            self.active_date.set(str(pickers.quick(name)))

    def clean_alarm(self):
        if not self.due_time_var.get() and (self.repeat.get()!="不重复" or not self.start_time.get()):
            self.remind_var.set("不提醒")

    def clear_date(self,var):
        if var==self.span_start_var:
            self.start_time.set("")
            self.span_end_var.set("")
            self.legacy.group.pack_forget()
        elif var==self.due_date_var:
            self.due_time_var.set("")
            self.finish_time.set("")
        var.set("")
        self.clean_alarm()

    def _clear_date(self):
        self.clear_date(self.due_date_var)

    def color(self):
        color=self.span_color_var.get()
        if color and color!=self.default_color:return color
        return self.kinds.get(self.kind_var.get(),{}).get("color",self.s.green)

    def render_pattern(self,animate=False):
        freq=self.repeat.get()
        active=freq!="不重复"
        for item in (self.pattern,self.limit.group,self.repeat_end.group,self.month_line,
                     self.month_label,self.month_select,self.week_line,self.end_field,self.legacy.group):
            item.pack_forget()
        if active:
            self.start.group.pack_forget()
            self.end.caption.configure(text="起始")
            self.field_names[str(self.due_date_var)]="起始日期"
            self.field_names[str(self.due_time_var)]="执行时间"
            def before(widget):
                widget.pack(fill="x",before=self.reminder_row.group,pady=(0,self.gap))
            if freq!="每天":
                before(self.pattern)
                if freq=="每周":
                    self.week_line.pack(fill="x")
                else:
                    self.month_line.pack(fill="x")
                    if freq=="每年":
                        self.month_select.pack(side="left",fill="both",expand=True,before=self.day_select)
                        self.month_label.pack(side="left",padx=self.px(8),before=self.day_select)
            before(self.repeat_end.group)
            before(self.limit.group)
            if self.forever.get()!="长期重复":
                self.end_field.pack(side="left",fill="both",expand=True,padx=(self.px(10),0))
        else:
            if not self.start.group.winfo_manager():
                self.start.group.pack(fill="x",before=self.end.group,pady=(0,self.gap))
            self.end.caption.configure(text="结束")
            self.field_names[str(self.due_date_var)]="结束日期"
            self.field_names[str(self.due_time_var)]="结束时间"
            if self.span_end_var.get():
                self.legacy.group.pack(fill="x",before=self.fast.group,pady=(0,self.gap))
        self.target(self.due_date_var)
        # Reveal the new rows in place. Restore natural height for inline errors.
        reveal=self.repeat_end.group if active else self.start.group
        for row in (self.start.group,self.repeat_end.group):
            row.pack_propagate(True)
        if animate and self.winfo_ismapped() and design.motion_allowed():
            reveal.pack_propagate(False)
            def unfold(v):
                reveal.configure(height=max(1,round(self.row_h*v)))
            flow.animate(self,"rule","form_change",unfold,lambda:reveal.pack_propagate(True))

    def changed(self,*args):
        if not self.ready:return
        name=args[0]
        if name==str(self.repeat):
            new=self.repeat.get()
            if (new=="不重复")!=(self.last_repeat=="不重复"):
                self.ready=False
                was_single=self.last_repeat=="不重复"
                self.saved_times[was_single]=(self.due_date_var.get(),self.due_time_var.get())
                default=(self.span_start_var.get() or self.due_date_var.get() or str(date.today()),
                         self.start_time.get() or self.due_time_var.get()) if was_single else ("","")
                if was_single and False not in self.saved_times and self.start_time.get():
                    self.finish_time.set(self.due_time_var.get())
                day,time=self.saved_times.get(not was_single,default)
                self.due_date_var.set(day)
                self.due_time_var.set(time)
                self.ready=True
            self.last_repeat=new
        if name in (str(self.repeat),str(self.forever)):self.render_pattern(name==str(self.repeat))
        self.refresh()

    def values(self):
        return {name:getattr(self,name).get().strip() for name in self.inputs}

    def check(self):
        fields=self.values()
        mins=fields["minutes"]
        if mins and (not mins.isdecimal() or len(mins)>7):
            raise rules.Invalid("minutes","请输入非负整数分钟，最多七位")
        if self.repeat.get()=="不重复":
            schedule,text,due=rules.ordinary(fields,self.task)
            old=self.task
            if old and fields["span_start_var"] and old.get("span_end") and not old["due_at"] and fields["due_date_var"]==old["span_end"] and not fields["due_time_var"]:
                schedule.update(due_at=None,day_only=0)
                due=None
            if self.instance and not schedule["span_start"] and not self.task["span_start"]:
                # A single-time occurrence stores the execution clock in two columns.
                schedule["start_time"]=due[11:] if due and not schedule["day_only"] else ""
            return schedule,text,due
        return rules.repeating(fields,"".join(str(i+1) for i,v in enumerate(self.week) if v.get()))

    def refresh(self):
        s=self.s
        self.color_button.configure(image=s.icon("dot",20,self.color()),compound="left")
        self.issue=None
        for error in self.errors.values():
            if error.winfo_manager():error.pack_forget()
        try:
            schedule,summary,self.deadline=self.check()
        except rules.Invalid as ex:
            self.issue=ex
            key="end" if ex.field=="rule" else ex.field
            label=self.errors[key]
            label.configure(text=str(ex))
            label.pack(fill="x",padx=(self.px(97),0),pady=(self.px(3),0))
            summary="请检查已填写的信息"
            self.deadline=None
        self.create.configure(state="normal" if self.title_var.get().strip() and not self.issue else "disabled")
        self.summary.set(summary)
        if self.repeat.get()!="不重复":
            self.hint.set(summary if not self.issue else "")
            self.hint_label.pack_forget()
        elif self.span_end_var.get():
            self.hint.set("日历显示至指定末日，结束时间用于截止判断。")
        elif self.remind_var.get()!="不提醒":
            self.hint.set("提醒以开始时刻为准，未填开始时刻时按结束时刻计算。")
        else:
            self.hint.set("时间可留空。跨日安排只需填写开始和结束日期。")
        if self.repeat.get()=="不重复" and not self.hint_label.winfo_manager():self.hint_label.pack(anchor="w",pady=s.px(3))
        self.update_reason()
        if not self._layout_job:self._layout_job=self.after_idle(self.reflow)

    def reflow(self):
        self._layout_job=None
        self.layout()

    def update_reason(self,*args):
        if not self.ready or getattr(self,"previewing",False):return
        if self.mode.get()=="manual":
            self.reason.set(("紧急" if self.urgency_control.get()>=50 else "不紧急")+" · 已锁定，不随时间改变")
        elif self.issue:
            self.reason.set("补充有效信息后自动判断")
        else:
            self.previewing=True
            val,why=rules.automatic(self.deadline,int(self.minutes.get().strip() or 0),not self.task)
            self.urgency_control.set_value(val)
            self.reason.set(why)
            self.previewing=False

    def tick(self):
        self.refresh()
        self._preview_job=self.after(30000,self.tick)

    def cleanup(self,e):
        if e.widget is self:
            self.ready=False
            self.after_cancel(self._preview_job)
            if self._layout_job:self.after_cancel(self._layout_job)

    def submit(self,event):
        if (self.popup and self.popup.modal) or windows_input.confirming(event.widget):return "break"
        if isinstance(event.widget,ttk.Combobox):return "break"
        self._save()
        return "break"

    def _save(self):
        if self.saving or getattr(self,"_exiting",False):return
        self.refresh()
        if self.issue or not self.title_var.get().strip():return
        self.saving=True
        try:
            self.persist()
        except Exception as ex:
            self.saving=False
            return messagebox.showerror("保存失败",str(ex),parent=self)
        self.result=True
        self.app.notice("已保存修改" if self.task else "已创建事项")
        self.destroy()

    def persist(self):
        c=self.app.conn
        f=self.values()
        schedule,_,_=self.check()
        data=dict(title=f["title_var"],kind=f["kind_var"],status=f["status_var"].replace("待处理","待办"),
                  source=f["source_var"],location=f["location_var"],remind_option=f["remind_var"],
                  importance=self.importance_control.get(),urgency=self.urgency_control.get(),
                  urgency_mode=f["mode"],minutes=f["minutes"],notes=self.notes_text.get("1.0","end-1c"),
                  span_color=f["span_color_var"],**schedule)
        if self.task and self.read_input()==self.initial_input:return
        if f["repeat"]!="不重复":
            if self.is_rule:rec.edit(c,self.task["id"],data)
            else:rec.create(c,data)
            return
        if self.task:
            if self.instance and data["due_at"]!=self.task["due_at"]:
                data["original_plan"]=self.task["original_plan"] or rec.plan(self.task)
            core.update_task(c,rec.resolve(c,self.task),data)
        else:
            core.create_task(c,data)

    def history(self):
        design.history(self,self.task,core.status_history(self.app.conn,self.task["id"]),self.s.paper,self.s.green)

    def remove(self):
        import actions
        if actions.delete(self.app,self.task,self):
            self.destroy()
            self.app.refresh_current()

    def escape(self,e=None):
        if self.help.tip:return self.help.close()
        if self.popup:return self.popup.dismiss()
        return self._cancel()

    def _cancel(self):
        return self.cancel_edit()
