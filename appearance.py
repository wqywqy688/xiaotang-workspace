"""Read-only style preview. The miniature uses local art and contains no user content."""
from PIL import ImageDraw, ImageTk, Image
import desk_art as art
import skins


def miniature():
    # Paint illustrative lines on a copy. The original sheet is shared by the live desk.
    sheet = art.sheet(1056, 660, True).copy()
    g = art.Geometry(*sheet.size)
    brush = ImageDraw.Draw(sheet)
    def mark(x, y, length, height, fill):
        brush.rounded_rectangle((x,y,x+length,y+height),height/2,fill=fill)

    mark(86,33,42,10,art.CREAM)
    mark(172,24,84,30,art.CREAM)
    for index in range(5):
        mark(290+105*index,34,65,9,art.SAGE)
    mark(61,136,69,15,art.GREEN)
    mark(149,140,102,8,art.RULE)
    mark(g.add[0]+30,141,86,7,art.CREAM)
    for (x,y,u,v),count in zip(g.sections,[4,2,1]):
        mark(x+19,y+14,57,7,art.GREEN)
        for i,width in enumerate([168,231,152,113][:count]):
            top=y+35+(i+.5)*g.row
            mark(x+21,top-4,8,8,art.GREEN)
            mark(x+43,top-3,width,6,art.RULE)
    x,y,w=g.cal
    mark(x+w/2-39,y+70,78,8,art.GREEN)
    for j in range(5):
        for i in range(7):
            accent=(i,j)==(4,2)
            px=x+60+i*30
            py=y+106+j*22
            if accent:mark(px-4,py-5,15,15,art.GREEN)
            mark(px,py,7,5,art.CREAM if accent else art.MUTED)
    return sheet


def show(page):
    d=page.d
    width=min(760,page.w-550)
    x=(page.w+350-width)/2
    page.rect(425,249,page.w-500,55,art.SAGE)
    page.text(449,276,"当前主题",26,art.GREEN,True)
    size=(round(width*page.s),round(width*page.s*5/8))
    if getattr(d,"preview_size",None)!=size:
        if not hasattr(d,"preview_base"):
            d.preview_base=miniature()
        d.preview_image=ImageTk.PhotoImage(d.preview_base.resize(size,Image.Resampling.LANCZOS),master=d)
        d.preview_size=size
    page.rect(x-8,328,width+16,width*5/8+16,art.CREAM,12,art.RULE)
    d.create_image(x*page.s,336*page.s,anchor="nw",image=d.preview_image)
    y=336+width*5/8+41
    page.text(x,y,skins.NAME,32,art.INK,True)
    page.rect(x+155,y-20,164,40,art.SAGE,19)
    page.text(x+237,y,"✓ 当前使用中",21,art.GREEN,True,anchor="center")
    page.text(x,y+52,skins.DESCRIPTION,23,art.MUTED)
