"""Local-date picker, independent time wheels and field help. All values are live."""
import calendar
from datetime import date,datetime,timedelta
import tkinter as tk
from tkinter import ttk
import form_rules as rules
import form_widgets as ui
import flow, recurrence


def adjust(field,n):
    entry=field.widget
    caret=entry.index(tk.SEL_FIRST) if entry.selection_present() else entry.index(tk.INSERT)
    raw=field.var.get()
    try:
        if field.symbol=="clock":
            stamp=recurrence.clock(raw)
            hh,mm=map(int,stamp.split(":")) if stamp else (0,0)
            pos=0 if caret<=2 else 3
            if pos==0:hh=(hh+n)%24
            else:mm=(mm+n)%60
            result=f"{hh:02}:{mm:02}"
            stop=pos+2
        else:
            part="year" if caret<=4 else "month" if caret<=7 else "day"
            if not raw:part="day"
            pos,stop={"year":(0,4),"month":(5,7),"day":(8,10)}[part]
            base=date.fromisoformat(rules.day(raw)) if raw else date.today()
            result=str(rules.shift_date(base,part,n))
        field.var.set(result)
        entry.selection_range(pos,stop)
        entry.icursor(stop)
    except ValueError:
        return


def quick(label):
    now=date.today()
    return now+timedelta(days={"今天":0,"明天":1,"后天":2,"下周":7-now.weekday()}[label])


def _popup(d,target,label):
    s=getattr(d,"s",None) or ui.theme(d)
    if getattr(d,"popup",None):d.popup.dismiss(instant=True)
    field=getattr(d,"fields",{}).get(str(target))
    p=ui.Float(d,s,field)
    box=tk.Frame(p.body,bg=s.paper)
    box.pack(padx=s.px(17),pady=s.px(13))
    p.content=box
    head=tk.Frame(box,bg=s.paper)
    head.pack(fill="x",pady=(0,s.px(8)))
    s.label(head,label,19,s.green,True).pack(side="left")
    s.button(head,"",p.dismiss,"subtle","close").pack(side="right",ipadx=s.px(6))
    return p


def choose_date(d,app=None,target=None,on_choose=None):
    target=target or d.due_date_var
    name=getattr(d,"field_names",{}).get(str(target),"安排日期" if on_choose else "结束日期")
    p=_popup(d,target,name)
    s,box=p.s,p.content
    try:base=date.fromisoformat(rules.day(target.get()))
    except ValueError:base=date.today()
    p.current=base
    def finish(v):
        if on_choose:
            p.dismiss(instant=True)
            if v:on_choose(v)
            return
        if v:target.set(str(v))
        else:d.clear_date(target)
        p.dismiss()
    line=tk.Frame(box,bg=s.paper)
    line.pack(fill="x")
    def change(part,step):
        p.current=rules.shift_date(p.current,part,step)
        draw()
        return "break"
    s.button(line,"",lambda:change("month",-1),"plain","left").pack(side="left",ipadx=s.px(7))
    year,month=(tk.StringVar(p) for _ in range(2))
    for var,part,values,width in [(year,"year",range(1900,9999),7),(month,"month",range(1,13),4)]:
        c=s.combo(line,var,list(values),True)
        c.configure(width=width,justify="center")
        c.pack(side="left",padx=s.px(4),ipady=s.px(3))
        s.label(line,"年" if part=="year" else "月",16).pack(side="left",padx=(0,s.px(4)))
        c.bind("<MouseWheel>",lambda e,k=part:change(k,1 if e.delta>0 else -1))
        c.bind("<<ComboboxSelected>>",lambda e:apply_month())
        c.bind("<Return>",lambda e:apply_month())
        c.bind("<Up>",lambda e,k=part:change(k,1))
        c.bind("<Down>",lambda e,k=part:change(k,-1))
    s.button(line,"",lambda:change("month",1),"plain","right").pack(side="right",ipadx=s.px(7))
    grid=tk.Frame(box,bg=s.paper)
    grid.pack(fill="x",pady=s.px(8))
    def apply_month():
        try:
            y,m=int(year.get()),int(month.get())
            if 1900<=y<=9998 and 1<=m<=12:
                p.current=date(y,m,min(p.current.day,calendar.monthrange(y,m)[1]))
        except ValueError:pass
        draw()
        return "break"
    cells=[]
    for col,weekday in enumerate("一二三四五六日"):
        grid.columnconfigure(col,weight=1,uniform="days")
        s.label(grid,weekday,15,s.secondary).grid(row=0,column=col,pady=s.px(4))
    for i in range(42):
        b=s.button(grid,"",None,"subtle")
        grid.rowconfigure(i//7+1,minsize=s.px(35))
        b.grid(row=i//7+1,column=i%7,sticky="nsew",padx=1,pady=1)
        cells.append(b)
    def draw():
        v=p.current
        year.set(str(v.year))
        month.set(str(v.month))
        first,count=calendar.monthrange(v.year,v.month)
        for i,b in enumerate(cells):
            n=i-first+1
            if 1<=n<=count:
                selected=v.replace(day=n)
                key="prime" if selected==v else "plain" if selected==date.today() else "subtle"
                b.configure(text=str(n),style=s.prefix+key+".TButton",command=lambda v=selected:finish(v))
                b.grid()
            else:b.grid_remove()
    draw()
    buttons=tk.Frame(box,bg=s.paper)
    buttons.pack(fill="x")
    for name in ("今天","明天","后天","下周","清空"):
        b=s.button(buttons,name,lambda n=name:finish(None if n=="清空" else quick(n)),"small")
        b.pack(side="left",fill="x",expand=True,padx=1,ipady=s.px(3))
    p.bind("<MouseWheel>",lambda e:change("day",1 if e.delta>0 else -1))
    for key,n in [("Left",-1),("Right",1),("Up",-7),("Down",7)]:
        p.bind("<"+key+">",lambda e,v=n:change("day",v))
    p.bind("<Return>",lambda e:finish(p.current) if e.widget==p else None)
    p.change=change
    return p.show()


def choose_time(d,target):
    p=_popup(d,target,d.field_names[str(target)])
    s,box=p.s,p.content
    try:value=recurrence.clock(target.get())
    except ValueError:value=""
    p.values=list(map(int,value.split(":"))) if value else [datetime.now().hour,0]
    frame=tk.Frame(box,bg=s.paper)
    frame.pack()
    p.wheels=[]
    row=s.px(40)
    width=s.px(120)
    def change(col,steps):
        p.values[col]=(p.values[col]+steps)%(24,60)[col]
        draw()
        return "break"
    def accept(clear=False):
        target.set("" if clear else "%02d:%02d"%tuple(p.values))
        if clear:d.clean_alarm()
        p.dismiss()
        return "break"
    def draw(*args):
        for col,w in enumerate(p.wheels):
            w.delete("all")
            w.create_rectangle(0,2*row,width,3*row,fill=s.soft,outline="")
            for j in range(-2,3):
                text=f"{(p.values[col]+j)%(24,60)[col]:02}"
                ink=s.green if not j else s.secondary if abs(j)==1 else "#9a9f94"
                w.create_text(width/2,(j+2.5)*row,text=text,font=s.font(24 if not j else 18,j==0),fill=ink)
            if p.focus_get()==w:
                w.create_line(9,3*row-1,width-9,3*row-1,fill=s.green,width=2)
    def click(e,i):
        p.wheels[i].focus_set()
        change(i,e.y//row-2)
    for i,name in enumerate(("小时","分钟")):
        s.label(frame,name,15,s.secondary).grid(row=0,column=i*2,pady=s.px(3))
        w=tk.Canvas(frame,width=width,height=row*5,highlightthickness=0,bg=s.paper,bd=0,cursor="hand2",takefocus=True)
        w.grid(row=1,column=i*2)
        p.wheels.append(w)
        w.bind("<MouseWheel>",lambda e,col=i:change(col,-1 if e.delta>0 else 1))
        w.bind("<Button-1>",lambda e,col=i:click(e,col))
        w.bind("<Up>",lambda e,col=i:change(col,-1))
        w.bind("<Down>",lambda e,col=i:change(col,1))
        w.bind("<Left>",lambda e:p.wheels[0].focus_set())
        w.bind("<Right>",lambda e:p.wheels[1].focus_set())
        w.bind("<Return>",lambda e:accept())
        w.bind("<FocusIn>",draw)
        w.bind("<FocusOut>",draw)
    s.label(frame,":",22,s.green,True).grid(row=1,column=1,padx=s.px(6))
    foot=tk.Frame(box,bg=s.paper)
    foot.pack(fill="x",pady=(s.px(12),0))
    for name,clear in [("清空",True),("确定",False)]:
        s.button(foot,name,lambda clear=clear:accept(clear),"plain" if clear else "prime").pack(
            side="left",fill="x",expand=True,padx=s.px(4),ipady=s.px(5))
    draw()
    p.show()
    p.wheels[0].focus_set()
    return p


def colors(d):
    import center
    from tkinter import colorchooser
    var=d.span_color_var
    s=d.s
    p=ui.Float(d,s,d.color_button)
    box=tk.Frame(p.body,bg=s.paper)
    box.pack(padx=14,pady=12)
    def set_color(color):
        if color:var.set(color)
        p.dismiss()
    s.label(box,"日历色标",18,s.green,True).pack(anchor="w")
    s.label(box,"指定色标优先，取消后跟随分类。",15,s.secondary).pack(pady=6)
    row=tk.Frame(box,bg=s.paper)
    row.pack(fill="x",pady=7)
    for color in center.COLORS:
        btn=s.button(row,"",lambda c=color:set_color(c),"subtle")
        btn.configure(image=s.icon("dot",29,color))
        btn.pack(side="left",fill="x",expand=True,ipadx=5)
    def custom():
        _,color=colorchooser.askcolor(parent=p,color=d.color(),title="自定义日历色标")
        set_color(color)
    s.button(box,"跟随分类",lambda:set_color(d.default_color),"small").pack(side="left",expand=True,fill="x",ipady=4)
    s.button(box,"自定义",custom,"small").pack(side="right",expand=True,fill="x",ipady=4)
    return p.show()


class Tooltip:
    def __init__(self,d,anchor,title,text):
        self.d,self.anchor,self.title,self.text=d,anchor,title,text
        self.job=None
        self.tip=None
        anchor.configure(command=self.pin)
        anchor.bind("<Enter>",lambda e:self.delay())
        anchor.bind("<Leave>",lambda e:self.hide_if_free())
        anchor.bind("<FocusIn>",lambda e:self.show())
        anchor.bind("<FocusOut>",lambda e:self.close())
        anchor.bind("<Return>",lambda e:self.pin())
        anchor.bind("<Escape>",lambda e:self.close() if self.tip else None)

    def pin(self):
        self.anchor.focus_set()
        self.show()

    def delay(self):
        self.cancel()
        self.job=self.d.after(260,self.show)

    def cancel(self):
        if self.job:
            self.d.after_cancel(self.job)
            self.job=None

    def show(self):
        self.cancel()
        if self.tip or getattr(self.d,"popup",None):return
        s=self.d.s
        p=self.tip=ui.Float(self.d,s,self.anchor,False,"tip")
        p.configure(bg="#c9c9b8")
        s.label(p.body,self.title,18,s.green,True).pack(anchor="w",padx=s.px(17),pady=(s.px(14),s.px(5)))
        s.label(p.body,self.text,16,wraplength=s.px(416),justify="left").pack(padx=s.px(17),pady=(2,s.px(15)))
        p.show()

    def hide_if_free(self):
        if self.anchor.focus_get()!=self.anchor:self.close()

    def close(self):
        self.cancel()
        if self.tip:
            self.tip.dismiss()
            self.tip=None
        return "break"
