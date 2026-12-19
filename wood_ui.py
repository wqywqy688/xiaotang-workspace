"""Paper controls shared by the desk, secondary windows and task editor."""
import tkinter as tk
from tkinter import ttk, font
import design, flow, form_widgets as ui
from desk_art import CREAM, INK, MUTED, GREEN, SAGE


def action(box,text,fn,kind="plain",icon=None):
    s=ui.theme(box)
    return s.button(box,text,fn,kind,icon,width=0)


def finish_popup(w):
    for handle in tuple(getattr(w,"_motion",{}).values()):
        w.after_cancel(handle)
    w._motion={}


class Choice(ttk.Combobox):
    """Keep native input, text variables and selection events. Own the option list."""
    def __init__(self,parent,*,palette=None,skin=None,**kw):
        self.skin=skin or ui.theme(parent)
        kw.setdefault("font",self.skin.font())
        kw.setdefault("style",self.skin.prefix+"TCombobox")
        super().__init__(parent,**kw)
        self.palette=palette or {}
        self.panel=None
        self.bind("<ButtonPress-1>",self.press)
        for key in ("F4","Alt-Down","Down","Up","space","Return"):
            self.bind("<"+key+">",self.keyboard)
        self.bind("<MouseWheel>",lambda e:ui.pass_scroll(self,e))
        self.bind("<Destroy>",self.dispose,add="+")

    def dispose(self,e):
        if e.widget==self:self.panel=None  # Tk already destroys the child list first.

    def press(self,e):
        if self.instate(["disabled"]):return "break"
        if not self.instate(["readonly"]) and e.x<self.winfo_width()-self.skin.px(31):return
        self.focus_set()
        return self.open_choices()

    def keyboard(self,e):
        if e.keysym in ("space","Return") and not self.instate(["readonly"]):
            return "break" if e.keysym=="Return" else None
        return self.open_choices()

    def open_choices(self):
        if self.instate(["disabled"]) or not self["values"]:return "break"
        if self.panel:self.panel.close(immediate=True)
        self.panel=OptionList(self)
        self.panel.show()
        return "break"


class OptionList(tk.Toplevel):
    """Only visible rows are drawn, including for the eight thousand year picker."""
    def __init__(self,box):
        super().__init__(box,name="popdown",bg="#c8c5b4",bd=0)
        self.withdraw()
        self.overrideredirect(True)
        self.transient(box.winfo_toplevel())
        self.box=box
        self.s=s=box.skin
        self.values=tuple(map(str,box["values"]))
        self.current=box.current()
        self.index=max(0,self.current)
        self.prev=box.grab_current()
        self.closed=False
        self.cv=cv=tk.Canvas(self,bg=s.field,bd=0,highlightthickness=0,takefocus=1)
        cv.pack(fill="both",expand=True,padx=(1,2),pady=(1,3))
        self.face=font.Font(root=box,font=box.cget("font"))
        self.row=max(s.px(36),self.face.metrics("linespace")+12)
        self.bind("<Escape>",lambda e:self.close())
        self.bind("<Alt-Left>",lambda e:self.close())
        self.bind("<Unmap>",self.unmapped)
        self.bind("<Destroy>",lambda e:finish_popup(self) if e.widget==self else None)
        self.bind("<MouseWheel>",self.wheel)
        for key,n in (("Up",-1),("Down",1),("Prior",-6),("Next",6),("Home",-9999),("End",9999)):
            self.bind("<"+key+">",lambda e,n=n:self.move(n))
        for key in ("Return","KP_Enter","space"):
            self.bind("<"+key+">",lambda e:self.pick(self.index))
        self.bind("<Tab>",lambda e:self.close())
        self.bind("<ButtonPress-1>",self.click)
        cv.bind("<Motion>",self.over)
        self.dragging=False
        cv.bind("<B1-Motion>",self.drag)
        cv.bind("<ButtonRelease-1>",lambda e:setattr(self,"dragging",False))

    def show(self):
        b=self.box
        root=b.winfo_toplevel()
        left,top=root.winfo_rootx()+4,root.winfo_rooty()+4
        right,bottom=left+root.winfo_width()-8,top+root.winfo_height()-8
        l,t,r,u=ui.bounds(b)
        left,top,right,bottom=max(l,left),max(t,top),min(r,right),min(u,bottom)
        y=b.winfo_rooty()
        below=y+b.winfo_height()+4
        down,up=bottom-below,y-4-top
        desired=min(8,len(self.values))
        self.down=down>=self.row*desired+16 or down>=up
        self.count=max(1,min(desired,(max(down,up)-14)//self.row))
        self.start=max(0,min(self.index-self.count//2,len(self.values)-self.count))
        self.w=min(right-left,max(125,b.winfo_width(),max(self.face.measure(v) for v in self.values[:45])+83))
        self.h=self.count*self.row+14
        x=max(left,min(b.winfo_rootx(),right-self.w))
        y=min(bottom-self.h,max(top,below if self.down else y-self.h-4))
        self.geometry(f"{self.w}x{self.h}+{x}+{y}")
        self.redraw()
        if design.motion_allowed():self.attributes("-alpha",.45)
        self.deiconify()
        self.lift()
        self.update_idletasks()
        ui.rounded_window(self,13)
        self.grab_set()
        self.cv.focus_set()
        self.box.state(["pressed"])
        flow.animate(self,"fade","tip",lambda v:self.attributes("-alpha",.45+.55*v))

    def unmapped(self,e):
        if e.widget==self and not self.closed:
            self.close(immediate=True)

    def close(self,immediate=False):
        if not self.winfo_exists():return "break"
        if self.closed:
            if immediate and self.winfo_exists():self.destroy()
            return "break"
        self.closed=True
        b=self.box
        if self.grab_current() is self:self.grab_release()
        if self.prev and self.prev.winfo_exists():self.prev.grab_set()
        if b.winfo_exists():
            b.state(["!pressed"])
            b.focus_set()
        def finish():
            if b.panel is self:b.panel=None
            self.destroy()
        if immediate or not design.motion_allowed():finish()
        else:flow.animate(self,"fade","dismiss",lambda v:self.attributes("-alpha",1-.85*v),finish)
        return "break"

    def pick(self,i):
        b=self.box
        if self.closed or not 0<=i<len(self.values):return "break"
        # Release the parent before its change callback can rebuild the whole view.
        self.close(immediate=True)
        b.current(i)
        if b.winfo_exists():b.event_generate("<<ComboboxSelected>>")
        return "break"

    def move(self,n):
        self.index=max(0,min(self.index+n,len(self.values)-1))
        self.start=max(0,min(self.index,max(self.start,self.index-self.count+1)))
        self.redraw()
        return "break"

    def over(self,e):
        i=(e.y-5)//self.row
        if 0<=i<self.count and self.index!=self.start+i:
            self.index=self.start+i
            self.redraw()

    def wheel(self,e):
        self.start=max(0,min(self.start+(-2 if e.delta>0 else 2),len(self.values)-self.count))
        self.index=max(self.start,min(self.start+self.count-1,self.index))
        self.redraw()
        return "break"

    def click(self,e):
        x,y=e.x_root-self.winfo_rootx(),e.y_root-self.winfo_rooty()
        if not (0<=x<self.w and 0<=y<self.h):return self.close()
        if x>=self.w-14 and self.count<len(self.values):
            self.dragging=True
            self.drag(e)
        elif 0<=(y-6)//self.row<self.count:return self.pick(self.start+(y-6)//self.row)
        return "break"

    def drag(self,e):
        if not self.dragging:return
        self.start=max(0,min(len(self.values)-self.count,round((e.y-6)*len(self.values)/(self.h-14)-self.count/2)))
        self.index=self.start
        self.redraw()

    def redraw(self):
        s,cv=self.s,self.cv
        cv.delete("all")
        for row in range(self.count):
            i=self.start+row
            v=self.values[i]
            y=5+self.row*row
            cy=y+self.row/2
            x=16
            if i in (self.index,self.current):
                fill=s.soft if i==self.index else s.track
                r=8
                u,b=self.w-13,y+self.row-1
                cv.create_polygon(6+r,y,u-r,y,u,y,u,y+r,u,b-r,u,b,u-r,b,6+r,b,6,b,6,b-r,6,y+r,6,y,
                                  smooth=True,fill=fill)
            color=self.box.palette.get(v)
            if color:
                cv.create_oval(x,cy-7,x+14,cy+7,fill=color,outline=s.line)
                x+=24
            limit=self.w-x-37
            label=v
            if self.face.measure(v)>limit:
                label=v[:max(1,limit//8)]
                while label and self.face.measure(label+"…")>limit:label=label[:-1]
                label+="…"
            cv.create_text(x,cy,anchor="w",text=label,font=self.face,fill=s.green if i==self.current else s.ink)
            if i==self.current:
                k=self.w-27
                cv.create_line(k-6,cy,k-2,cy+4,k+6,cy-5,fill=s.green,width=2,capstyle="round")
        if self.count<len(self.values):
            y=9+(self.h-26)*self.start/len(self.values)
            cv.create_line(self.w-8,y,self.w-8,min(self.h-10,y+max(8,(self.h-26)*self.count/len(self.values))),
                           fill="#9da98d",width=4,capstyle="round")


def install(root):
    """Shared ttk geometry, including retained list and settings windows."""
    s=ui.theme(root)
    sty=ttk.Style(root)
    for name,kind in (("Small.TButton","small"),("Secondary.TButton","plain"),("Primary.TButton","prime"),
                      ("Danger.TButton","danger"),("TButton","plain"),("Segment.TRadiobutton","tab")):
        suffix="TRadiobutton" if kind=="tab" else "TButton"
        base=s.prefix+kind+"."+suffix
        sty.layout(name,sty.layout(base))
        sty.configure(name,background=s.paper)
        sty.map(name,background=sty.map(base,"background"),foreground=sty.map(base,"foreground"))
        if kind=="prime":sty.configure(name,foreground="white")
    sty.layout("TEntry",[(s.prefix+"picker",dict(sticky="nswe",children=[
        ("Entry.padding",dict(sticky="nswe",children=[("Entry.textarea",dict(sticky="nswe"))]))]))])
    for orient in ("Vertical","Horizontal"):
        vertical=orient=="Vertical"
        # The clam engine fills long rails directly, avoiding hundreds of GDI image tiles.
        name=orient+".TScrollbar"
        sty.layout(name,[(orient+".Scrollbar.trough",{"sticky":"nswe","children":[
            (orient+".Scrollbar.thumb",{"expand":True,"sticky":"nswe"})]})])
        sty.configure(name,background="#a7b299",troughcolor=s.track,lightcolor=s.track,darkcolor=s.track,
                      bordercolor=s.track,arrowsize=11,borderwidth=0,gripcount=0,relief="flat")
        sty.map(name,background=[("pressed",s.green),("active","#829576")])
    sty.configure("Paper.Treeview",font=s.font(16),rowheight=41,background=s.paper,fieldbackground=s.paper,
                  borderwidth=0,foreground=s.ink,relief="flat")
    sty.map("Paper.Treeview",background=[("selected",s.soft)],foreground=[("selected",s.green)])
    sty.configure("Paper.Treeview.Heading",background=s.soft,foreground=s.green,font=s.font(16,True),
                  relief="flat",borderwidth=0,padding=(6,7))
    sty.map("Paper.Treeview.Heading",background=[("active",s.track)])


def menu(owner,items,x,y,title=""):
    """A short, dismissible command menu with keyboard navigation."""
    w=tk.Toplevel(owner,bg=CREAM)
    w.withdraw()
    w.overrideredirect(True)
    w.transient(owner)
    buttons=[]
    if title:
        tk.Label(w,text=title,bg=CREAM,fg=GREEN,anchor="w",font=ui.theme(owner).font(16,True)).pack(fill="x",padx=16,pady=9)
    def close(e=None):
        if w.winfo_exists():w.destroy()
        return "break"
    def invoke(fn):
        close()
        fn()
    for i,(name,fn) in enumerate(items):
        b=tk.Button(w,text=name,bg=CREAM,fg="#9d4636" if "删除" in name else INK,activebackground=SAGE,
                    activeforeground=GREEN,font=ui.theme(owner).font(),anchor="w",bd=0,padx=14,pady=7,
                    relief="flat",highlightbackground=CREAM,highlightcolor=GREEN,highlightthickness=1,
                    cursor="hand2",command=lambda fn=fn:invoke(fn))
        b.pack(fill="x",padx=6,pady=1)
        b.bind("<Enter>",lambda e:e.widget.configure(bg=SAGE))
        b.bind("<Leave>",lambda e:e.widget.configure(bg=CREAM))
        b.bind("<Down>",lambda e,i=i:buttons[(i+1)%len(buttons)].focus_set())
        b.bind("<Up>",lambda e,i=i:buttons[i-1].focus_set())
        b.bind("<Return>",lambda e:e.widget.invoke())
        buttons.append(b)
    w.update_idletasks()
    a,b,r,u=ui.bounds(owner)
    width=max(199,w.winfo_reqwidth())
    height=w.winfo_reqheight()+5
    left=max(a,min(x,r-width-7))
    top=max(b,min(y,u-height-7))
    w.geometry(f"{width}x{height}+{left}+{top}")
    w.deiconify()
    w.update_idletasks()
    ui.rounded_window(w,12)
    flow.outside(w,close)
    w.bind("<Escape>",close)
    w.grab_set()
    buttons[0].focus_set()
    design.fade(w)
    return w


def check(parent,**kw):
    s=ui.theme(parent)
    bg=kw.get("bg",parent.cget("bg"))
    kw.update(image=s.icon("empty_box",20,"#8c907f"),selectimage=s.icon("todo",20,GREEN),
              indicatoron=False,compound="left",relief="flat",offrelief="flat",bd=0,
              highlightcolor=GREEN,highlightbackground=bg,highlightthickness=1,cursor="hand2")
    kw.setdefault("activebackground",SAGE)
    kw.setdefault("selectcolor",bg)
    return tk.Checkbutton(parent,**kw)


def auto_bar(parent,widget):
    sb=ttk.Scrollbar(parent,command=widget.yview)
    def update(lo,hi):
        sb.set(lo,hi)
        if float(hi)-float(lo)<.999:
            if not sb.winfo_manager():sb.pack(side="right",fill="y",before=widget)
        elif sb.winfo_manager():sb.pack_forget()
    widget.configure(yscrollcommand=update)
    return sb
