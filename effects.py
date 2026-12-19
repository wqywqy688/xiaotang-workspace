"""Visual states for canvas hit areas, kept separate from keyboard focus."""
from functools import lru_cache
from PIL import Image,ImageTk,ImageDraw
import flow

@lru_cache(maxsize=72)
def tint(width,height,nav,danger,alpha):
    image=Image.new("RGBA",(width,height))
    rgb=(220,90,70) if danger else (255,252,234) if nav else (123,163,92)
    ImageDraw.Draw(image).rounded_rectangle((0,0,width-1,height-1),min(15,height//3),fill=rgb+(alpha,))
    return image

def highlight(d,index,pressed=False,keyboard=False):
    if getattr(d,"tip_job",None):
        d.after_cancel(d.tip_job)
        d.tip_job=None
    d.delete("focus")
    d.delete("tip")
    d.active=index
    d.configure(cursor="hand2" if index is not None else "")
    if index is None or index>=len(d.regions):return
    box,fn,name=d.regions[index]
    x,y,u,v=box
    nav=y<103*d.g.s
    if keyboard:
        mark=d.rounded(box,14*d.g.s,"","#dbefb9" if nav else "#769655",2)
        d.addtag_withtag("focus",mark)
    else:
        mark=d.create_image(x,y,anchor="nw",tags="focus")
        def update(progress):
            if d.active!=index or not d.type(mark):return
            alpha=(62 if pressed else 36) if nav else (67 if pressed else 33)
            image=tint(max(1,u-x),max(1,v-y),nav,name in ("关闭","删除","删除分类"),round(alpha*(.45+.55*progress)))
            d.tint_image=ImageTk.PhotoImage(image,master=d)
            d.itemconfigure(mark,image=d.tint_image)
        flow.animate(d,"tint","press" if pressed else "hover",update)
    if not pressed and name in ("搜索","提醒","设置","最小化","关闭","最大化","添加","更多","上月","下月","切月","黄历"):
        def tooltip():
            d.tip_job=None
            if d.active!=index:return
            title={"提醒":"消息与提醒","搜索":"搜索 · Ctrl+F","最大化":"还原" if d.app.state()=="zoomed" else "最大化"}.get(name,name)
            tw=18+len(title)*15
            tx=max(5,min((x+u-tw)/2,d.winfo_width()-tw-5))
            ty=v+7 if v+45<d.winfo_height() else y-40
            for dx,dy,color in [(2,3,"#cabba4"),(0,0,"#fffcf2")]:
                d.addtag_withtag("tip",d.rounded((tx+dx,ty+dy,tx+tw+dx,ty+32+dy),10,color))
            d.create_text(tx+tw/2,ty+16,text=title,fill="#35462b",font=(d.family,-14),tags="tip")
        d.tip_job=d.after(450,tooltip)

def slide(d,tag,kind):
    # Move the new canvas items only. The navigation and background stay fixed.
    y=0
    def paint(v):
        nonlocal y
        offset=round(6*(1-v))
        if y!=offset:d.move_items(tag,0,offset-y)
        y=offset
    flow.animate(d,"page",kind,paint)
