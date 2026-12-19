"""Responsive paper views. Coordinates are desk units, scaled at the canvas boundary."""
from datetime import date,timedelta
import tkinter as tk
from tkinter import ttk
import core,priority,desk_art as art
from desk_art import INK,GREEN,SAGE,CREAM,MUTED,RULE
import notes

VIEWS={"month","all","todos","theme","board","memo","preferences","categories","cycles"}
Q=["重要且紧急","重要且不紧急","一般且紧急","一般且不紧急"]
def quadrant(t):
    return 2*int(t["importance"]<50)+int(t["urgency"]<50)

class Page:
    def __init__(self,d):
        self.d,self.a,self.c=d,d.app,d.app.conn
        self.s=d.g.s
        self.w,self.h=d.g.w/self.s,d.g.h/self.s
        self.zones=[]
        self.targets=[]
        self.handles={}
        self.drag=None
        self.offsets=d.scrolls
        self.k=d.app.current_view

    def render(self):
        if self.k=="board":self.board()
        elif self.k=="memo":notes.wall(self)
        elif self.k in ("all","todos"):
            from all_items import Library
            self.control(Library(self),70,165,self.w-140,self.h-230)
        else:
            import center
            center.show(self)

    def box(self,x,y,w,h):
        return tuple(n*self.s for n in (x,y,x+w,y+h))

    def text(self,x,y,value,size=25,color=INK,b=False,limit=None,anchor="w",hand=False):
        return self.d.text(x*self.s,y*self.s,value,max(size,13/self.s),color,"bold" if b else "normal",anchor,limit*self.s if limit else None,hand)

    def rect(self,x,y,w,h,fill,r=12,edge=""):
        return self.d.rounded(self.box(x,y,w,h),r*self.s,fill,edge)

    def line(self,x,y,u,v):
        self.d.create_line(x*self.s,y*self.s,u*self.s,v*self.s,fill=RULE)

    def hit(self,x,y,w,h,fn,label,handle=None):
        if handle:self.handles[len(self.d.regions)]=handle
        self.d.button(self.box(x,y,w,h),fn,label)

    def switch(self,x,y,w,h,on):
        color="#78994f" if on else "#b9bab4"
        self.d.create_rectangle(*self.box(x+h/2,y-h/2,w-h,h),fill=color,outline="")
        for left in (x,x+w-h):
            self.d.create_oval(*self.box(left,y-h/2,h,h),fill=color,outline="")
        self.d.create_oval(*self.box(x+(w-h if on else 0)+3,y-h/2+3,h-6,h-6),fill=CREAM,outline="")

    def button(self,x,y,w,title,fn,primary=False,h=52,color=GREEN):
        if primary:self.rect(x,y+4,w,h,"#d6c8ae",36)
        self.rect(x,y,w,h,color if primary else CREAM,36,color)
        text=self.text(x+w/2,y+h/2,title,23,"white" if primary else color,True,w-8,"center")
        self.hit(x,y,w,h,fn,title)
        return text

    def control(self,widget,x,y,w,h):
        self.d.widgets.append(widget)
        self.d.create_window(x*self.s,y*self.s,anchor="nw",width=w*self.s,height=h*self.s,window=widget)
        return widget

    def combo(self,x,y,w,options,value,change):
        import center, wood_ui
        palette=notes.COLORS if "全部颜色" in options else (
            {k:v["color"] for k,v in center.registry(self.c).items()} if "全部分类" in options else {})
        box=wood_ui.Choice(self.d,values=options,palette=palette,state="readonly",
                           font=(self.d.family,-max(14,min(21,round(21*self.s)))))
        box.set(value)
        box.bind("<<ComboboxSelected>>",lambda e:change(box.get()))
        self.control(box,x,y,w,49)

    def header(self,title,fn,label="＋ 新建事项"):
        self.text(78,195,title,43,b=True)
        self.button(self.w-302,166,222,label,fn,True,59)

    def window(self,name,data,capacity,x,y,w,h):
        key=(self.k,name)
        top=max(0,len(data)-capacity)
        start=self.offsets[key]=min(self.offsets.get(key,0),top)
        if top:
            self.zones.append((self.box(x,y,w,h),key,top))
            self.rect(x+w-7,y+start*h/len(data),4,h*capacity/len(data),"#a8ac94",3)
        return data[start:start+capacity]

    def scroll(self,e):
        for (x,y,u,v),key,top in self.zones:
            if x<=e.x<=u and y<=e.y<=v:
                self.offsets[key]=max(0,min(top,self.offsets[key]+(-1 if e.delta>0 else 1)))
                self.d.draw()
                break

    def board(self):
        self.header("规划",lambda:self.create(None))
        d=self.d
        def choose(value):
            d.kind=value
            d.draw()
        labels={"auto":"自动排序","due":"截止在前","important":"重要在前","manual":"手动排序"}
        self.order=core.get_setting(self.c,"quadrant_sort","auto")
        def sort(label):
            key=next(k for k,v in labels.items() if v==label)
            core.set_setting(self.c,"quadrant_sort",key)
            d.draw()
        def flip(name):
            setattr(d,name,not getattr(d,name))
            core.set_setting(self.c,"board."+name,str(int(getattr(d,name))))
            d.draw()
        self.combo(248,170,188,["全部分类"]+core.KINDS,d.kind,choose)
        self.combo(460,170,180,list(labels.values()),labels.get(self.order,"自动排序"),sort)
        self.button(664,168,184,"列表视图" if d.coordinate else "坐标视图",lambda:flip("coordinate"),d.coordinate)
        self.button(868,168,177,"✓ 显示已完成" if d.show_done else "显示已完成",lambda:flip("show_done"),d.show_done)
        if d.coordinate:
            host=self.control(tk.Frame(d,bg=CREAM),65,253,self.w-130,self.h-322)
            self.a._build_quadrant(host)
            return
        import center
        kinds=center.registry(self.c)
        tasks=board_tasks(d)
        manual=self.order=="manual"
        w,h=(self.w-156)/2,(self.h-332)/2
        for q,title in enumerate(Q):
            x,y=64+q%2*(w+28),250+q//2*(h+24)
            self.targets.append((self.box(x,y,w,h),q))
            fill,fg=[("#fae2da","#87382b"),("#e2ead3","#365522"),("#fbedcd","#805622"),("#dfe8ed","#384e5d")][q]
            self.rect(x,y,w,h,"#fffcfa",23,RULE)
            self.rect(x,y,w,69,fill,22)
            self.d.symbol(("bolt","calendar","clock","cup")[q],(x+53)*self.s,(y+34)*self.s,33,fg)
            self.text(x+92,y+35,title,30,fg,True)
            self.text(x+w-45,y+35,"＋",34,fg,anchor="center")
            self.hit(x+w-87,y,85,68,lambda q=q:self.create(q),"添加")
            rows=[t for t in tasks if quadrant(t)==q]
            count=max(1,int((h-72)//62))
            pitch=(h-74)/count
            if not rows:self.text(x+38,y+110,"暂无事项",22,MUTED)
            visible=self.window(q,rows,count,x,y+70,w,h-73)
            for j,t in enumerate(visible):
                cy=y+70+(j+.5)*pitch
                key=t["id"]
                done=t["status"]=="已完成"
                self.rect(x+32,cy-12,24,24,SAGE if done else "",5,kinds[t["kind"]]["color"])
                if done:self.d.symbol("check",(x+44)*self.s,cy*self.s,23,GREEN)
                self.hit(x+10,cy-pitch/2,65,pitch,lambda t=t:d.toggle(t),"撤销" if done else "完成")
                right=x+w-(158 if manual else 72)
                self.text(x+82,cy,("已完成 · " if done else "")+t["title"],25,MUTED if done else INK,limit=right-x-280)
                due=(t["due_at"] or "")[:10] if t["day_only"] else t["due_at"] or ""
                stamp=due.replace(str(date.today()),"今天").removeprefix(str(date.today().year)+"-")
                self.text(right,cy,stamp,20,"#a34b37" if core.is_overdue(t) else MUTED,limit=189,anchor="e")
                self.hit(x+76,cy-pitch/2,right-x-70,pitch,lambda k=key:self.a.edit_task(k),"编辑",("task",t))
                import actions
                mx=x+w-36
                self.text(mx,cy,"···",23,GREEN,True,anchor="center")
                self.hit(mx-21,cy-24,42,48,lambda t=t:actions.menu(self.a,t),"更多操作")
                d.task_regions.append((self.box(x+10,cy-pitch/2,w-16,pitch),t))
                if manual:
                    i=self.offsets[self.k,q]+j
                    for delta,tag,dx in [(-1,"上移",40),(1,"下移",80)]:
                        if 0<=i+delta<len(rows):
                            self.text(right+dx,cy,"↑" if delta<0 else "↓",25,GREEN,True,anchor="center")
                            def shift(q=q,i=i,rows=rows,delta=delta):
                                reorder(self.c,[r["id"] for r in rows],i,delta)
                                top=self.offsets[self.k,q]
                                self.offsets[self.k,q]=min(i+delta,max(top,i+delta-count+1))
                                d.draw()
                            self.hit(right+dx-19,cy-25,38,50,shift,tag)
                if j+1<len(visible):self.line(x+28,cy+pitch/2,x+w-24,cy+pitch/2)

    def create(self,q):
        from app import TaskDialog
        dlg=TaskDialog(self.a,quadrant=q,category=self.d.kind)
        self.a.wait_window(dlg)
        if dlg.result:self.a.refresh_current()

    def drop(self,handle,e):
        for (x,y,u,v),target in self.targets:
            if x<=e.x<=u and y<=e.y<=v:
                kind,t=handle
                if kind=="note":notes.reorder(self.c,t,target)
                else:
                    q=quadrant(t)
                    if q==target:return
                    imp=t["importance"] if q//2==target//2 else (75 if target<2 else 25)
                    urg=t["urgency"] if q%2==target%2 else (65 if target%2==0 else 12)
                    core.update_priority(self.c,t["id"],imp,urg)
                self.a.refresh_current()
                return

def kind_color(c,kind):
    import center
    return center.registry(c).get(kind,{}).get("color",GREEN)

def board_tasks(d):
    c=d.app.conn
    tasks=core.list_quadrant_tasks(c)
    if d.show_done:
        tasks.extend(dict(t) for t in c.execute("SELECT * FROM active_tasks WHERE repeat_rule='' AND status='已完成'"))
    mode=core.get_setting(c,"quadrant_sort","auto")
    key={"manual":lambda t:(t["sort_rank"] if t["sort_rank"] is not None else 10**9,t["id"]),
         "due":lambda t:(t["due_at"] or "9999",t["id"]),
         "important":lambda t:(-t["importance"],-t["urgency"],t["id"])}.get(mode,priority.order)
    return sorted((t for t in tasks if d.kind in ("全部分类",t["kind"])),key=key)

def reorder(c,ids,i,step):
    # Reorder only the visible slots. Hidden categories retain their relative ranks.
    ids=list(map(int,ids))
    ids.insert(i+step,ids.pop(i))
    slots=set(ids)
    ordered=[r[0] for r in c.execute("SELECT id FROM active_tasks WHERE repeat_rule='' ORDER BY sort_rank IS NULL,sort_rank,id")]
    new=iter(ids)
    with c:
        c.executemany("UPDATE tasks SET sort_rank=? WHERE id=?",enumerate(next(new) if k in slots else k for k in ordered))
        core.set_setting(c,"quadrant_sort","manual")
