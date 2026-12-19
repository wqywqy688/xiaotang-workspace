"""Offline artwork for the desk. No source images, UI text or task data."""
from PIL import Image,ImageDraw,ImageFilter,ImageOps,ImageChops
from pathlib import Path
import math,random
from math import sin,cos,pi
random.seed(18)
OUT=Path(__file__).parent/"assets"
S=2
def point(box):return tuple(round(x*S) for x in box)
def blank(w,h):return Image.new("RGBA",point((w,h)))
def rect(im,box,color,r=0,outline=None,w=1):
    ImageDraw.Draw(im).rounded_rectangle(point(box),int(S*r),fill=color,outline=outline,width=max(1,int(w*S)))
def oval(im,box,c):ImageDraw.Draw(im).ellipse(point(box),c)
def line(im,coords,color,width=1):ImageDraw.Draw(im).line(point(coords),fill=color,width=max(1,round(width*S)),joint="curve")
def poly(im,coords,col):ImageDraw.Draw(im).polygon(point(coords),fill=col)
def shadow(im,box,r,blur,off=(0,6),color=(69,31,6,100)):
    lay=Image.new('RGBA',im.size)
    rect(lay,box,color,r)
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(S*blur)),point(off))
def grad(im,box,colors,r=0,horiz=False):
    x,y,u,v=point(box)
    strip=Image.new("RGB",(len(colors),1) if horiz else (1,len(colors)))
    strip.putdata([tuple(bytes.fromhex(c)) for c in colors])
    mask=Image.new("L",(u-x,v-y))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,u-x-1,v-y-1),round(r*S),fill=255)
    im.paste(strip.resize(mask.size,Image.Resampling.BILINEAR),(x,y),mask)
def wood():
    W,H=3400,2250
    def grain(x,y,k):
        return Image.effect_noise((x,y),k).resize((W,H),Image.Resampling.BICUBIC)
    g=grain(20,H,8)
    for x,y,k in [(65,1080,6),(340,1650,4),(7,100,5),(W,H,3),(6,22,3)]:
        g=ImageChops.add(g,grain(x,y,k),1,-128)
    def warp(x,y):
        return (x,y+10*sin(.004*x+.007*y)+3*sin(.012*x+.021*y)+17*sin(.003*x-.009*y))
    mesh=[]
    for x in range(0,W,50):
        for y in range(0,H,50):
            mesh.append(((x,y,x+50,y+50),sum([warp(*v) for v in [(x,y),(x,y+50),(x+50,y+50),(x+50,y)]],())))
    g=g.transform((W,H),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR,fillcolor=128)
    im=ImageOps.colorize(g,(123,57,20),(255,245,218),(230,189,152),blackpoint=32,whitepoint=200)
    light=Image.new("L",im.size)
    dr=ImageDraw.Draw(light)
    for x,w,k in [(1470,350,34),(2060,530,80),(2640,130,89),(2900,430,65)]:
        dr.polygon([(x,0),(x+w,0),(x+w-1350,2180),(x-1350,2180)],k)
    im.paste((255,244,211),(0,0,W,H),light.filter(ImageFilter.GaussianBlur(58)))
    im.save(OUT/"maple.jpg",quality=94,subsampling=0)
def leaves():
    im=blank(390,310)
    line(im,[407,4,353,64,300,102,242,142,213,166],"#67542a",3)
    line(im,[344,72,361,116,354,145],"#79752c",2)
    def leaf(x,y,dx,dy,half,tint):
        edge=[]
        for side in [1,-1]:
            for j in range(101):
                t=j/100
                z=t**1.12
                cx=x+dx*t-6*sin(pi*t)
                cy=y+dy*t+4*sin(pi*t)
                w=side*half*(sin(pi*t)**.84)*(1.15-.32*t)
                u=cx-dy*w/math.hypot(dx,dy)
                v=cy+dx*w/math.hypot(dx,dy)
                tone=tint+side*11+22*sin(pi*t)+12*t
                col=tuple(int(b+tone) for b in (55,78,1))
                line(im,[cx,cy,u,v],col,2)
                if j%11==0:line(im,[cx,cy,u+dx*.06,v+dy*.06],tuple(c+14 for c in col),.45)
        line(im,[x,y,x+.42*dx-5,y+.42*dy+4,x+dx,y+dy],"#b2ac53",.65)
    for args in [(371,38,-83,-51,22,4),(338,71,-114,-36,29,15),(290,108,-124,2,31,17),(244,142,-88,62,23,29),(286,110,-34,89,21,4),(307,99,13,144,28,23),(355,134,-21,76,17,11),(349,80,59,91,27,11),(361,125,47,2,18,28),(319,87,63,-106,30,35),(235,146,-17,-47,14,1)]:leaf(*args)
    base=blank(390,310)
    sh=blank(390,310)
    sh.paste((70,43,0,95),(0,0,*im.size),im.getchannel("A"))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(13)),(-15,24))
    base.alpha_composite(im)
    base.save(OUT/"branch.png")
def calendar_art():
    im=blank(460,460)
    shadow(im,(30,70,425,408),14,14,(-6,10),(68,28,0,136))
    grad(im,(29,87,426,408),["ca9055","ebba87","9b5e2f"],15)
    grad(im,(29,64,426,397),["e3ad77","f3d09d","d1975c","f2c08b"],15,True)
    for _ in range(620):
        y=random.uniform(75,394)
        x=random.uniform(33,401)
        line(im,(x,y,min(422,x+random.random()*87),y+random.uniform(-.45,.45)),random.choice(["#d99f65","#efc48c","#ebbc88"]),.45)
    shadow(im,(43,47,411,375),21,7,(-2,4))
    for i in (4,2,0):
        rect(im,(44-i/3,45+i,411+i/2,375+i),"#ecd6bd",20,"#fff4df")
    grad(im,(44,45,411,375),["e9d9c4","fbf6ef","fffdf9","fcf7ef","faf4ed"],21)
    rect(im,(44,45,411,375),None,21,"#fffdf9",1.4)
    for j in range(7):
        x=105+j*41
        oval(im,(x-7,53,x+7,68),"#9f815e")
        oval(im,(x-6,55,x+6,67),"#493321")
        shadow(im,(x-4,29,x+5,66),4,3,(3,5))
        grad(im,(x-5,27,x+5,66),["82541f","f7db8e","fffbcc","cc9031","854908"],4,True)
        line(im,[x-3,29,x-1,27,x+3,29],"#fff9d5",1.3)
        line(im,[x-4,55,x+4,55],"#fff4a4",1)
    im.save(OUT/"stand.png")
def paper():
    im=blank(400,350)
    shadow(im,(43,51,353,308),5,14,(-8,10),(70,37,4,125))
    sheet=blank(400,350)
    grad(sheet,(40,44,367,312),["fce17e","ffed99","ffed98","ffea8c","fff4a8"],0)
    mask=Image.new("L",im.size)
    coords=[43,45,357,49,365,258,347,296,317,305,243,310,130,311,41,309]
    ImageDraw.Draw(mask).polygon(point(coords),255)
    sheet.putalpha(mask)
    im.alpha_composite(sheet)
    poly(im,[312,306,337,285,365,258,349,297],"#daa23e")
    poly(im,[313,305,337,282,365,258,355,281,345,294],"#fff8c7")
    line(im,[43,46,356,49],"#fff9c7",1)
    pin=blank(400,350)
    oval(pin,(179,40,224,80),(103,47,6,146))
    im.alpha_composite(pin.filter(ImageFilter.GaussianBlur(9)))
    for j in range(42):
        t=j/42
        x=201+4*t
        y=55-8*t
        r=19*(1-t)
        oval(im,(x-r,y-r,x+r,y+r),tuple(round(a+(b-a)*t**.8) for a,b in zip((186,119,54),(255,239,201))))
    im.save(OUT/"memo.png")
def logo():
    im=blank(64,64)
    for i in range(5):
        angle=i*2*pi/5
        petal=blank(64,64)
        oval(petal,(21,3,43,31),"#f6c8bb")
        oval(petal,(24,3,38,25),"#ffe0d3")
        line(petal,[32,32,31,17],"#ce8471",1)
        im.alpha_composite(petal.rotate(360*i/5,resample=Image.Resampling.BICUBIC))
    oval(im,(27,27,37,37),"#ffedab")
    im.save(OUT/"blossom.png")
    icon=Image.new("RGBA",(256,256))
    ImageDraw.Draw(icon).rounded_rectangle((5,5,250,250),55,fill="#677b53")
    icon.alpha_composite(im.resize((214,214),Image.Resampling.LANCZOS),(21,20))
    icon.save(OUT/"app.png")
    icon.save(OUT/"app.ico",sizes=[(n,n) for n in (16,20,24,32,40,48,64,96,128,256)])
if __name__=="__main__":
    wood();leaves();calendar_art();paper();logo()
