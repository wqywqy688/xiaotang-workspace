"""Shared wood-desk form surfaces, controls, icons, and floating panels."""
import tkinter as tk
from tkinter import ttk, font
from functools import lru_cache
from PIL import Image, ImageDraw, ImageTk
import design, flow
from desk_art import CREAM, INK, GREEN, HOVER


@lru_cache(maxsize=256)
def tile(w,h,rad,face,border,thick=1):
    scale=3
    img=Image.new("RGBA",(w*scale,h*scale))
    ImageDraw.Draw(img).rounded_rectangle((0,0,w*scale-1,h*scale-1),rad*scale,
                      fill=face,outline=border,width=thick*scale)
    return img.resize((w,h),Image.Resampling.LANCZOS)


def pictogram(name,size,ink):
    img=Image.new("RGBA",(96,96))
    pen=ImageDraw.Draw(img)
    def line(*points):
        pen.line(points,fill=ink,width=7,joint="curve")
    if name in ("info","clock"):
        pen.ellipse((9,9,87,87),outline=ink,width=7)
        if name=="info":
            pen.ellipse((43,25,53,35),fill=ink)
            line(48,43,48,70)
        else:line(48,23,48,49,64,59)
    elif name=="empty_box":pen.rounded_rectangle((9,9,87,87),radius=15,outline=ink,width=6)
    elif name=="calendar":
        pen.rounded_rectangle((10,19,86,85),radius=10,outline=ink,width=7)
        line(11,40,84,40)
        for x in (30,66):line(x,8,x,29)
    elif name=="tag":
        line(12,48,51,10,84,10,84,44,46,83,12,48)
        pen.ellipse((59,25,70,36),fill=ink)
    elif name in ("search","memo","daily","todo","bell","settings"):
        import desk_art
        return desk_art.icon(name,size,ink)
    elif name=="close":
        line(21,21,75,75)
        line(21,75,75,21)
    elif name=="arrow":line(20,35,48,62,76,35)
    elif name=="left":line(60,20,32,48,60,76)
    elif name=="right":line(36,20,64,48,36,76)
    elif name=="delete":
        line(14,24,82,24)
        line(34,22,34,12,62,12,62,22)
        line(23,34,26,82,70,82,73,34)
        for x in (41,55):line(x,39,x,71)
    elif name=="dot":pen.ellipse((10,10,86,86),fill=ink)
    else:raise KeyError(name)
    return img.resize((size,size),Image.Resampling.LANCZOS)


def theme(widget,unit=1):
    root=widget._root()
    cache=root.__dict__.setdefault("_form_themes",{})
    key=round(unit,3)
    if key not in cache:
        cache[key]=Style(root,key,len(cache))
    return cache[key]


class Style:
    def __init__(self,root,unit,serial):
        self.root,self.unit=root,unit
        self.prefix=f"Paper{serial}."
        self.family=design.font_family(root)
        self.paper,self.field,self.ink,self.green,self.secondary,self.line,self.soft,self.track,self.error=(
            (CREAM,"#fffdf8",INK,"#42612f","#64725f","#d6d5c8","#eef1e5","#efede4","#a74430"))
        self.solid="#4f7038"
        self.images={}
        self.install()

    def px(self,n):
        return max(1,round(n*self.unit))

    def font(self,size=17,bold=False):
        return (self.family,-self.px(size),"bold" if bold else "normal")

    def image(self,key,make):
        if key not in self.images:
            self.images[key]=ImageTk.PhotoImage(make(),master=self.root)
        return self.images[key]

    def icon(self,name,size=20,color=None):
        color=color or self.green
        return self.image((name,size,color),lambda:pictogram(name,self.px(size),color))

    def install(self):
        sty=ttk.Style(self.root)
        px=self.px
        # Stretch only the middle of each image so the corners retain their radius.
        for kind in ("plain","prime","tab","subtle","danger","picker","week","small"):
            main=kind=="prime"
            toggle=kind in ("tab","week")
            name=self.prefix+kind
            surface=self.solid if main else self.track if toggle else self.paper if kind in ("subtle","danger") else self.field
            edge=self.solid if main else self.line if kind in ("plain","picker","small") else surface
            radius=px(12 if main else 9)
            n=radius*2+10
            def plate(bg,color,weight=1):
                # A wider flat centre avoids thousands of tiny alpha blits on Windows.
                return self.image((n,bg,color,weight),lambda:tile(200,64,radius,bg,color,weight))
            states=[("disabled",plate("#d3d9c9" if main else self.track,self.track)),
                    ("pressed",plate("#344f26" if main else self.soft,self.green))]
            if toggle:
                states.extend([("selected","focus",plate(self.solid,"#96b979",2)),
                               ("selected",plate(self.solid,self.solid))])
            states.extend([("focus",plate(surface,"#80a26a",2)),
                           ("active",plate(HOVER if main else self.soft,HOVER if main else "#b1bf9e"))])
            sty.element_create(name,"image",plate(surface,edge),*states,border=radius+2,padding=0,width=n,height=n,sticky="nsew")
            suffix="TCheckbutton" if kind=="week" else "TRadiobutton" if toggle else "TButton"
            style=name+"."+suffix
            sty.layout(style,[(name,{"sticky":"nsew","children":[
                ("Button.padding",{"sticky":"nsew","children":[("Button.label",{"sticky":"nsew"})]})]})])
            fg="white" if main else self.error if kind=="danger" else self.green if kind=="subtle" else self.ink
            sty.configure(style,background=self.paper,foreground=fg,anchor="center",justify="center",
                          padding=(px(3),px(4)),font=self.font(15 if kind=="small" else 17,main),
                          relief="flat",width=1,borderwidth=0)
            sty.map(style,foreground=[("disabled","#65745e"),("selected","white")] if toggle else [("disabled","#65745e")],
                    background=[("active",self.paper),("!active",self.paper)])
        combo=self.prefix+"TCombobox"
        base=self.prefix+"picker"
        arrow=self.prefix+"arrow"
        sty.element_create(arrow,"image",self.icon("arrow",17,self.secondary),width=px(30),sticky="")
        sty.layout(combo,[(base,{"sticky":"nswe","children":[(arrow,{"side":"right","sticky":"ns"}),
            ("Combobox.padding",{"sticky":"nswe","children":[("Combobox.textarea",{"sticky":"nswe"})]})]})])
        sty.configure(combo,padding=(px(12),px(2),px(2),px(2)),foreground=self.ink,
                      fieldbackground=self.field,background=self.paper,arrowsize=px(19),borderwidth=0)
        sty.map(combo,fieldbackground=[("readonly",self.field)],foreground=[("readonly",self.ink)],
                selectbackground=[("readonly",self.field)],selectforeground=[("readonly",self.ink)])

    def label(self,box,text="",size=17,color=None,bold=False,**kw):
        return tk.Label(box,text=text,bg=box["bg"],fg=color or self.ink,font=self.font(size,bold),
                        anchor="w",bd=0,padx=0,pady=0,**kw)

    def button(self,box,title,fn,kind="plain",icon=None,**kw):
        if icon:
            kw.update(image=self.icon(icon,22,self.error if kind=="danger" else self.green),compound="left")
        return ttk.Button(box,text=title,command=fn,style=self.prefix+kind+".TButton",
                          cursor="hand2",takefocus=True,**kw)

    def combo(self,box,var,options,editable=False):
        from wood_ui import Choice
        c=Choice(box,skin=self,textvariable=var,values=options,width=4,font=self.font(),style=self.prefix+"TCombobox",
                       state="normal" if editable else "readonly",height=9)
        # Tk's built-in wheel binding changes the value even when only scrolling past it.
        c.bind("<MouseWheel>",lambda e:pass_scroll(c,e))
        if editable:c.bind("<Return>",lambda e:"break")
        return c

    def segments(self,box,var,options,command=None,week=False):
        bar=tk.Frame(box,bg=self.paper,height=self.px(42))
        bar.grid_propagate(False)
        bar.rowconfigure(0,weight=1)
        for i,option in enumerate(options):
            bar.columnconfigure(i,weight=1,uniform="choice")
            name,value=option if isinstance(option,tuple) else (option,option)
            if week:
                b=ttk.Checkbutton(bar,text=name,variable=var[i],style=self.prefix+"week.TCheckbutton")
            else:
                b=ttk.Radiobutton(bar,text=name,variable=var,value=value,
                                  style=self.prefix+"tab.TRadiobutton",command=command)
            b.configure(cursor="hand2",takefocus=True)
            b.grid(row=0,column=i,sticky="nsew",padx=1)
        return bar


def pass_scroll(widget,event):
    fn=getattr(widget.winfo_toplevel(),"scroll_body",None)
    if fn:fn(event)
    return "break"


class Field(tk.Canvas):
    """Real Tk entry / multi-line editor inside a rounded, scalable focus ring."""
    def __init__(self,box,style,var=None,hint="",large=False,multiline=False,icon=None,open_panel=None):
        self.s=style
        super().__init__(box,bd=0,highlightthickness=0,bg=box["bg"],width=2,height=style.px(54 if large else 42))
        self.open_panel=open_panel
        self.symbol=icon
        self.large=large
        self.hot=self.focused=self.invalid=False
        self.hint=hint
        self.var=var
        opts=dict(relief="flat",bd=0,highlightthickness=0,bg=style.field,fg=style.ink,
                  insertbackground=style.green,selectbackground=style.solid,selectforeground="white",
                  font=style.font(22 if large else 17,large),width=1,takefocus=True)
        if multiline:
            self.widget=tk.Text(self,wrap="char",height=2,**opts)
        else:
            self.widget=tk.Entry(self,textvariable=var,**opts)
        self.widget.bind("<FocusIn>",lambda e:self.set_focus(True))
        self.widget.bind("<FocusOut>",lambda e:self.set_focus(False))
        self.bind("<Enter>",lambda e:self.hover(True))
        self.bind("<Leave>",lambda e:self.hover(False))
        self.bind("<Configure>",self.layout)
        self.bind("<Button-1>",self.clicked)
        self.widget.bind("<MouseWheel>",self.wheel)
        if open_panel:
            self.widget.bind("<Button-1>",self.open_click)
            self.widget.bind("<Alt-Down>",self.open_click)
            self.widget.bind("<F4>",self.open_click)
            self.widget.bind("<Return>",lambda e:"break")
            self.widget.bind("<Up>",lambda e:self.bump(1))
            self.widget.bind("<Down>",lambda e:self.bump(-1))
            self.configure(cursor="hand2")
        if hint:
            self.prompt=style.label(self,hint,18 if large else 16,"#7d8777")
            self.prompt.configure(bg=style.field,cursor="xterm")
            self.prompt.bind("<Button-1>",self.clicked)
            if var:var.trace_add("write",self.placeholder)
            else:self.widget.bind("<<Modified>>",self.modified)

    def modified(self,e):
        if self.widget.edit_modified():
            self.widget.edit_modified(False)
            self.placeholder()

    def set_focus(self,v):
        self.focused=v
        self.paint()

    def hover(self,v):
        self.hot=v
        self.paint()

    def clicked(self,e):
        self.widget.focus_set()
        if self.open_panel:return self.open_click(e)

    def open_click(self,e=None):
        if e and e.widget==self.widget and self.focused and e.type==tk.EventType.ButtonPress:
            return
        self.widget.focus_set()
        self.open_panel()
        return "break"

    def wheel(self,e):
        if self.open_panel and self.focus_get()==self.widget:
            return self.bump(1 if e.delta>0 else -1)
        if isinstance(self.widget,tk.Text):
            a,b=self.widget.yview()
            if (e.delta>0 and a>0) or (e.delta<0 and b<1):
                self.widget.yview_scroll(-3 if e.delta>0 else 3,"units")
                return "break"
        return pass_scroll(self,e)

    def bump(self,n):
        import pickers
        pickers.adjust(self,n)
        return "break"

    def layout(self,event=None):
        w,h=self.winfo_width(),self.winfo_height()
        pad=self.s.px(15 if self.large else 12)
        if getattr(self,"leading",None):pad+=self.s.px(34)
        self.inset=pad
        self.right=self.s.px(42) if self.symbol else pad
        multi=isinstance(self.widget,tk.Text)
        height=h-self.s.px(18) if multi else self.widget.winfo_reqheight()
        self.widget.place(x=pad,y=max(3,(h-height)//2),width=max(2,w-pad-self.right),height=max(2,height))
        self.paint()
        self.placeholder()

    def placeholder(self,*args):
        if not self.hint or not hasattr(self,"inset"):return
        text=self.var.get() if self.var else self.widget.get("1.0","end-1c")
        if text:
            self.prompt.place_forget()
        else:
            self.prompt.place(x=self.inset+3,y=self.s.px(9) if not self.var else 0,
                              rely=0 if not self.var else .5,anchor="nw" if not self.var else "w",
                              width=max(1,self.winfo_width()-self.inset-self.right-4))
            self.prompt.lift()

    def paint(self):
        w,h=self.winfo_width(),self.winfo_height()
        if w<8 or h<8:return
        s=self.s
        edge=s.error if self.invalid else "#759962" if self.focused else "#acb99e" if self.hot else s.line
        self.frame=ImageTk.PhotoImage(tile(w,h,s.px(11 if self.large else 9),s.field,edge,
                                           2 if self.focused else 1),master=self)
        self.delete("all")
        self.create_image(0,0,anchor="nw",image=self.frame)
        if getattr(self,"leading",None):self.create_image(s.px(25),h/2,image=s.icon(self.leading,22))
        if self.symbol:self.create_image(w-s.px(21),h/2,image=s.icon(self.symbol,20,s.secondary))


def rounded_window(w,radius):
    import windows_input
    windows_input.round_corners(w,radius)


def moveable(w,*widgets):
    def begin(e):
        w.origin=e.x_root-w.winfo_x(),e.y_root-w.winfo_y()
    def move(e):
        if not hasattr(w,"origin"):return
        x,y=w.origin
        a,b,r,s=bounds(w)
        left=max(a,min(r-w.winfo_width(),e.x_root-x))
        top=max(b,min(s-w.winfo_height(),e.y_root-y))
        w.geometry(f"+{left}+{top}")
    for item in widgets:
        item.bind("<Button-1>",begin)
        item.bind("<B1-Motion>",move)


def bounds(w):
    import windows_input
    return getattr(w,"test_area",None) or windows_input.work_area(w) or (0,0,w.winfo_screenwidth(),w.winfo_screenheight())


def position(w,parent,anchor=None):
    w.update_idletasks()
    width,height=w.winfo_reqwidth(),w.winfo_reqheight()
    x,y=parent.winfo_rootx(),parent.winfo_rooty()
    right,bottom=x+parent.winfo_width(),y+parent.winfo_height()
    a,b,r,s=bounds(parent)
    if anchor:
        left=anchor.winfo_rootx()
        below=anchor.winfo_rooty()+anchor.winfo_height()+6
        above=anchor.winfo_rooty()-height-6
        if below+height>bottom and above>=y:
            below=above
        elif below+height>bottom and above<y:
            left=anchor.winfo_rootx()-width-10 if left>x+width else anchor.winfo_rootx()+anchor.winfo_width()+10
            below=anchor.winfo_rooty()-height//2
    else:
        left,below=(x+right-width)//2,(y+bottom-height)//2
    left=max(a+4,min(left,r-width-4))
    below=max(b+4,min(below,s-height-4))
    if parent.winfo_width()>width+14:left=min(right-width-7,max(x+7,left))
    if parent.winfo_height()>height+14:below=min(bottom-height-7,max(y+7,below))
    w.geometry(f"+{max(a,left)}+{max(b,below)}")
    w.deiconify()
    w.lift()
    w.update_idletasks()
    rounded_window(w,14)


class Float(tk.Toplevel):
    def __init__(self,parent,s,anchor,modal=True,kind="picker"):
        super().__init__(parent,bg=s.line,bd=0)
        self.withdraw()
        self.overrideredirect(True)
        self.transient(parent)
        self.s,self.owner,self.anchor,self.modal=s,parent,anchor,modal
        self.kind=kind
        self.bind("<Destroy>",self.cleanup,add="+")
        self.prior=parent.focus_get()
        self.grabber=parent.grab_current()
        self.body=tk.Frame(self,bg=s.paper)
        self.body.pack(fill="both",expand=True,padx=1,pady=(1,3))
        self.bind("<Escape>",self.dismiss)
        self.protocol("WM_DELETE_WINDOW",self.dismiss)
        self.bind("<MouseWheel>",lambda e:"break")
        if modal:flow.outside(self,self.dismiss)

    def cleanup(self,e):
        if e.widget is self:
            for job in tuple(getattr(self,"_motion",{}).values()):self.after_cancel(job)
            if getattr(self.owner,"popup",None) is self:self.owner.popup=None
            tip=getattr(self.owner,"help",None)
            if getattr(tip,"tip",None) is self:tip.tip=None

    def show(self):
        self.owner.popup=self
        if design.motion_allowed():self.attributes("-alpha",.35)
        position(self,self.owner,self.anchor)
        if self.modal:
            self.grab_set()
            self.focus_set()
        if design.motion_allowed():
            flow.animate(self,"opacity",self.kind,lambda f:self.attributes("-alpha",.35+.65*f))
        return self

    def dismiss(self,e=None,instant=False):
        if not self.winfo_exists():return "break"
        if self.modal and self.grab_current() is self:
            self.grab_release()
            if self.grabber and self.grabber.winfo_exists():self.grabber.grab_set()
            if self.prior and self.prior.winfo_exists():self.prior.focus_set()
        if self.owner.popup is self:self.owner.popup=None
        if instant or not design.motion_allowed():self.destroy()
        elif not getattr(self,"closing",False):
            self.closing=True
            flow.animate(self,"opacity","dismiss",lambda f:self.attributes("-alpha",1-.68*f),self.destroy)
        return "break"
