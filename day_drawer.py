"""A persistent day panel clipped to its own share of the calendar layout."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
import tkinter as tk
from tkinter import ttk, font
from PIL import ImageTk

import core
import flow
from desk_art import CREAM, GREEN, INK, MUTED, SAGE, icon


# Only offline calendar facts run off the UI thread, never SQLite or Tk.
_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="almanac")
facts = lru_cache(maxsize=64)(core.almanac_for)


class Agenda(tk.Canvas):
    """Variable-height entries. Title text wraps at the viewport width."""
    def __init__(self, panel, parent):
        super().__init__(parent, bg=CREAM, bd=0, highlightthickness=0,
                         width=1, height=1, takefocus=True)
        self.panel = panel
        self.rows = {}
        self.key = None
        self.pixel_height = 0
        self.row_width = 0
        self.bind("<Button-1>", self.click)
        self.bind("<Button-3>",self.click)
        self.bind("<MouseWheel>", self.wheel)
        self.bind("<Motion>", self.hover)
        self.bind("<Up>", lambda e:self.step(-1))
        self.bind("<Down>", lambda e:self.step(1))
        self.bind("<Return>", lambda e:panel.edit_current())
        self.bind("<space>", lambda e:panel.toggle_current())
        self.bind("<Delete>", lambda e:panel.delete_current())
        self.bind("<FocusIn>", lambda e:self.focus_row())
        self.bind("<FocusOut>", lambda e:self.focus_row())

    def selection(self):
        return (str(self.key),) if self.key in self.rows else ()

    def select(self,key):
        self.key = key if key in self.rows else None
        self.panel.selection()
        self.focus_row()

    def focus_row(self):
        self.delete("row_focus")
        if self.key in self.rows:
            y,b,_,_ = self.rows[self.key]
            self.create_rectangle(1,y,self.row_width-1,b,outline="#8fa976",tags="row_focus")
        elif self.focus_get() == self:
            self.create_line(0,1,self.row_width,1,fill=GREEN,tags="row_focus")

    def step(self,delta):
        keys = list(self.rows)
        if keys:
            i = keys.index(self.key) if self.key in self.rows else (-1 if delta>0 else len(keys))
            self.select(keys[max(0,min(len(keys)-1,i+delta))])
            y,b,_,_ = self.rows[self.key]
            top,h = self.canvasy(0),self.winfo_height()
            if y<top or b>top+h:
                self.yview_moveto(max(0,min(y,b-h) if b-y<h else y)/max(1,self.pixel_height))
        return "break"

    def wheel(self,event):
        if event.delta:
            self.yview_scroll(-max(1,event.delta//120) if event.delta>0 else max(1,-event.delta//120),"units")
        return "break"

    def at(self,event):
        y = self.canvasy(event.y)
        return next((k for k,(top,b,_,_) in self.rows.items() if top<=y<b),None)

    def hover(self,event):
        self.configure(cursor="hand2" if self.at(event) else "")

    def click(self,event):
        key = self.at(event)
        if key is None:
            return
        self.focus_set()
        self.select(key)
        _,_,left,_ = self.rows[key]
        if event.x >= self.row_width-self.check_limit or getattr(event,"num",1)==3:
            import actions
            actions.menu(self.panel.a,core.get_task(self.panel.a.conn,key),event.x_root,event.y_root)
        elif event.x < self.check_limit:
            self.panel.toggle_current()
        elif event.x >= left-2:
            self.panel.edit_current()

    def pill(self,x,y,w,h,r,color):
        self.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,
                            x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,
                            smooth=True,fill=color)

    def draw(self,groups,width,height,scale,position):
        self.delete("all")
        self.rows.clear()
        w = self.row_width = max(96,width)
        px = max(13, round(20*scale))
        normal, title, empty, heavy = self.panel.list_fonts
        edge = round(px*.54)
        self.check_limit = round(px*2.15)
        self.configure(yscrollincrement=max(1,px))
        y = 1
        for group,(label,items) in enumerate(zip(("跨日","日程","待办","周期任务"),groups)):
            if not group and not items:
                continue
            if y>1:
                y += round(px*.97)
            if group:
                bh = round(px*1.78)
                self.pill(0,y,w,bh,bh*.37,SAGE)
                self.create_text(edge+4,y+bh/2,text=label,anchor="w",font=title,fill="#344d21")
                y += bh+round(px*.27)
            if not items:
                self.create_text(edge,y+px*.95,text="暂无"+label,anchor="w",
                                 font=empty,fill=MUTED)
                y += round(px*1.8)
            for t in items:
                done = t["status"]=="已完成"
                label_time = (t["start_time"] or (t["due_at"] or "")[11:16]) if group in (1,3) and not t["day_only"] else ""
                if group==0 and not done:
                    label_time = "跨日 ·"
                if t["status"]=="已暂停":
                    label_time = "暂停"
                elif core.is_overdue(t) and group==2:
                    label_time = "逾期"
                left = self.check_limit + (round(px*3.55) if label_time else 0)
                ink = MUTED if done else "#35521e" if not group else INK
                text = self.create_text(left,y+edge//2,anchor="nw",text=t["title"],
                    width=max(24,w-left-self.check_limit),font=normal if group else heavy,fill=ink)
                extra=0
                if t["span_start"]:
                    stamp=self.create_text(left,self.bbox(text)[3]+3,anchor="nw",text=core.cycles.plan(t),
                        font=empty,fill=MUTED,width=max(24,w-left-self.check_limit))
                    extra=self.bbox(stamp)[3]-self.bbox(text)[3]+2
                bottom = max(y+round(px*1.91),self.bbox(text)[3]+edge//2+extra)
                cy = y+px*.92
                if group==0:
                    self.pill(0,y,w,bottom-y,px*.66,"#dae4c2")
                    self.tag_raise(text)
                    if extra:self.tag_raise(stamp)
                if label_time:
                    self.create_text(self.check_limit,cy,anchor="w",text=label_time,
                        font=normal,fill="#a14d35" if core.is_overdue(t) else ink)
                cx = px*1.06
                if group==1 and not done:
                    r = px*.31
                    self.create_oval(cx-r,cy-r,cx+r,cy+r,fill="#82a653",outline="")
                else:
                    r = px*.48
                    self.create_rectangle(cx-r,cy-r,cx+r,cy+r,width=1.5,
                        outline=GREEN if done else "#998d7c",fill=GREEN if done else "")
                    if done:
                        self.create_line(cx-r*.7,cy,cx-r*.2,cy+r*.5,cx+r*.75,cy-r*.65,
                                         fill="white",width=2)
                self.create_text(w-px,cy,text="···",fill=MUTED,font=normal)
                self.rows[t["id"]] = y,bottom,left,text
                y = bottom+2
        self.pixel_height = max(1,y+edge)
        self.configure(scrollregion=(0,0,w,self.pixel_height))
        self.yview_moveto(position[0])
        self.select(position[1])
        return self.pixel_height>height


class Slide:
    """A short-lived canvas layer using the agenda's real, visible Tk items.

    Moving a clipped Win32 child subtree can copy stale pixels from the grid.
    Slide the vector items as one tag, then mount the live widgets once.
    """
    tag="agenda_slide"
    props={"text":"anchor fill font text width", "line":"fill width",
           "rectangle":"fill outline width", "polygon":"fill smooth",
           "oval":"fill outline width"}

    def __init__(self,panel,anchor,side):
        self.c=c=panel.a.desk
        self.key=panel.render_key
        self.x=self.y=0
        agenda=panel.list
        width,height,_=panel.viewport
        top=round(agenda.canvasy(0))
        offset=int(agenda.place_info()["y"])-top
        # Copy only what fits the scrolling viewport, in original stacking order.
        for item in agenda.find_overlapping(0,top,width,top+height):
            rect=agenda.bbox(item)
            if rect[1]<top-2 or rect[3]>top+height+2:continue
            kind=agenda.type(item)
            props={k:agenda.itemcget(item,k) for k in self.props[kind].split()}
            points=agenda.coords(item)
            points[1::2]=[p+offset for p in points[1::2]]
            getattr(c,"create_"+kind)(*points,tags=self.tag,**props)
        for widget in (panel.title,panel.lunar,panel.close_button,panel.prev,panel.next,
                       panel.almanac,panel.new,panel.edit,panel.toggle,panel.delete):
            info=widget.place_info()
            if not info:continue
            x,y,w,h=(int(info[k]) for k in ("x","y","width","height"))
            if widget is panel.new:
                c.create_rectangle(x,y,x+w,y+h,fill=GREEN,outline="",tags=self.tag)
            if getattr(widget,"icon",None):
                c.create_image(x+w/2,y+h/2,image=widget.icon,tags=self.tag)
            else:
                left=widget in (panel.title,panel.lunar)
                color=MUTED if str(widget.cget("state"))=="disabled" else widget.cget("fg")
                text=widget.cget("text")
                if widget is panel.lunar:
                    face=font.Font(root=c,font=widget.cget("font"))
                    while text and face.measure(text)>w:text=text[:-1]
                c.create_text(x if left else x+w/2,y+h/2,anchor="w" if left else "center",
                              text=text,font=widget.cget("font"),fill=color,tags=self.tag)
        # Cover the outer gutter with its original pixels. No rescaling or disk I/O.
        left,upper,right,bottom,pad,vpad=anchor
        x,y=(right,upper+vpad) if side else (left+pad,bottom+5)
        self.mask=tk.PhotoImage(master=c,width=c.g.w-x,height=bottom-vpad-y if side else c.g.h-y)
        c.tk.call(str(self.mask),"copy",str(c.photo),"-from",x,y,c.g.w,bottom-vpad if side else c.g.h)
        c.create_image(x,y,anchor="nw",image=self.mask,tags="agenda_clip")
        box=(right-pad,0,right,bottom) if side else (0,bottom-vpad,c.g.w,bottom)
        self.trim=c.create_rectangle(*box,fill=CREAM,outline="",tags="agenda_clip")
        if not side:
            c.create_rectangle(left+pad,bottom,right-pad,bottom+5,fill="#c9a17f",outline="",tags="agenda_clip")

    def move(self,x,y,edge,side):
        tk.Canvas.move(self.c,self.tag,x-self.x,y-self.y)
        self.x,self.y=x,y
        right,bottom,pad,vpad=edge
        box=(right-pad,y,right,bottom-vpad) if side else (x,bottom-vpad,right-pad,bottom)
        self.c.coords(self.trim,*box)

    def clear(self):
        self.c.delete(self.tag,"agenda_clip")


class DayPanel(tk.Frame):
    preference = "calendar.detail.open"

    def __init__(self,a):
        super().__init__(a.workspace,bg=CREAM,bd=0)
        self.a = a
        self.visible = False
        self.fraction = 0
        self.day = None
        self.positions = {}
        self.pending = self.poll = None
        self.slide = None
        self.groups = None
        self.geometry_key = self.render_key = None
        self.inner = inner = tk.Frame(self,bg=CREAM)
        _worker.submit(facts,date.today())

        def button(text,command,primary=False):
            return tk.Button(inner,text=text,command=command,font=(a.desk.family,-14),
                bg=GREEN if primary else CREAM, fg="white" if primary else GREEN,
                activebackground=SAGE,activeforeground=INK,relief="flat",overrelief="flat",
                bd=0,highlightthickness=1,highlightcolor=GREEN,highlightbackground=CREAM,
                padx=2,pady=0,cursor="hand2")
        self.title = tk.Label(inner,bg=CREAM,fg=INK,anchor="w",bd=0,padx=0)
        self.close_button = button("×",self.hide)
        self.prev = button("‹",lambda:self.shift(-1))
        self.next = button("›",lambda:self.shift(1))
        self.almanac = button("黄历",lambda:a._open_almanac(self.day))
        self.lunar = tk.Label(inner,bg=CREAM,fg=MUTED,anchor="w",bd=0,padx=0)
        self.new = button("＋ 新建事项",lambda:a._new_on_date(self.day),True)
        self.delete = button("删除",self.delete_current)
        self.delete.configure(fg="#a14d35")
        self.edit = button("编辑",self.edit_current)
        self.toggle = button("完成 / 撤销",self.toggle_current)
        self.list = Agenda(self,inner)
        self.scroll = ttk.Scrollbar(inner,command=self.list.yview)
        self.list.configure(yscrollcommand=self.scroll.set)
        self.scroll.bind("<MouseWheel>",self.list.wheel)
        self.selection()

    def selection(self):
        for button in (self.toggle,self.edit,self.delete):
            button.configure(state="normal" if self.list.selection() else "disabled")

    def edit_current(self):
        if self.list.selection():self.a.edit_task(self.list.key)

    def toggle_current(self):
        if self.list.selection():self.a.toggle_selected(self.list)

    def delete_current(self):
        if self.list.selection():self.a.delete_selected(self.list)

    def shift(self,n):
        self.a.open_day(self.day+timedelta(days=n))

    def arrange(self,w,h,s):
        family = self.a.desk.family
        compact = h<300
        tiny = h<154 or w<335
        px = max(12, min(20, round(16*s), w//21))
        head = min(round(53*s),h//4) if not compact else (24 if tiny else 33)
        head = max(22,head)
        action = min(48,max(23,round(px*2.28)))
        title_px = min(max(15,round(32*s)),int((w-48)/10),head-3)
        if compact:
            title_px = min(title_px, max(14,(w-150)//10))
        self.title.configure(font=(family,-title_px,"bold"))
        for widget,kind,size in ((self.close_button,"close",min(25,head-7)),
                                 (self.prev,"prev",16),(self.next,"next",16)):
            widget.icon = ImageTk.PhotoImage(icon(kind,size,INK),master=self)
            widget.configure(image=widget.icon,padx=0,pady=0)
        size = max(13,round(20*s))
        self.list_fonts = []
        for amount,weight in ((size,"normal"),(size+1,"bold"),(size-1,"normal"),(size,"bold")):
            key = family,-amount,weight
            if key not in self.a.desk.fonts:
                self.a.desk.fonts[key] = font.Font(root=self.a,family=family,size=-amount,weight=weight)
            chosen = self.a.desk.fonts[key]
            # Resolve CJK glyphs once before the first animated resize.
            chosen.measure("日程")
            self.list_fonts.append(chosen)
        self.title.place(x=0,y=0,width=w-(138 if compact else 42),height=head)
        self.close_button.place(x=w-32,y=0,width=32,height=head)
        bar = 0 if compact else max(28,round(35*s))
        cy = 0 if compact else head
        for i,button in enumerate((self.prev,self.next)):
            button.place(x=w-(137 if compact else 110)+i*28,y=cy,width=26,height=bar or head)
        self.almanac.configure(font=(family,-min(16,px)))
        self.almanac.place(x=w-(80 if compact else 51),y=cy,width=46,height=bar or head)
        if compact:
            self.lunar.place_forget()
        else:
            self.lunar.configure(font=(family,-px))
            self.lunar.place(x=0,y=head,width=w-115,height=bar)
        y = head+bar+(1 if compact else round(14*s))
        area = max(16,h-action-y-5)
        for b in (self.new,self.toggle,self.edit,self.delete):
            b.configure(font=(family,-px))
        create = max(92,round(7*px))
        # Compact windows can use the same actions with shorter captions.
        self.new.configure(text="＋ 新建" if w<320 else "＋ 新建事项")
        self.new.place(x=w-create,y=h-action,width=create,height=action)
        spare = w-create-4
        for b,start,end in ((self.delete,0,.26),(self.edit,.26,.52),(self.toggle,.52,1)):
            b.place(x=round(spare*start),y=h-action,width=round(spare*(end-start)),height=action)
        self.list.place(x=0,y=y,width=w-16,height=area)
        self.viewport = w-16,area,s
        self.scroll.place(x=w-15,y=y,width=15,height=area)

    def place_in(self,box,target,side,scale):
        # Prepare at final width. Only the canvas layer moves during the slide.
        x,y,right,bottom = box
        pad = max(6,round(21*scale))
        top_pad = max(5,round(17*scale)) if side else max(4,round(11*scale))
        w,h = target[2]-target[0]-2*pad,target[3]-target[1]-2*top_pad
        key = (w,h,scale,side)
        if self.geometry_key!=key:
            position = self.position()
            self.geometry_key = key
            self.arrange(w,h,scale)
            self.inner.place(relx=1 if side else 0,rely=0 if side else 1,
                             anchor="ne" if side else "sw",width=w,height=h)
            if self.groups:self.fill(position)
        moving=box!=target and right-x>2*pad and bottom-y>2*top_pad and bool(self.groups)
        if self.slide and (not moving or self.slide.key!=self.render_key):
            self.clear_slide()
        if moving:
            if self.winfo_manager():self.place_forget()
            if not self.slide:
                self.slide=Slide(self,(*target,pad,top_pad),side)
            self.slide.move(x+pad,y+top_pad,(right,bottom,pad,top_pad),side)
            return
        if right-x<=2*pad or bottom-y<=2*top_pad or not self.groups:
            self.place_forget()
            return
        first=not self.winfo_manager()
        self.place(x=x+pad,y=y+top_pad,width=right-x-2*pad,height=bottom-y-2*top_pad)
        if first:
            self.lift()
            # Commit the live controls once, before returning to the event loop.
            self.update_idletasks()

    def clear_slide(self):
        if self.slide:
            self.slide.clear()
            self.slide=None

    def position(self):
        return (self.list.yview()[0],self.list.key)

    def fill(self,position):
        if self.geometry_key:
            self.render_key=(self.day,self.groups,self.geometry_key,core.now_str())
            if self.list.draw(self.groups,*self.viewport,position):
                self.scroll.place(x=self.viewport[0]+1,y=self.list.place_info()["y"],
                                  width=15,height=self.viewport[1])
            else:
                self.scroll.place_forget()


    def render(self,day):
        if self.day is not None:
            self.positions[self.day] = self.position()
            if len(self.positions)>60:
                self.positions.pop(next(iter(self.positions)))
        self.day = day
        self.title.configure(text=f"{day.year}年{day.month}月{day.day}日 周"+"一二三四五六日"[day.weekday()])
        self.groups = core.day_sections(self.a.conn,day)
        position=self.positions.get(day,(0,None))
        if self.render_key!=(day,self.groups,self.geometry_key,core.now_str()):
            self.fill(position)
        else:
            self.list.yview_moveto(position[0])
            self.list.select(position[1])
        lunar = core.lunar_full(day)
        self.lunar.configure(text=lunar)
        if self.poll:self.after_cancel(self.poll)
        if self.pending:self.pending.cancel()
        self.pending = _worker.submit(facts,day)

        def check():
            self.poll = None
            if not self.pending.done():
                self.poll = self.after(25,check)
                return
            try:
                data = self.pending.result()
            except Exception:
                return
            yi,ji = "、".join(data["yi"][:1]),"、".join(data["ji"][:1])
            self.lunar.configure(text=f"{lunar}   宜 {yi}   忌 {ji}",anchor="w")
        check()

    def reposition(self,progress):
        self.fraction = progress
        if self.a.current_view=="month" and self.a.desk.page:
            self.a.desk.page.layout(progress)
        if progress==0:
            self.place_forget()


    def restore(self,day):
        self.visible = core.get_setting(self.a.conn,self.preference,"0")=="1"
        self.fraction = int(self.visible)
        if self.visible:self.render(day)

    def show(self,day):
        if self.visible:
            if self.day!=day:self.render(day)
            return
        self.visible = True
        core.set_setting(self.a.conn,self.preference,"1")
        self.render(day)
        start = self.fraction
        flow.animate(self,"slide","drawer",lambda v:self.reposition(start+(1-start)*v))

    def hide(self,immediate=False,remember=True):
        if remember and self.visible:
            core.set_setting(self.a.conn,self.preference,"0")
        self.visible = False
        start = self.fraction
        if immediate:
            job = getattr(self,"_motion",{}).pop("slide",None)
            if job:self.after_cancel(job)
            self.fraction = 0
            self.clear_slide()
            self.place_forget()
            if remember:self.reposition(0)
        else:
            flow.animate(self,"slide","hide",lambda v:self.reposition(start*(1-v)))
            self.a.desk.focus_set()
