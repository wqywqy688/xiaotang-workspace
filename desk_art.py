"""Desk artwork and reusable scale-aware geometry. This module draws no text."""
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFilter,ImageOps
from math import cos,sin,pi
ROOT=Path(__file__).with_name("assets")
INK="#292824"
SAGE="#DFE5D5"
GREEN="#567244"
HOVER="#465F36"
NAV="#687657"
CREAM="#FBF8F2"
MUTED="#77756E"
RULE="#DEDAD2"
NOTE="#FFEB91"
SHADOW=(71,39,13,94)
RADIUS=22
GAP=18
MOTION=150
FONT="Microsoft YaHei UI"


def install_window_icon(root):
    """Use one native-resolution icon for a Windows taskbar or title bar."""
    import tkinter as tk
    from PIL import ImageTk

    # Tk's Windows ICO loader can upscale the smallest frame even at 150% DPI.
    # iconphoto copies the pixels, so no live photo or native handle is needed.
    target = round(root.winfo_fpixels("1i") * 32 / 96)
    try:
        with Image.open(ROOT / "app.ico") as icon:
            sizes = sorted(icon.ico.sizes())
            size = next((s for s in sizes if s[0] >= target), sizes[-1])
            image = icon.ico.getimage(size)
            root.iconphoto(False, ImageTk.PhotoImage(image, master=root))
    except (OSError, ValueError, tk.TclError):
        # Missing artwork must not prevent the desk from opening.
        return


@lru_cache(maxsize=10)
def source(name):
    with Image.open(ROOT/name) as im:return im.copy()

def place(im,name,x,y,w,h=None):
    pic=source(name)
    h=h or w*pic.height/pic.width
    pic=pic.resize((round(w),round(h)),Image.Resampling.LANCZOS)
    im.paste(pic,(round(x),round(y)),pic)

class Geometry:
    def __init__(self,w,h):
        self.w,self.h=w,h
        s=self.s=min(w/1584,h/990)
        self.nav=(22*s,20*s,w-22*s,99*s)
        self.right=min(w*.315,475*s)
        self.cx=w-self.right*.58
        self.x=46*s
        self.x2=w-self.right-36*s
        self.y=145*s
        self.y2=h-74*s
        self.add=(self.x2-254*s,self.y+40*s,self.x2-34*s,self.y+102*s)
        self.cal=(self.cx-228*s,150*s,456*s)
        self.memo=(self.cx-200*s,h-426*s,400*s)
        self.sections=[]
        start=280*s
        height=self.y2-37*s-start
        self.row=(height-(159+GAP*2)*s)/7
        for count in (4,2,1):
            end=start+53*s+count*self.row
            self.sections.append((self.x+38*s,start,self.x2-34*s,end))
            start=end+GAP*s

@lru_cache(maxsize=2)
def sheet(w,h,home,surface_panel=False,cycles=True,memo=True):
    g=Geometry(w,h)
    s=g.s
    base=ImageOps.fit(source("maple.jpg"),(w,h),method=Image.Resampling.BILINEAR)
    place(base,"branch.png",w-390*s,0,390*s)
    def surface(box,r,fill,offset,blur,edge=None,shade=SHADOW):
        x,y,u,v=map(round,box)
        pad=max(1,round((blur*3+offset)*s))
        mask=Image.new("L",(u-x+2*pad,v-y+2*pad))
        ImageDraw.Draw(mask).rounded_rectangle((pad,pad,u-x+pad,v-y+pad),round(r*s),fill=shade[3])
        base.paste(shade[:3],(x-pad-round(offset*s*.35),y-pad+round(offset*s),x-pad-round(offset*s*.35)+mask.width,y-pad+round(offset*s)+mask.height),mask.filter(ImageFilter.GaussianBlur(s*blur)))
        ImageDraw.Draw(base).rounded_rectangle((x,y,u,v),round(r*s),fill=fill,outline=edge,width=max(1,round(s)))
    surface(g.nav,RADIUS,NAV,8,10,"#859073")
    place(base,"blossom.png",60*s,29*s,60*s)
    if surface_panel:surface((32*s,135*s,w-32*s,h-31*s),26,CREAM,12,17,"#fffefa")
    if home:
        surface((g.x,g.y,g.x2,g.y2),RADIUS,CREAM,14,17,"#fffefa")
        surface(g.add,28,GREEN,5,4,"#48633a",(56,39,8,72))
        d=ImageDraw.Draw(base)
        for x,y,u,v in (g.sections if cycles else g.sections[:2]):
            d.rounded_rectangle((x,y,u,v),14*s,outline=RULE,width=max(1,round(s)))
            d.rounded_rectangle((x,y,u,y+52*s),14*s,fill=SAGE)
            d.rectangle((x,y+25*s,u,y+52*s),fill=SAGE)
        place(base,"stand.png",*g.cal)
        if memo:place(base,"memo.png",*g.memo)
    return base

@lru_cache(maxsize=100)
def icon(key,size,color):
    # Normalized 32-unit strokes, downsampled for clean Windows edges.
    q=4
    im=Image.new("RGBA",(32*q,32*q))
    d=ImageDraw.Draw(im)
    def points(a):return [round(v*q) for v in a]
    def line(*v):d.line(points(v),color,8,joint="curve")
    def rect(x,y,u,v):d.rounded_rectangle(points((x,y,u,v)),2*q,outline=color,width=8)
    def oval(x,y,u,v):d.ellipse(points((x,y,u,v)),outline=color,width=8)
    if key=="today":
        line(1,16,16,3,31,16);line(5,13,5,29,13,29,13,20,19,20,19,29,27,29,27,13)
    elif key=="calendar":
        rect(3,5,29,29);line(3,13,29,13);line(9,2,9,9);line(23,2,23,9)
    elif key=="quadrant":
        for x in (2,18):
            for y in (2,18):rect(x,y,x+11,y+11)
    elif key=="memo":
        line(4,3,28,3,28,22,21,29,4,29,4,3);line(21,29,21,22,28,22)
        for y in (10,16):line(9,y,23,y)
    elif key=="search":oval(3,3,23,23);line(20,20,30,30)
    elif key=="bell":
        line(3,25,6,21,7,12,9,8,13,5,19,5,23,8,25,12,26,21,29,25,3,25)
        line(16,2,16,5);line(13,28,16,30,19,28)
    elif key=="settings":
        oval(11,11,21,21)
        coords=[]
        for i in range(8):
            for a,r in ((-.5,11),(-.25,11),(-.17,15),(.17,15),(.25,11)):
                angle=(i+a)*pi/4
                coords.extend([16+cos(angle)*r,16+sin(angle)*r])
        line(*coords,*coords[:2])
    elif key=="info":
        oval(2,2,30,30)
        line(16,8,16,10)
        line(13,14,16,14,16,23)
        line(13,23,19,23)
    elif key=="backup":
        oval(3,3,29,11)
        for y in (15,24):
            line(3,y-8,3,y,5,y+2,11,y+4,21,y+4,27,y+2,29,y,29,y-8)
    elif key=="items":
        for y in (6,16,26):
            line(2,y,5,y+3,10,y-3)
            line(14,y,30,y)
    elif key=="todo":rect(3,3,29,29);line(8,15,14,21,25,9)
    elif key=="daily":
        for angle in [10,190]:d.arc(points((3,3,29,29)),angle,angle+150,fill=color,width=8)
        line(21,9,28,10,28,3);line(4,29,4,22,11,23)
    elif key=="bolt":line(20,2,6,19,16,19,13,30,27,12,17,12,20,2)
    elif key=="clock":oval(3,3,29,29);line(16,7,16,16,22,20)
    elif key=="cup":
        line(3,12,23,12,22,21,19,25,8,25,4,21,3,12)
        line(23,13,28,13,29,17,27,20,23,20)
        line(2,29,26,29)
        for x in (8,14,20):line(x,8,x-1,5,x+1,2)
    elif key=="plus":line(3,16,29,16);line(16,3,16,29)
    elif key=="min":line(5,16,27,16)
    elif key=="max":rect(6,6,26,26)
    elif key=="restore":rect(5,10,22,27);line(10,10,10,5,27,5,27,22,22,22)
    elif key=="close":line(6,6,26,26);line(6,26,26,6)
    elif key=="prev":line(21,5,10,16,21,27)
    elif key=="next":line(11,5,22,16,11,27)
    elif key=="check":line(4,16,13,25,28,6)
    return im.resize((size,size),Image.Resampling.LANCZOS)
