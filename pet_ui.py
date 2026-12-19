"""Desk companion controls. All durable changes go through Companion or Gallery."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageTk, ImageOps

import desk_art as art
import design
from pet_catalog import ORDER
from pet_motion import MIN_HZ, MAX_HZ
from pet_surface import workarea

PAPER = "#fbf6eb"
GREEN = art.HOVER
INK = art.INK
MUTED = "#756d5f"
LINE = "#ded5c3"
SAGE = "#e6ecd9"
CATCH = (OSError, ValueError, Image.DecompressionBombError)


def thumbnail(image, size):
    """Equal visible bounds, with no stretching or truncating the subject."""
    alpha = image.getchannel("A")
    box = alpha.point(lambda p:255 if p>=8 else 0).getbbox()
    return ImageOps.contain(image.crop(box), (size, size), Image.Resampling.LANCZOS)


def frame_image(width, height, radius, fill, stroke, border):
    # Draw the silhouette of the control at twice display resolution.
    bg = Image.new("RGBA", (width*2, height*2))
    draw = ImageDraw.Draw(bg)
    draw.rounded_rectangle((2,5,width*2-3,height*2-1),radius*2,fill="#e8dfcf")
    draw.rounded_rectangle((2,1,width*2-3,height*2-5),radius*2,fill=fill,
                           outline=stroke,width=max(1,border*2))
    return bg.resize((width,height),Image.Resampling.LANCZOS)


class Tile(tk.Canvas):
    """Focusable button with custom paper surface, shared by cards, tabs and actions."""
    def __init__(self,parent,title,callback,width,height=34,*,card=False):
        self.ui=parent.winfo_toplevel()
        self.px=self.ui.px
        self.w,self.h=self.px(width),self.px(height)
        super().__init__(parent,width=self.w,height=self.h,highlightthickness=0,bd=0,
                         bg=PAPER,cursor="hand2",takefocus=1)
        self.title=title
        self.callback=callback
        self.card=card
        self.icon=""
        self.active=self.over=self.down=self.focused=False
        self.picture=None
        self.bind("<Enter>",lambda _:self.hover(True))
        self.bind("<Leave>",lambda _:self.hover(False))
        self.bind("<ButtonPress-1>",self.press)
        self.bind("<ButtonRelease-1>",self.release)
        self.bind("<FocusIn>",lambda _:self.focused_state(True))
        self.bind("<FocusOut>",lambda _:self.focused_state(False))
        for key in ("<space>","<Return>"):
            self.bind(key,lambda _:self.invoke())
        self.draw()

    def invoke(self):
        self.callback()
        return "break"

    def hover(self,inside):
        self.over=inside
        self.draw()

    def focused_state(self,value):
        self.focused=value
        self.draw()

    def press(self,event):
        self.focus_set()
        self.down=True
        self.draw()

    def release(self,event):
        clicked=self.down and 0<=event.x<self.w and 0<=event.y<self.h
        self.down=False
        self.draw()
        if clicked:self.invoke()

    def set(self,**attrs):
        if any(getattr(self,k)!=v for k,v in attrs.items()):
            for k,v in attrs.items():setattr(self,k,v)
            self.draw()

    def draw(self):
        u=self.px
        w,h=self.w,self.h
        fg=GREEN
        edge=LINE
        fill="#fffdf8"
        if self.active:
            fill,edge,fg=art.GREEN,art.GREEN,"#ffffff"
        if self.card:
            fill,edge,fg=("#fffdf7",LINE,INK)
            if self.active:fill,edge,fg=SAGE,art.GREEN,GREEN
        elif self.icon=="hide":
            fill,edge=SAGE,"#a6b995"
        if self.focused or self.over:
            edge=GREEN
            fill=GREEN if fg=="#ffffff" else ("#dae6c9" if self.active else "#f0f2e6")
        if self.down:fill="#374d2e" if fg=="#ffffff" else "#d8e2c9"
        self.delete("all")
        border=u(2) if self.focused or self.active and self.card else u(1)
        self.bgimage=ImageTk.PhotoImage(frame_image(w,h,u(13 if self.card else 9),fill,edge,border),master=self)
        self.create_image(0,0,image=self.bgimage,anchor="nw")
        dy=u(1) if self.down else 0
        x,y=w//2,h//2-1+dy
        if self.card:
            if self.picture:self.create_image(x,u(50)+dy,image=self.picture)
            y=u(104)+dy
            a,b=w-u(18),u(17)
            if self.active:
                self.create_oval(a-u(9),b-u(9),a+u(9),b+u(9),fill=art.GREEN,outline="")
                self.create_line(a-u(4),b,a-u(1),b+u(3),a+u(4),b-u(3),
                                 fill="white",width=u(1.7),capstyle="round",joinstyle="round")
            if not self.picture:
                self.create_line(x-u(12),u(50),x+u(12),u(50),fill=GREEN,width=u(2))
                self.create_line(x,u(38),x,u(62),fill=GREEN,width=u(2))
        elif self.icon:
            a=x-u(34)
            self.create_line(a-u(8),y,a,y-u(10),a+u(8),y,a,y+u(10),a-u(8),y,
                             fill=fg,width=u(1.4),smooth=True)
            self.create_oval(a-u(2),y-u(2),a+u(2),y+u(2),fill=fg,outline="")
            if self.icon=="hide":
                self.create_line(a-u(7),y-u(7),a+u(7),y+u(7),fill=fg,width=u(1.8))
            x+=u(12)
        self.create_text(x,y,text=self.title,font=self.ui.font(14 if self.card else 13,
                         self.card or self.active),fill=fg)


class Slider(tk.Canvas):
    def __init__(self,parent,low,high,callback):
        self.ui=parent.winfo_toplevel()
        self.px=self.ui.px
        self.low,self.high,self.callback=low,high,callback
        self.w,self.h=self.px(284),self.px(29)
        self.enabled=True
        self.value=low
        super().__init__(parent,bg=PAPER,width=self.w,height=self.h,highlightthickness=0,
                         takefocus=1,bd=0)
        self.bind("<Button-1>",self.point)
        self.bind("<B1-Motion>",self.point)
        self.bind("<Left>",lambda _:self.adjust(self.value-1))
        self.bind("<Right>",lambda _:self.adjust(self.value+1))
        self.bind("<FocusIn>",lambda _:self.draw())
        self.bind("<FocusOut>",lambda _:self.draw())

    def adjust(self,n):
        if self.enabled:
            n=max(self.low,min(self.high,n))
            if n!=self.value:self.callback(n)
        return "break"

    def point(self,e):
        if self.enabled:
            self.focus_set()
            pad=self.px(11)
            self.adjust(round(self.low+(e.x-pad)*(self.high-self.low)/(self.w-2*pad)))

    def set(self,value,enabled=True):
        self.value,self.enabled=value,enabled
        self.configure(cursor="hand2" if enabled else "arrow",takefocus=int(enabled))
        self.draw()

    def draw(self):
        self.delete("all")
        u=self.px
        y=self.h//2
        pad=u(11)
        pos=pad+round((self.w-2*pad)*(self.value-self.low)/(self.high-self.low))
        fg=art.GREEN if self.enabled else "#b8b4a6"
        self.create_line(pad,y,self.w-pad,y,fill=LINE,width=u(4),capstyle="round")
        self.create_line(pad,y,pos,y,fill=fg,width=u(4),capstyle="round")
        r=u(8 if self.focus_get() is self else 6)
        self.create_oval(pos-r,y-r,pos+r,y+r,outline=fg,width=u(2),fill="white")


class PaperWindow(tk.Toplevel):
    def __init__(self,parent,title):
        super().__init__(parent,bg=PAPER)
        self.withdraw()
        self.transient(parent)
        self.attributes("-topmost",True)
        self.title(title)
        self.family=design.font_family(self)
        self.scale=max(.9,min(2.5,self.winfo_fpixels("1i")/96))
        self.resizable(False,False)
        icon=Path(__file__).resolve().parent/"assets"/"app.ico"
        if icon.exists():
            try:self.iconbitmap(str(icon))
            except tk.TclError:pass

    def font(self,n,bold=False):
        return self.family,-self.px(n),"bold" if bold else "normal"

    def px(self,value):
        return max(1,round(value*self.scale))

    def label(self,parent,text,n=13,color=INK,bold=False):
        return tk.Label(parent,text=text,font=self.font(n,bold),fg=color,bg=PAPER,bd=0,padx=0,pady=0)

    def place_over(self,parent,width,height):
        u=self.px
        cx=parent.winfo_rootx()+parent.winfo_width()//2
        cy=parent.winfo_rooty()+parent.winfo_height()//2
        l,t,r,b=workarea((cx,cy))
        w,h=u(width),min(u(height),b-t-u(50))
        x=max(l+u(8),min(cx-w//2,r-w-u(8)))
        y=max(t+u(28),min(cy-h//2,b-h-u(10)))
        self.geometry(f"{w}x{h}+{x}+{y}")


class Settings(PaperWindow):
    def __init__(self,pet,page):
        super().__init__(pet.app,"小棠 · 桌宠设置")
        self.pet=pet
        self.gallery=pet.gallery
        self.status=tk.StringVar(self)
        self.preview_cache={}
        self.tabs={}
        u=self.px
        top=tk.Frame(self,bg=PAPER)
        top.pack(fill="x",padx=u(18),pady=(u(15),u(10)))
        for key,title in (("settings","桌宠设置"),("gallery","更换桌宠")):
            tab=Tile(top,title,lambda k=key:self.present(k),98,35)
            tab.pack(side="left",padx=(0,u(6)))
            self.tabs[key]=tab
        self.progress=self.label(top,"",13,GREEN,True)
        self.progress.pack(side="right",padx=u(5))
        self.rule(self)
        footer=tk.Frame(self,bg=PAPER)
        footer.pack(side="bottom",fill="x",padx=u(18),pady=(u(10),u(12)))
        self.visible=Tile(footer,"显示桌宠",self.toggle,120,37)
        self.visible.pack(side="right")
        self.current=self.label(footer,"",14,GREEN,True)
        self.current.pack(anchor="w",pady=(0,u(1)))
        self.note=self.label(footer,"",12,MUTED)
        self.note.configure(textvariable=self.status)
        self.note.pack(anchor="w")
        self.rule(self,"bottom")
        self.view=tk.Canvas(self,bg=PAPER,highlightthickness=0,bd=0)
        self.view.pack(fill="both",expand=True)
        self.pages={k:tk.Frame(self.view,bg=PAPER) for k in self.tabs}
        self.controls(self.pages["settings"])
        self.collection(self.pages["gallery"])
        self.window=self.view.create_window(u(18),u(10),anchor="nw")
        self.view.configure(scrollregion=(0,0,u(510),u(298)))
        self.bind("<MouseWheel>",self.wheel)
        self.bind("<Escape>",lambda _:self.destroy())
        self.bind("<FocusIn>",self.reveal,add="+")
        self.protocol("WM_DELETE_WINDOW",self.destroy)
        self.place_over(pet.app,518,425)
        self.sync()
        self.present(page)
        self.grab_set()
        # A queued owner Unmap can withdraw a newly created transient on Windows
        # just after restoring a minimized workbench. Check after native messages.
        self.restore_job=self.after(40,self.check_owner)

    def check_owner(self):
        self.restore_job=None
        if self.pet.app.winfo_viewable() and not self.winfo_ismapped():
            self.present()

    def rule(self,parent,side="top"):
        tk.Frame(parent,bg=LINE,height=1).pack(fill="x",side=side,padx=self.px(18))

    def wheel(self,e):
        if self.view.winfo_height()<self.px(298):
            self.view.yview_scroll(-int(e.delta/120),"units")

    def reveal(self,e):
        if e.widget is self or e.widget.winfo_toplevel() is not self:return
        if self.view.winfo_height()>=self.px(298):return
        if not str(e.widget).startswith(str(self.view)+"."):return
        y=e.widget.winfo_rooty()-self.view.winfo_rooty()
        if y<0 or y+e.widget.winfo_height()>self.view.winfo_height():
            self.view.yview_moveto(max(0,self.view.canvasy(y)-8)/self.px(298))

    def present(self,page=None):
        if page:
            self.page=page
            for k,tab in self.tabs.items():tab.set(active=k==page)
            self.view.itemconfigure(self.window,window=self.pages[page])
            self.view.yview_moveto(0)
        self.deiconify()
        self.lift()
        self.focus_force()

    def destroy(self):
        if self.restore_job is not None:self.after_cancel(self.restore_job)
        self.pet.flush()
        if self.pet.dialog is self:self.pet.dialog=None
        super().destroy()

    def collection(self,box):
        self.cards={}
        for i,role in enumerate(ORDER):
            card=Tile(box,"",lambda k=role:self.pick(k),154,125,card=True)
            card.grid(row=i//3,column=i%3,padx=(0,self.px(10) if i%3!=2 else 0),
                      pady=(0,self.px(8) if i<3 else 0))
            self.cards[role]=card
        self.caption=self.label(box,"",12,MUTED)
        self.caption.grid(row=2,column=0,columnspan=3,sticky="w",pady=(self.px(4),0))

    def controls(self,box):
        u=self.px
        def row(title):
            f=tk.Frame(box,bg=PAPER,width=u(482),height=u(36))
            f.pack_propagate(False)
            f.pack()
            self.label(f,title,13,MUTED).pack(side="left",padx=(u(3),u(14)))
            return f
        f=row("互动模式")
        self.modes={}
        for mode,name in (("normal","普通模式"),("crazy","疯狂模式")):
            tile=Tile(f,name,lambda k=mode:self.pet.set_mode(k),93,31)
            tile.pack(side="left",padx=(0,u(5)))
            self.modes[mode]=tile
        self.pin=Tile(f,"保持置顶",lambda:self.pet.change(top=not self.cfg["top"]),102,31)
        self.pin.pack(side="right")
        f=row("桌宠大小")
        self.sizes={}
        for size in self.pet.sizes:
            tile=Tile(f,size,lambda k=size:self.pet.change(size=k),60,31)
            tile.pack(side="left",padx=(0,u(5)))
            self.sizes[size]=tile
        self.reset=Tile(f,"回到右下角",lambda:self.pet.change(xy=None),102,31)
        self.reset.pack(side="right")
        self.sliders={}
        for key,name,lo,hi in (("hz","疯狂速度",MIN_HZ,MAX_HZ),("depth","按压深度",70,115),
                              ("bounce","回弹力度",50,130)):
            f=row(name)
            slider=Slider(f,lo,hi,lambda val,k=key:self.adjust(k,val))
            slider.pack(side="left")
            value=self.label(f,"",13,GREEN,True)
            value.pack(side="right",padx=u(7))
            self.sliders[key]=(slider,value)
        self.thumbs={}
        for slot,title in (("body","当前角色"),("hand","共用手掌")):
            f=row(title)
            f.configure(height=u(47))
            self.thumbs[slot]=self.label(f,"")
            self.thumbs[slot].pack(side="left",padx=u(4))
            Tile(f,"移除",lambda k=slot:self.clear(k),102,31).pack(side="right")
            Tile(f,"更换图片",lambda k=slot:self.choose(k),94,31).pack(side="right",padx=u(6))

    @property
    def cfg(self):
        return self.pet.cfg

    def adjust(self,key,val):
        if key!="hz":key=self.cfg["mode"]+"_"+key
        self.pet.change(continuous=True,**{key:val})

    def choose(self,slot,role=None):
        path=filedialog.askopenfilename(parent=self,title="选择透明 PNG",filetypes=[("PNG 图片","*.png")])
        if path:self.load(slot,path,role)

    def clear(self,slot):
        if self.pet.surface:self.pet.hide()
        self.load(slot,"")

    def load(self,slot,path,role=None):
        key=(role or self.cfg["role"]) if slot=="body" else "hand"
        if path:
            try:self.gallery.layer(key,path)
            except CATCH:
                self.status.set("请用本地静态透明 PNG，最长边 8192 像素。")
                return False
        else:
            self.gallery.images.pop(key,None)
        for small in (True,False):self.preview_cache.pop((key,small),None)
        values={key:path}
        if role:values["role"]=role
        return self.pet.change(**values)

    def hint(self):
        if not self.cfg[self.cfg["role"]]:tip="先为当前伙伴选择一张透明 PNG。"
        elif not self.cfg["hand"]:tip="再到桌宠设置添加共用手掌，即可显示。"
        elif not design.motion_allowed():tip="Windows 已关闭动画，将以静态接触代替。"
        else:tip=("悬停连续摸头，移开回弹" if self.cfg["mode"]=="crazy" else "轻点摸头，长按连续摸")+" · 自动保存"
        self.status.set(self.pet.problem or tip)

    def picture(self,role,small=False):
        key=(role,small)
        stamp=self.cfg[role]
        cached=self.preview_cache.get(key)
        if cached and cached[0]==stamp:return cached[1]
        try:
            im=self.gallery.layer(role,self.cfg[role])
            result=ImageTk.PhotoImage(thumbnail(im,self.px(39 if small else 82)),master=self)
        except CATCH:
            result=None
        self.preview_cache[key]=stamp,result
        return result

    def sync(self):
        cfg=self.cfg
        role=cfg["role"]
        mode=cfg["mode"]
        showing=self.pet.surface is not None
        self.visible.set(title="隐藏桌宠" if showing else "显示桌宠",active=not showing,
                         icon="hide" if showing else "show")
        self.current.configure(text=("当前 · " if showing else "已隐藏 · ")+self.gallery.name(role))
        n=sum(bool(cfg[k]) for k in ORDER)
        self.progress.configure(text=f"我的伙伴  {n}/{len(ORDER)}")
        self.caption.configure(text="点击空位添加透明 PNG。手掌图片在桌宠设置里单独选择。")
        for k,tile in self.cards.items():
            photo=self.picture(k)
            tile.set(title=self.gallery.name(k) if photo else "添加伙伴",picture=photo,active=k==role)
        for k,tile in self.sizes.items():tile.set(active=k==cfg["size"])
        for k,tile in self.modes.items():tile.set(active=k==mode)
        self.pin.set(active=cfg["top"])
        for k,(slider,label) in self.sliders.items():
            val=cfg[k if k=="hz" else mode+"_"+k]
            slider.set(val,k!="hz" or mode=="crazy")
            label.configure(text=f"{val} 次 / 秒" if k=="hz" else f"{val}%")
        for key,widget in self.thumbs.items():
            photo=self.picture(role if key=="body" else "hand",True)
            widget.configure(image=photo or "",text="" if photo else "未选择")
            widget.photo=photo
        self.hint()

    def toggle(self):
        self.pet.display(self.pet.surface is None)

    def pick(self,role):
        if self.picture(role) is None:
            self.choose("body",role)
        else:
            self.pet.change(role=role)
