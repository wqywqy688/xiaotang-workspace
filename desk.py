import home_days
import portable
import windows_input
import worktop,notes,flow,effects,month_view
import paper
"""Dynamic worktop, using real Canvas items and SQLite-backed tasks."""
import calendar
import ctypes
from datetime import date,datetime
import actions, records
import sys
import tkinter as tk
from tkinter import font,ttk
import prompts as messagebox
from PIL import ImageTk
import core,design
import desk_art as art

def sections(conn,day):
    spans,scheduled,todo,periodic=core.day_sections(conn,day)
    return spans+scheduled,todo,periodic


def overdue_tasks(c):
    return sorted((t for t in core.list_tasks(c,completion_filter="已逾期") if not t["repeat_template_id"]),
                  key=core.cycles.deadline)


def chrome(root):
    if sys.platform!="win32":return False
    api=ctypes.windll.user32
    hwnd=api.GetParent(root.winfo_id())
    if not hwnd:return False
    style=api.GetWindowLongW(hwnd,-16)
    if style & 0xC00000:
        api.SetWindowLongW(hwnd,-16,style & ~0xC00000)
        api.SetWindowPos(hwnd,0,0,0,0,0,0x37)
    return not bool(api.GetWindowLongW(hwnd,-16)&0xC00000)

class Desk(tk.Canvas):
    def __init__(self,root):
        super().__init__(root.workspace,bg="#e4bc97",highlightthickness=0,bd=0,takefocus=True)
        self.app=root
        self.family=design.font_family(root)
        self.hand=next((f for f in ("KaiTi","STKaiti") if f in font.families(root)),self.family)
        self.offset=[0,0,0]
        self.home_day=date.today()
        self.schedule=home_days.Schedule(root.conn)
        self.month=(self.home_day.year,self.home_day.month)
        self.regions=[]
        self.images={}
        self.page=None
        self.widgets=[]
        self.scrolls={}
        self.kind="全部分类"
        self.color="全部颜色"
        self.moving=None
        for option,default in (("coordinate","0"),("show_done","0")):
            setattr(self,option,core.get_setting(root.conn,"board."+option,default)=="1")
        self.sheets={}
        self.wall=self.create_image(0,0,anchor="nw",tags="wall")
        self.nav_key=None
        self.fonts={}
        self.request=None
        self.active=None
        self.drag=None
        self.drag_job=None
        self.drag_target=None
        self.focus_index=-1
        self.custom=False
        self.bind("<Configure>",self.resize)
        self.bind("<Motion>",self.hover)
        self.bind("<Leave>",lambda e:self.highlight(None))
        self.bind("<ButtonPress-1>",self.press)
        self.bind("<B1-Motion>",self.move)
        self.bind("<ButtonRelease-1>",self.release)
        self.bind("<Double-Button-1>",self.double)
        self.bind("<MouseWheel>",self.wheel)
        self.bind("<Button-3>",self.task_menu)
        self.bind("<Tab>",lambda e:self.tab(1))
        self.bind("<Shift-Tab>",lambda e:self.tab(-1))
        self.bind("<Return>",self.activate)
        self.bind("<space>",self.activate)
        self.bind("<FocusOut>",lambda e:self.highlight(None))
        root.bind("<Control-f>",lambda e:self.search())
        root.bind("<Control-m>",lambda e:self.memo())
        root.bind("<Alt-d>",lambda e:root.navigate("cycles"))
        root.bind("<Alt-l>",lambda e:root.navigate("list"))
        root.bind("<Map>",self.mapped,add="+")
        self.place(relwidth=1,relheight=1)
        self.tag_lower("all")

    def mapped(self,e):
        if e.widget is self.app:
            self.after_idle(self.init_window)

    def init_window(self):
        if self.app.winfo_ismapped():
            self.custom=chrome(self.app)
            if not getattr(self,'shown',False):
                self.shown=True
                design.fade(self.app)
            self.resize()

    def resize(self,event=None):
        size=(self.winfo_width(),self.winfo_height())
        if event is not None and size==getattr(self,"canvas_size",None):
            return
        self.canvas_size=size
        if self.request:self.after_cancel(self.request)
        self.request=self.after(55,lambda:self.draw(resizing=True))
        self.layout()

    def layout(self):
        w,h=self.winfo_width(),self.winfo_height()
        if w<300:return
        if self.app.current_view=="today" or self.app.current_view in worktop.VIEWS:
            self.app.content.place_forget()
        else:
            scale=min(w/1584,h/990)
            pad=round(25*scale)
            y=round(128*scale)
            self.app.content.place(x=pad,y=y,width=w-pad*2,height=h-y-pad)

    def button(self,box,fn,label):
        self.regions.append((tuple(round(v) for v in box),fn,label))

    def hit(self,x,y):
        for idx in range(len(self.regions)-1,-1,-1):
            (a,b,c,d),_,_=self.regions[idx]
            if a<=x<=c and b<=y<=d:return idx
        return None

    move_items=tk.Canvas.move
    highlight=effects.highlight

    def tab(self,step):
        if self.regions:
            index=self.focus_index+step
            # Let native form controls participate after the last canvas action.
            if index>=len(self.regions) or index<0:
                target=self.tk_focusNext() if step>0 else self.tk_focusPrev()
                if target and target!=self:
                    self.focus_index=-1
                    target.focus_set()
                    return "break"
            self.focus_index=index%len(self.regions) if index>=0 else len(self.regions)-1
            self.highlight(self.focus_index,keyboard=True)
        return "break"

    def activate(self,event):
        if self.active is not None:self.regions[self.active][1]()
        return "break"

    def hover(self,e):
        i=self.hit(e.x,e.y)
        if i!=self.active:self.highlight(i)

    def press(self,e):
        self.focus_set()
        i=self.hit(e.x,e.y)
        if self.app.drawer.visible and i is None and self.page:
            grid,panel=self.page.bounds
            if e.x<grid[0] or e.y>panel[3]:
                self.app.drawer.hide()
        self.pressed=i
        if self.page and i in self.page.handles:
            self.moving=(e.x,e.y,self.page.handles[i])
        self.highlight(i,True)
        if i is None and e.y<=110*self.g.s:
            self.drag_origin=e.x_root,e.y_root
            self.drag=e.x_root-self.app.winfo_x(),e.y_root-self.app.winfo_y()

    def cancel_move(self,event=None):
        self.moving=self.pressed=None
        self.delete("moving")

    def move(self,e):
        if self.moving:
            x,y,(cat,item)=self.moving
            if abs(x-e.x)+abs(y-e.y)>8:
                self.pressed=None
                self.delete("moving")
                self.create_text(e.x,e.y,text="移动到此处  ·  Esc 取消",fill="#27441d",tags="moving",font=(self.family,11,"bold"))
            return
        if not self.drag or self.app.state()!="normal":
            return
        if self.drag_target is None and self.custom:
            offset,self.drag=self.drag,None
            if windows_input.move_window(self.app,self.drag_origin):
                self.pressed=None
                return
            self.drag=offset
        self.drag_target=e.x_root-self.drag[0],max(0,e.y_root-self.drag[1])
        if self.drag_job is None:
            self.drag_job=self.after_idle(self.flush_drag)

    def flush_drag(self):
        self.drag_job=None
        if self.drag and self.drag_target and self.app.state()=="normal":
            x,y=self.drag_target
            if (x,y)!=(self.app.winfo_x(),self.app.winfo_y()):
                self.app.geometry(f"+{x}+{y}")

    def release(self,e):
        if self.drag_job is not None:
            self.after_cancel(self.drag_job)
            self.flush_drag()
        self.drag=self.drag_target=None
        if self.moving:
            handle=self.moving[2]
            self.moving=None
            if self.pressed is None:
                self.delete("moving")
                self.page.drop(handle,e)
                return
        i=self.hit(e.x,e.y)
        self.highlight(None)
        if i is not None and i==getattr(self,"pressed",None):
            self.pressed=None
            self.regions[i][1]()

    def double(self,e):
        if e.y<=110*self.g.s and self.hit(e.x,e.y) is None:self.zoom()
        else:self.press(e)

    def zoom(self):
        self.app.state("normal" if self.app.state()=="zoomed" else "zoomed")
        self.after_idle(lambda:chrome(self.app))

    def task_menu(self,event):
        a=self.app
        if event:
            for (x,y,u,v),t in self.task_regions:
                if x<=event.x<=u and y<=event.y<=v:
                    return actions.menu(a,t,event.x_root,event.y_root)

    def search(self):
        import overlays
        self.search_window=overlays.search(self.app)
        return self.search_window

    def reminders(self):
        import overlays
        return overlays.reminders(self.app)

    def memo(self):
        return notes.edit(self)

    def draw(self,transition=False,resizing=False):
        if self.request:self.after_cancel(self.request)
        self.request=None
        w,h=self.winfo_width(),self.winfo_height()
        if w<300 or h<250:return
        self.layout()
        home=self.app.current_view=="today"
        self.task_regions=[]
        if getattr(self,"quick_entry",None):
            self.quick_entry.place_forget()
        self.g=art.Geometry(w,h)
        if getattr(self,'memo_body',None):
            self.memo_body.destroy()
            self.memo_body=None
        chart=getattr(self.app,"quad_side_tree",None)
        if chart is not None and chart.winfo_exists() and self.widgets:
            self.chart_position=(chart.selection(),chart.yview()[0])
        self.cancel_move()
        cached_month = self.page.data if (resizing and isinstance(self.page,month_view.MonthPage)
                         and (self.page.year,self.page.month)==(self.app.cal_year,self.app.cal_month)) else None
        self.page=None
        restore=resizing and self.app.current_view in ("all","todos") and getattr(self.app,"all_canvas",None)
        if restore:self.app.capture_scroll()
        for wdg in self.widgets:wdg.destroy()
        self.widgets.clear()
        self.highlight(None)
        self.delete("!wall&&!bar")
        self.focus_index=-1
        surface=self.app.current_view in worktop.VIEWS-{"memo","month"}
        cycles=core.get_setting(self.app.conn,"show.cycles","1")=="1"
        memo=core.get_setting(self.app.conn,"show.memo","1")=="1"
        if self.sheets and next(iter(self.sheets))[:2]!=(w,h):
            self.sheets.clear()
            self.images.clear()
            self.fonts.clear()
        key=(w,h,home,surface,home and cycles,home and memo)
        if key not in self.sheets:
            if len(self.sheets)>=3:self.sheets.pop(next(iter(self.sheets)))
            self.sheets[key]=ImageTk.PhotoImage(art.sheet(w,h,home,surface,cycles,memo),master=self)
        if getattr(self,"key",None)!=key:
            self.key=key
            self.photo=self.sheets[key]
            self.itemconfigure(self.wall,image=self.photo)
        self.regions.clear()
        nav_key=(w,h,self.custom,self.app.state(),self.app.current_view)
        if nav_key!=self.nav_key:
            self.nav_key=nav_key
            self.delete("bar")
            self.nav()
            self.addtag_withtag("bar","!wall")
            self.nav_regions=self.regions[:]
        else:
            self.regions.extend(self.nav_regions)
        self.update_bell()
        if home:
            if core.get_setting(self.app.conn,"show.memo","1")=="1":self.note()
            self.addtag_withtag("memo_static","!wall&&!bar")
            self.show_cycles=cycles
            self.show_lunar=core.get_setting(self.app.conn,"show.lunar","1")!="0"
            self.fixed_regions=self.regions[:]
            self.refresh_home()
        elif self.app.current_view=="month":
            self.page=month_view.MonthPage(self,cached_month)
        elif self.app.current_view in worktop.VIEWS:
            self.page=worktop.Page(self)
            self.page.render()
            if restore:self.app.restore_scroll()
        self.addtag_withtag("content","!wall&&!bar")
        if transition and self.app.current_view!="month":effects.slide(self,"content","page")
        elif getattr(self,"_motion",{}).get("page"):self.after_cancel(self._motion.pop("page"))

    def text(self,x,y,value,size,color=art.INK,weight="normal",anchor="w",limit=None,hand=False):
        px=max(10,round(size*self.g.s))
        key=(self.hand if hand else self.family,-px,weight)
        if key not in self.fonts:self.fonts[key]=font.Font(root=self,family=key[0],size=-px,weight=weight)
        f=self.fonts[key]
        value=str(value)
        if limit:
            value=" ".join(value.split())
            if f.measure(value)>limit:
                low,high=0,min(160,len(value))
                while low<high:
                    n=(low+high+1)//2
                    if f.measure(value[:n]+"…")<=limit:low=n
                    else:high=n-1
                value=value[:low]+"…"
        return self.create_text(x,y,text=value,font=f,fill=color,anchor=anchor)

    def symbol(self,name,x,y,size,color):
        key=(name,max(12,round(size*self.g.s)),color)
        if key not in self.images:self.images[key]=ImageTk.PhotoImage(art.icon(*key),master=self)
        self.create_image(x,y,image=self.images[key])

    def rounded(self,box,r,fill,outline="",width=1):
        x,y,u,v=box
        return self.create_polygon(x+r,y,u-r,y,u,y,u,y+r,u,v-r,u,v,u-r,v,x+r,v,x,v,x,v-r,x,y+r,x,y,
            smooth=True,splinesteps=20,fill=fill,outline=outline,width=width)

    def nav(self):
        s,w=self.g.s,self.g.w
        a=self.app
        cy=59*s
        self.text(129*s,cy,"小棠",31,"#fffdf7","bold")
        self.create_line(222*s,43*s,222*s,76*s,fill="#bac1ad")
        selected=flow.PARENTS.get(a.current_view,a.current_view)
        tabs=[("today","today","今日",116),("month","calendar","日历",116),
              ("board","quadrant","规划",116),("cycles","daily","周期任务",166),
              ("memo","memo","便利贴",141),("all","items","全部事项",166)]
        controls=[("search","搜索",self.search),("bell","提醒",self.reminders),("settings","设置",lambda:a.navigate("preferences"))]
        if self.custom:controls.extend([("min","最小化",a.iconify),("restore" if a.state()=="zoomed" else "max","最大化",self.zoom),("close","关闭",a._on_close)])
        if s<.49:return self.compact_nav(tabs,controls)
        start=249
        room=w/s-start-(425 if self.custom else 225)
        gap=min(44,(room-sum(t[3] for t in tabs))/6)
        x=start*s
        for key,icon,title,width in tabs:
            active=selected==key
            color="#37532a" if active else "#fffdf7"
            box=(x,32*s,x+width*s,86*s)
            if active:self.rounded(box,26*s,"#f7f5e9")
            self.symbol(icon,x+26*s,cy,28,color)
            self.text(x+49*s,cy,title,25,color,"bold" if active else "normal")
            self.button(box,lambda k=key:a.navigate(k),title)
            x+=(width+gap)*s
        for index,(key,title,fn) in enumerate(controls):
            i=len(controls)-index-1
            x=w-(59+60*i+(20 if self.custom and i>=3 else 0))*s
            picked=key=="settings" and a.current_view in ("preferences","categories","theme")
            if picked:self.rounded((x-25*s,cy-25*s,x+25*s,cy+25*s),16*s,art.CREAM)
            self.symbol(key,x,cy,30,art.GREEN if picked else "#fffdf6")
            if key=="bell":
                self.create_oval(x+8*s,cy-20*s,x+19*s,cy-9*s,fill="#dc8075",outline="",tags="unread_dot")
            self.button((x-24*s,cy-23*s,x+24*s,cy+23*s),fn,title)

    def update_bell(self, count=None):
        if count is None:
            count=core.unread_messages(self.app.conn)
        self.itemconfigure("unread_dot",state="normal" if count else "hidden")

    def compact_nav(self,tabs,controls):
        # Retain every direct route when only labels fit.
        w=self.g.w
        a=self.app
        self.rounded((3,3,w-3,40),10,art.NAV)
        if "tiny_blossom" not in self.images:
            self.images["tiny_blossom"]=ImageTk.PhotoImage(art.source("blossom.png").resize((19,19)),master=self)
        self.create_image(16,21,image=self.images["tiny_blossom"])
        self.text(30,21,"小棠",11/self.g.s,art.CREAM,"bold")
        unit=min(30,max(18,round(w*.055)))
        room=w-unit*len(controls)-66
        x=60
        active=flow.PARENTS.get(a.current_view,a.current_view)
        px=min(16,max(10,int(room/20)))
        for key,icon,title,_ in tabs:
            width=room*(len(title)+.45)/sum(len(t[2])+.45 for t in tabs)
            box=(x,7,x+width,36)
            if key==active:self.rounded(box,9,art.CREAM)
            self.text(x+width/2,21,title,px/self.g.s,art.GREEN if key==active else "white",anchor="center")
            self.button(box,lambda name=key:a.navigate(name),title)
            x+=width
        for key,title,fn in controls:
            self.symbol(key,x+unit/2,21,unit*.65/self.g.s,"#fffdf6")
            if key=="bell":
                self.create_oval(x+unit-6,10,x+unit-2,14,fill="#f5a29c",outline="",tags="unread_dot")
            self.button((x,6,x+unit,37),fn,title)
            x+=unit

    def refresh_home(self,month_only=False):
        # Keep the memo, entry, background and navigation alive across date changes.
        self.highlight(None)
        self.focus_index=-1
        self.schedule.sync(date.today())
        self.regions=self.fixed_regions[:]
        self.delete("mini")
        if not month_only:
            self.delete("home_rows")
            self.task_regions=[]
            self.body()
            self.addtag_withtag("home_rows","!wall&&!bar&&!memo_static")
            self.body_regions=self.regions[:]
        else:
            self.regions=self.body_regions[:]
        self.calendar()
        self.addtag_withtag("mini","!wall&&!bar&&!memo_static&&!home_rows")

    def select_day(self,day):
        if self.home_day==day and self.month==(day.year,day.month):return
        self.month=day.year,day.month
        self.home_day=day
        self.offset=[0,0,0]
        if self.app.current_view=="today":self.refresh_home()

    def rollover(self,old,new):
        if self.home_day==old:
            self.home_day=new
            self.offset=[0,0,0]
            if self.month==(old.year,old.month):self.month=new.year,new.month

    def body(self):
        a,g=self.app,self.g
        s=g.s
        today=date.today()
        day=self.home_day
        cy=g.y+70*s
        x,y,u,v=g.add
        self.symbol("plus",x+45*s,(y+v)/2,31,"white")
        self.text(x+72*s,(y+v)/2,"新建事项",28,"white")
        self.button(g.add,a.new_task,"新建事项")
        secondary=(x-160*s,cy-26*s,x-14*s,cy+26*s)
        self.rounded(secondary,16*s,"#fbfaf1","#819369",max(1,round(1.4*s)))
        self.rounded((x-141*s,cy-14*s,x-123*s,cy+14*s),4*s,"",art.GREEN,max(1,round(2*s)))
        self.create_line(x-135*s,cy+9*s,x-129*s,cy+9*s,fill=art.GREEN,width=max(1,round(2*s)))
        self.text(x-112*s,cy,"随身日程",21,art.GREEN,"bold")
        self.button(secondary,lambda:portable.open_window(a,self.home_day),"随身日程")
        self.late=overdue_tasks(a.conn) if day==today else []
        self.rows=self.schedule.rows(day,today)
        self.capacities=[3 if self.late else 4,2,3]
        for k,(kind,title,cap) in enumerate([("calendar","日程",4),("todo","待办",2),("daily","周期任务",3)]):
            if k==2 and not self.show_cycles:continue
            x,y,u,v=g.sections[k]
            cy=y+26*s
            self.symbol(kind,x+48*s,cy,34,"#395720")
            self.text(x+83*s,cy,title,29,"#395720","bold")
            if k==2:self.button((x,y,x+236*s,y+52*s),lambda:a.navigate("cycles"),title)
            cap=self.capacities[k]
            if k==0:
                start=x+(351 if day==today else 186)*s
                self.text(start,cy,"完成记录  ›",21,art.GREEN)
                self.button((start-12*s,y,start+135*s,y+52*s),lambda:actions.browse(a),"完成记录")
            if k==0 and day==today:
                self.text(x+186*s,cy,"今日列表  ›",21,art.GREEN)
                self.button((x+168*s,y,x+324*s,y+52*s),lambda:a.show_view("list"),"今日列表")
            if k==1:
                self.text(x+157*s,cy,"›",29,art.GREEN,"bold")
                self.button((x+5*s,y,x+187*s,y+52*s),lambda:a.show_view("todos"),"待办事项")
                self.quick_field(x,y,u,s)
            if k==0 and self.late:self.late_row(x,y,u,s)
            rows=self.rows[k]
            count=len(rows)
            if k==2:
                done=sum(t["status"]=="已完成" for t in rows)
                self.text(u-25*s,cy,f"{done} / {count}",24,art.GREEN,"bold","e")
            self.offset[k]=min(self.offset[k],max(0,((count-1)//cap)*cap))
            if count>cap:
                end=u-(133 if k==2 else 20)*s
                self.text(end-54*s,cy,f"{self.offset[k]//cap+1} / {(count+cap-1)//cap}",19,art.GREEN,anchor="center")
                for n in (-1,1):
                    xx=end-54*s+61*s*n
                    self.symbol("prev" if n<0 else "next",xx,cy,21,art.GREEN)
                    self.button((xx-17*s,cy-22*s,xx+17*s,cy+22*s),lambda n=n,k=k:self.page_rows(k,n),"翻页")
            if not count:
                self.text(x+38*s,y+53*s+g.row*(1.5 if k==0 and self.late else .5),["今天暂无日程" if day==today else "当天暂无日程","暂无待办","点击「周期任务」设置重复计划"][k],23,art.MUTED)
            for idx,t in enumerate(rows[self.offset[k]:self.offset[k]+cap]):
                self.item(k,idx,t)

    def item(self,k,i,t):
        g=self.g
        s=g.s
        x,y,u,v=g.sections[k]
        row=g.row
        top=y+53*s+row*(0 if k==2 else i+int(k==0 and bool(self.late)))
        cy=top+row/2
        if k==2:
            width=(u-x)/3
            x+=width*i
            u=x+width
            if i:self.create_line(x,cy-15*s,x,cy+15*s,fill="#c4beb4")
        elif i:self.create_line(x+50*s,top,u-26*s,top,fill=art.RULE)
        done=t["status"]=="已完成"
        color=art.MUTED if done else art.INK
        tid=t["id"]
        toggle=lambda:self.toggle(t)
        if k==0:
            span=t["span_start"] and t["span_end"] and t["span_start"]!=t["span_end"]
            if span:
                start,end=map(date.fromisoformat,[t["span_start"],t["span_end"]])
                when=f"{start.month}月{start.day}日 – "+(f"{end.month}月" if start.month!=end.month else "")+str(end.day)+"日"
                self.rounded((x+29*s,cy-16*s,x+100*s,cy+16*s),6*s,"#dbe5be")
                self.text(x+64*s,cy,"跨日",20,art.GREEN,"bold","center")
                self.text(x+116*s,cy,when,23,anchor="w",limit=249*s)
                tx=x+392*s
            else:
                when=t["start_time"] or t["due_at"][11:16]
                cx=x+43*s
                if not done:self.create_oval(cx-6*s,cy-6*s,cx+6*s,cy+6*s,fill="#70974a",outline="")
                else:self.symbol("check",cx,cy,24,art.GREEN)
                self.text(x+83*s,cy,when,27,color)
                tx=x+229*s
            self.create_line(tx-33*s,cy-14*s,tx-33*s,cy+14*s,fill="#c5c0b8")
            self.button((x+6*s,top,tx-40*s,top+row),toggle,"切换日程状态")
        else:
            cx=x+(32 if k==2 else 50)*s
            self.rounded((cx-14*s,cy-14*s,cx+14*s,cy+14*s),5*s,"",art.GREEN if done else "#898580",max(1,round(2*s)))
            if done:self.symbol("check",cx,cy,25,art.GREEN)
            self.button((x+5*s,top,x+(59 if k==2 else 87)*s,top+row),toggle,"完成或恢复")
            tx=x+(69 if k==2 else 100)*s
        badge="已完成" if done else "已暂停" if t["status"]=="已暂停" else "进行中" if t["status"]=="进行中" else "已逾期" if core.is_overdue(t) else t["kind"] if k==0 and t["kind"]!="其他" else ""
        if k==2:badge=""
        self.task_regions.append(((x,top,u,top+row),t))
        self.text(u-28*s,cy,"···",25,art.GREEN,"bold","center")
        self.button((u-53*s,top,u,top+row),lambda:actions.menu(self.app,t),"更多操作")
        u-=53*s
        if k==2 and t["repeat_time"]:
            self.text(tx-12*s,cy,t["repeat_time"],18,art.GREEN)
            tx+=50*s
        remaining=u-tx-(130 if badge else 21)*s
        label=self.text(tx,cy,t["title"],26 if k!=2 else 24,color,limit=remaining)
        if badge:self.text(u-24*s,cy,badge,18,worktop.kind_color(self.app.conn,t["kind"]) if badge==t["kind"] else art.MUTED,anchor="e",limit=100*s)
        if done and k!=0:
            box=self.bbox(label)
            self.create_line(tx,cy,box[2],cy,fill=art.MUTED)
        self.button((tx-10*s,top,u-3*s,top+row),lambda:self.edit_item(t),"详情")

    def quick_field(self,x,y,u,s):
        if not getattr(self,"quick_entry",None):
            self.quick_value=tk.StringVar(self)
            self.quick_entry=tk.Entry(self,textvariable=self.quick_value,relief="flat",bd=0,
                                      bg=art.CREAM,fg=art.INK,insertbackground=art.GREEN)
            self.quick_entry.bind("<Return>",self.quick_save)
            self.quick_entry.bind("<Escape>",self.quick_cancel)
            self.quick_entry.bind("<FocusOut>",lambda e:self.quick_cancel() if not self.quick_value.get() else None)
        left=x+198*s
        right=u-187*s
        self.rounded((left,y+6*s,right,y+46*s),14*s,art.CREAM)
        self.text(left+19*s,y+26*s,"＋",26,art.GREEN,"bold")
        self.quick_box=(left+57*s,y+9*s,right-left-72*s,34*s)
        if getattr(self,"quick_active",False) or self.quick_value.get():
            self.quick_show(False)
        else:
            self.text(left+56*s,y+26*s,"添加一件待办，按 Enter 保存…",19,art.MUTED,limit=right-left-61*s)
        self.button((left,y+5*s,right,y+46*s),self.quick_show,"快速添加")

    def quick_show(self,focus=True):
        x,y,w,h=self.quick_box
        self.quick_active=True
        e=self.quick_entry
        e.configure(font=(self.family,-max(13,round(20*self.g.s))))
        e.place(x=x,y=y,width=w,height=h)
        e.lift()
        if focus:e.focus_set()

    def quick_cancel(self,event=None):
        self.quick_active=False
        self.quick_value.set("")
        self.quick_entry.place_forget()
        if event:self.focus_set()
        if self.app.current_view=="today" and self.winfo_exists():self.after_idle(self.draw)
        return "break"

    def quick_save(self,event=None):
        import time
        from windows_input import composing
        if composing(self.quick_entry):return "break"
        title=self.quick_value.get().strip()
        if not title or (title==getattr(self,"last_quick","") and time.monotonic()-self.last_save<.6):
            return "break"
        records.quick(self.app.conn,title,self.home_day if self.home_day!=date.today() else None)
        self.last_quick,self.last_save=title,time.monotonic()
        self.quick_value.set("")
        self.offset[1]=len(self.rows[1])//2*2
        self.app.refresh_current()
        self.quick_show()
        return "break"

    def late_row(self,x,y,u,s):
        t=self.late[0]
        due=core.cycles.deadline(t)
        minutes=max(1,int((datetime.now()-datetime.fromisoformat(due)).total_seconds()/60))
        age=f"{minutes//1440} 天" if minutes>=1440 else f"{minutes//60} 小时" if minutes>=60 else f"{minutes} 分"
        top=y+54*s
        cy=top+self.g.row/2
        bottom=top+self.g.row
        self.rounded((x+5*s,top,u-5*s,bottom),9*s,"#f8e7d2")
        self.text(x+22*s,cy,"逾期 "+str(len(self.late))+"  ›",20,"#94572c","bold")
        self.button((x,top,x+132*s,bottom),lambda:actions.browse(self.app,"逾期事项"),"查看全部逾期")
        self.text(x+140*s,cy,t["title"],23,limit=u-x-755*s)
        self.text(u-594*s,cy,t["kind"],18,art.MUTED,limit=104*s)
        self.text(u-477*s,cy,due[:10]+" · "+age,18,"#94572c",limit=234*s)
        self.button((x+133*s,top,u-246*s,bottom),lambda:self.app.edit_task(t["id"]),"逾期详情")
        for dx,tag,cmd in [(221,"完成",lambda:self.toggle(t)),(134,"明天",lambda:actions.postpone(self.app,t,date.today()+core.cycles.DAY)),(51,"更多",lambda:actions.menu(self.app,t))]:
            pos=u-dx*s
            self.text(pos,cy,tag,20,art.GREEN,"bold","center")
            self.button((pos-39*s,top,pos+39*s,bottom),cmd,tag)
        self.task_regions.append(((x,top,u,bottom),t))

    def edit_item(self,t):
        if not t.get("preview"):return self.app.edit_task(t["id"])
        from app import TaskDialog
        dlg=TaskDialog(self.app,task=t)
        self.app.wait_window(dlg)
        if dlg.result:self.app.refresh_current()

    def toggle(self,t):
        done=t["status"]!="已完成"
        core.set_status(self.app.conn,core.cycles.resolve(self.app.conn,t),"已完成" if done else "待办")
        self.app.refresh_current()
        self.app.notice("已完成" if done else "已撤销完成")

    def page_rows(self,index,step):
        cap=self.capacities[index]
        pages=(len(self.rows[index])+cap-1)//cap
        if pages>1:
            self.offset[index]=((self.offset[index]//cap+step)%pages)*cap
            self.refresh_home()

    def wheel(self,event):
        # Scroll input can arrive before the first frame or during a modal preview.
        if not hasattr(self,"g") or getattr(self.app,"portable_window",None):return
        if self.page:return self.page.scroll(event)
        if self.app.current_view!="today":return
        for i,(x,y,u,v) in enumerate(self.g.sections):
            if x<=event.x<=u and y<=event.y<=v:self.page_rows(i,-1 if event.delta>0 else 1)

    def turn(self,step):
        y,m=core.add_month(*self.month,step)
        if 1<y<9999:
            self.month=y,m
            self.refresh_home(month_only=True)

    def calendar(self):
        g=self.g
        s=g.s
        x,y,w=g.cal
        cx=x+w/2
        year,month=self.month
        self.text(cx,y+112*s,f"{year}年{month}月",25,anchor="center")
        for n in (-1,1):
            px=cx+131*s*n
            self.symbol("prev" if n==-1 else "next",px,y+112*s,20,art.INK)
            self.button((px-22*s,y+89*s,px+22*s,y+134*s),lambda n=n:self.turn(n),"上月" if n<0 else "下月")
        today=date.today()
        returning=self.home_day!=today or self.month!=(today.year,today.month)
        title,stamp=home_days.heading(self.home_day,today)
        cy=g.y+70*s
        start=g.x+44*s
        if title:
            divider=g.x+(166 if returning else 205)*s
            self.text(start,cy,title,47 if returning else 61,art.INK,"bold")
            self.create_line(divider,cy-23*s,divider,cy+23*s,fill="#bdb7ab")
            start=divider+(15 if returning else 28)*s
        stop=g.add[0]-(320 if returning else 168)*s
        size=36 if not title else (23 if returning else 30)
        while True:
            stamp_id=self.text(start,cy,stamp,size,art.INK,"normal" if title else "bold")
            if self.bbox(stamp_id)[2]<=stop or size<=16:
                break
            self.delete(stamp_id)
            size-=1
        if returning:
            left=g.add[0]-306*s
            cy=g.y+70*s
            box=left,cy-21*s,left+138*s,cy+21*s
            self.rounded(box,20*s,"#e6ecd9")
            self.text(left+71*s,cy,"回到今天",22,art.GREEN,"bold","center")
            self.button(box,lambda:self.select_day(date.today()),"回到今天")
        weeks,days=self.schedule.month(self.month)
        self.marked={d for d,rows in days.items() if rows}
        self.fillers={}
        self.days={}
        for c,weekday in enumerate("一二三四五六日"):
            px=cx+(c-3)*46*s
            color=art.GREEN if c>=5 else art.INK
            self.text(px,y+155*s,weekday,19,color,"normal","center")
            for r,week in enumerate(weeks):
                day=week[c]
                pitch=28 if len(weeks)==6 else 33
                py=y+(184+r*pitch)*s
                active=day==self.home_day
                box=(px-20*s,py-13*s,px+20*s,py+13*s)
                if active:self.rounded(box,9*s,"#658547")
                elif day==today:self.rounded(box,9*s,"",art.GREEN,max(1,round(1.6*s)))
                marked=day in self.marked
                ink=color if day.month==month else "#a69e92"
                self.text(px,py-(2 if marked else 0)*s,day.day,18,
                          "white" if active else ink,"bold" if active or day==today else "normal","center")
                if marked:
                    radius=max(1.45,2.35*s)
                    ty=py+9*s
                    self.create_oval(px-radius,ty-radius,px+radius,ty+radius,outline="",
                                     fill="#fdf8de" if active else "#779450" if day.month==month else "#b3bca1")
                (self.days if day.month==month else self.fillers)[day]=box
                self.button(box,lambda d=day:self.select_day(d),"日期")
        if not self.show_lunar:return
        self.text(cx,y+353*s,"查看黄历  ›",20,art.GREEN,"bold","center")
        self.button((cx-92*s,y+338*s,cx+92*s,y+371*s),lambda:self.app._open_almanac(self.home_day),"黄历")

    def note(self):
        x,y,w=self.g.memo
        s=self.g.s
        value=core.get_setting(self.app.conn,"desk.memo","")
        if not paper.home(self,value):
            ink=self.text(x+200*s,y+169*s,value or "点击写下备忘",49 if value else 32,
                art.INK if value else "#826823","normal","center",None,True)
            self.itemconfigure(ink,angle=5)
            if value:
                points=[(292,224),(274,198),(292,203),(301,188),(308,204),(292,224)]
                self.create_line(*[(x+i*s,y+j*s) for i,j in points],smooth=True,width=2*s,fill=art.INK)
            self.create_line(x+112*s,y+217*s,x+188*s,y+201*s,x+263*s,y+206*s,smooth=True,fill="#69552b",width=2*s)
        self.button((x+46*s,y+55*s,x+350*s,y+292*s),self.memo,"编辑便利贴")
