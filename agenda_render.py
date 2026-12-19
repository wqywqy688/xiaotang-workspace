"""Paint a measured portable card. No database, Tk window or screen capture."""
from functools import lru_cache
from math import cos, pi, sin
from random import Random
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from agenda_layout import WIDTH as W, font, runs
from agenda_snapshot import NAMES
import desk_art as art

INK = "#28221e"
GREEN = "#244115"
MUTED = "#736f62"
PAPER = "#fcf3e6"
NOTE = {"淡黄色": "#ffedb3", "淡绿色": "#dfedc5", "淡粉色": "#ffdbd2",
        "淡蓝色": "#d8eaf6", "淡紫色": "#e8def5"}


def lettering(d, x, y, value, size, face="body", color=INK, stroke=0, align="left"):
    parts = [(font(name, size), text) for name, text in runs(value, face)]
    width = sum(f.getlength(t) for f,t in parts)
    if align == "right":
        x -= width
    elif align == "center":
        x -= width / 2
    for f, text in parts:
        _, a, _, b = f.getbbox(text)
        d.text((round(x), round(y - (a+b)/2)), text, color, font=f, stroke_width=stroke)
        x += f.getlength(text)
    return x


@lru_cache(maxsize=1)
def grain():
    # Directional relief from deterministic noise. The preview and output use identical fibres.
    rng = Random(125)
    raw = Image.frombytes("L", (W, 528), rng.randbytes(W*528))
    fibres = raw.filter(ImageFilter.GaussianBlur(.96))
    coarse = raw.resize((W//3,176)).resize(raw.size,Image.Resampling.BICUBIC)
    return ImageChops.subtract(fibres, ImageChops.offset(coarse,2,2), scale=7.8, offset=128)


def texture(im):
    tile = grain().convert("RGB")
    for y in range(0, im.height, tile.height):
        box = (0,y,im.width,min(im.height, y+tile.height))
        piece = tile.crop((0,0,im.width,box[3]-y))
        im.paste(ImageChops.add(im.crop(box), piece, offset=-128), (0,y))


@lru_cache(maxsize=1)
def wood():
    # Flip at grain boundaries rather than stretching vertically.
    original = art.source("maple.jpg")
    return ImageOps.fit(original, (W, 855), Image.Resampling.LANCZOS)


def shadow(im, mask, xy, blur, opacity, rgb=(88,46,6)):
    pad = round(blur*2)
    alpha = ImageOps.expand(mask, pad).filter(ImageFilter.GaussianBlur(blur))
    alpha = alpha.point(lambda p: round(p*opacity))
    x, y = xy[0]-pad, xy[1]-pad
    im.paste(rgb, (x,y,x+alpha.width,y+alpha.height), alpha)


@lru_cache(maxsize=1)
def crown():
    im = Image.new("RGBA",(W,482))
    bar = Image.new("RGB",(W-40,225),"#595c25")
    glow = Image.linear_gradient("L").resize(bar.size)
    bar.paste("#3e4517",(0,0,*bar.size),glow.point(lambda p:p//2))
    texture(bar)
    mask = Image.new("L",bar.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,bar.width-1,bar.height-1),34,255)
    im.paste(bar,(20,23),mask)
    d = ImageDraw.Draw(im)
    lettering(d, 646,108,"小棠   /   随身日程",62,"body","#fffdf8",1,"center")
    return im


def surface(height):
    im = Image.new("RGB",(W,height))
    tile = wood()
    flip = ImageOps.flip(tile)
    for j, y in enumerate(range(0,height,tile.height)):
        im.paste(flip if j%2 else tile,(0,y))
    d = ImageDraw.Draw(im)
    mask = Image.new("L",(W//3,height//3))
    ImageDraw.Draw(mask).rounded_rectangle((6,7,W//3-8,height//3-8),13,166)
    im.paste("#512409",(0,0,W,height),mask.filter(ImageFilter.GaussianBlur(4)).resize(im.size))
    im.paste(crown(), (0,0), crown())
    d.rounded_rectangle((20,194,W-20,height-30),34,PAPER,"#fffdf6",3)
    return im


def ornaments(im):
    leaf = Image.new("L",(520,430))
    pen = ImageDraw.Draw(leaf)
    pen.line((56,260,220,194,490,0),150,9)
    for x,y,angle in [(0,268,-31),(96,223,-55),(126,226,-11),(224,156,-65),
                      (245,163,-6),(305,84,-58),(330,95,8),(360,54,-33),
                      (271,254,-45),(387,186,-40),(420,176,54),(304,266,-66)]:
        a = angle*pi/180
        pen.polygon([(x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a))
                     for u,v in ((0,0),(49,-21),(106,-13),(140,0),(74,22),(42,18))],215)
    shadow(im,leaf,(794,1),10,.27,(64,36,9))
    bloom = art.source("agenda_blossom.png").resize((402,278),Image.Resampling.LANCZOS)
    shadow(im,bloom.getchannel("A"),(13,30),17,.30,(64,40,1))
    im.paste(bloom,(37,0),bloom)


def checkbox(d, x, cy, checked, size=54):
    y = round(cy-size/2)
    color = GREEN if checked else INK
    d.rounded_rectangle((x,y,x+size,y+size),9,outline=color,width=3)
    if checked:
        d.line([(x+9,y+size//2),(x+20,y+size-11),(x+size+3,y-2)],GREEN,6,joint="curve")


def heading(im, block):
    y = block.top
    d = ImageDraw.Draw(im)
    kind = NAMES.index(block.title)
    color = GREEN if kind != 3 else "#914916"
    d.rounded_rectangle((64,y,W-58,y+block.height),26,
                        "#dfe1bf" if kind != 3 else "#f5debf")
    pic = art.icon(("calendar","todo","daily","clock")[kind],88,color)
    im.paste(pic,(104,y+20),pic)
    if kind == 0:
        for x in (132,148,164):
            for b in (68,85):
                d.rounded_rectangle((x-4,y+b-4,x+4,y+b+4),2,fill=color)
    lettering(d,232,y+64,block.title,71,"bold",color)
    lettering(d,W-96,y+66,block.label,51,"date",color,0,"right")


def pin(im, x, y):
    mask = Image.new("L",(60,110))
    ImageDraw.Draw(mask).ellipse((8,0,52,102),245)
    shadow(im,mask,(x-57,y-8),14,.53)
    d = ImageDraw.Draw(im)
    for dx, dy, radius in ((-11,39,26),(-5,24,15),(0,0,26)):
        for r in range(radius,0,-1):
            t = 1-r/radius
            u,v = x+dx+round(t*10),y+dy-round(t*13)
            a = round(85*t) + (24 if dy == 0 else 0)
            d.ellipse((u-r,v-r,u+r,v+r),fill=(min(255,171+a),min(252,103+a),min(222,34+a)))
    d.arc((x-24,y-24,x+24,y+24),233,324,fill="#ffe3b8",width=3)


def note(im, block):
    w,h = 960,block.height-173
    color = NOTE.get(block.label,NOTE["淡黄色"])
    card = Image.new("RGBA",(w,h))
    d = ImageDraw.Draw(card)
    d.polygon([(0,0),(w,0),(w,h-49),(w-30,h-29),(w-53,h-6),(w-90,h),(0,h)],color)
    d.line((2,1,w-4,1),"#fff6cf",3)
    for i in range(46):
        d.line((w-90+i,h-1-i,w-46+i,h-48),(210+i,169+i,93+i*2),2)
    y = 96
    for line in block.lines:
        cy = y+line.height//2
        if line.checked is not None:
            checkbox(d,44,cy,line.checked,46)
        x = 116 if line.style == "list" else 49
        end = lettering(d,x,cy,line.text,62,"hand",MUTED if line.checked else INK,
                        int(line.style == "memo_title"))
        if line.checked:
            d.line((x,cy,end,cy),MUTED,3)
        y += line.height
    if len(block.lines) == 1:
        d.arc((342,h-109,690,h-32),195,341,fill=INK,width=3)
    # Fine botanical pen mark in the clear margin, never over the note text.
    for dx,dy in ((57,-45),(-29,-37)):
        for side in (-1,1):
            d.line([(826+round(dx*i/30 + side*8*sin(pi*i/30)),
                     h-70+round(dy*i/30 + side*9*sin(pi*i/30)*(1 if dx>0 else -1)))
                    for i in range(31)],GREEN,2)
        d.line((824,h-50,827,h-71,826+dx*.78,h-70+dy*.78),GREEN,2)
    angle = min(3.4, 3600/h)
    card = card.rotate(angle,Image.Resampling.BICUBIC,expand=True)
    x,y = (W-card.width)//2,block.top+64
    shadow(im,card.getchannel("A"),(x-7,y+24),17,.4)
    im.paste(card,(x,y),card)
    pin(im,W//2-3,y+21)


def draw_row(d, block, next_row, node):
    y = block.top
    normal = block.title == NAMES[0]
    cy = y + (65 if normal else 60)
    if block.lines[0].style == "empty":
        lettering(d,112,cy,block.lines[0].text,44,"body",MUTED)
        return
    if next_row and next_row.kind == "row":
        d.line((75,y+block.height-1,W-78,y+block.height-1),"#cec6ad",2)
    if normal:
        if next_row and next_row.kind == "row":
            d.line((355,cy,355,next_row.top+65),"#617340",3)
        label = "续" if block.continued else block.label
        lettering(d,111,cy,label,57 if ":" in label else 49,"serif",MUTED if block.checked else INK,1)
        d.ellipse((342,cy-13,368,cy+13),GREEN if node else PAPER,"#4c642c",3)
    elif not block.continued:
        checkbox(d,115,cy,block.checked)
    else:
        lettering(d,118,cy,"续",40,"body",MUTED)
    x = 444 if normal else 229
    top = cy-40
    for line in block.lines:
        center = top+line.height//2
        main = line.style == "title"
        color = MUTED if block.checked else INK if main else "#676654"
        end = lettering(d,x,center,line.text,56 if main else 39 if line.style=="detail" else 43,
                        "body",color,int(main))
        if block.checked and main and line.text:
            d.line((x-2,center,end+5,center),MUTED,3)
        top += line.height


def render(page, snapshot, *, pdf=False, count=1):
    im = surface(page.height)
    d = ImageDraw.Draw(im)
    ornaments(im)
    for i,b in enumerate(page.blocks):
        y = b.top
        if b.kind == "date":
            big = 151
            while font("date",big).getlength(b.title)>640:
                big -= 1
            end = lettering(d,103,y+160,b.title,big,"date",INK,1)
            lettering(d,end+32,y+201,b.label,50,"serif",INK,1)
            if b.continued:
                lettering(d,W-92,y+58,"续页",36,"body",MUTED,align="right")
            d.line((72,y+273,W-72,y+273),"#a3a67c",3)
        elif b.kind == "heading":
            heading(im,b)
        elif b.kind == "row":
            draw_row(d,b,page.blocks[i+1] if i+1<len(page.blocks) else None,b.featured)
        elif b.kind == "memo":
            note(im,b)
        elif b.kind == "empty":
            lettering(d,W//2,y+70,b.title,47,"body",MUTED,align="center")
    bottom = page.height
    if snapshot.options.timestamp or pdf:
        d.line((72,bottom-139,W-72,bottom-139),"#666b44",3)
        if snapshot.options.timestamp:
            stamp = snapshot.generated.strftime("生成于 %Y年%m月%d日  %H:%M")
            lettering(d,W-72,bottom-90,stamp,39,"serif",INK,0,"right")
        if pdf or count>1:
            lettering(d,75,bottom-90,f"{page.number} / {count}",35,"serif",MUTED)
    texture(im)
    return im
