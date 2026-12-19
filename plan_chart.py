"""Planning paper, with independent hit targets and axis-free marker labels."""
from tkinter import font
import core, priority, actions
from desk_art import CREAM, GREEN, MUTED, INK, RULE

REGIONS=[
    ("重要且不紧急","计划安排","#f8eedb","#805e26"),
    ("重要且紧急","优先处理","#fae8e0","#8f4533"),
    ("一般且不紧急","适当安排","#eef1e4","#52673d"),
    ("一般且紧急","委托或简化","#e7eff0","#3b626a")]


def shorten(face,value,limit):
    value=" ".join(value.split())
    if len(value)<=60 and face.measure(value)<=limit:return value
    part=value[:min(60,limit//6)]
    while part and face.measure(part+"…")>limit:part=part[:-1]
    return part+"…"


def draw(a):
    from desk import Desk
    c=a.quad_canvas
    if not c.winfo_exists():return
    c.delete("all")
    c.hot=None
    w,h=c.winfo_width(),c.winfo_height()
    if w<150 or h<138:return
    x0,y0,x1,y1=a.quad_bounds=(48,14,w-15,h-42)
    mx,my=(x0+x1)/2,(y0+y1)/2
    size=13 if w<780 else 16
    face=a.desk.family
    head=max(56,int(a.winfo_fpixels("1i")*.48),size*3+15)
    for idx,(title,hint,paper,ink) in enumerate(REGIONS):
        right,top=idx%2==1,idx<2
        x,u=(mx+3,x1) if right else (x0,mx-3)
        y,v=(y0,my-3) if top else (my+3,y1)
        Desk.rounded(c,(x,y,u,v),14,paper)
        c.create_line((x+u)/2,y+12,(x+u)/2,v-12,fill=CREAM,dash=(2,6))
        c.create_line(x+12,(y+v)/2,u-12,(y+v)/2,fill=CREAM,dash=(2,6))
        group=[t for t in a.quad_tasks if t["status"]!="已完成"
               and (t["urgency"]>=50)==right and (t["importance"]>=50)==top]
        doing=sum(t["status"]=="进行中" for t in group)
        late=sum(core.is_overdue(t) for t in group)
        ty=y+size+2 if top else v-2*size-6
        line=title+"  ·  "+hint if u-x>size*12 else title
        c.create_text((x+u)/2,ty,text=line,fill=ink,font=(face,-size,"bold"),tags="area_title")
        c.create_text((x+u)/2,ty+size+5,
                      text=f"待处理 {len(group)-doing}    进行中 {doing}    逾期 {late}",
                      fill=ink,font=(face,-max(11,size-2)),tags="area_title")
    c.create_line(x0-3,my,x1,my,fill="#c4c8b2",dash=(5,5))
    c.create_line(mx,y0,mx,y1+3,fill="#c4c8b2",dash=(5,5))
    c.create_line(x0-4,y1+4,x0-4,y0-3,arrow="last",width=1.5,fill="#859273")
    c.create_line(x0-4,y1+4,x1+5,y1+4,arrow="last",width=1.5,fill="#859273")
    c.create_text(mx,y1+23,text="紧急程度",font=(face,-size,"bold"),fill=GREEN)
    c.create_text(x0-27,my,text="重要程度",angle=90,font=(face,-size,"bold"),fill=GREEN)
    a.quad_groups={}
    if not a.quad_tasks:
        Desk.rounded(c,(mx-114,my-24,mx+114,my+24),15,CREAM)
        c.create_text(mx,my,text="当前分类暂无事项",fill=MUTED,font=(face,-size))
        return
    nodes=priority.clusters(a.quad_tasks,a.quad_bounds,head)
    reserved=[(x-16,y-16,x+16,y+16) for x,y,_ in nodes]
    label_face=font.Font(root=c,family=face,size=-size)
    for x,y,items in nodes:
        ids=[t["id"] for t in items]
        first=ids[0]
        a.quad_groups[first]=items
        tag=f"qtask:{first}"
        grouped=len(items)>1
        color=GREEN if grouped else a.chart_colors.get(items[0]["kind"],MUTED)
        label=f"×{len(items)}" if grouped else str(a.quad_numbering[first])
        c.create_oval(x-15,y-15,x+15,y+15,fill=color,outline=CREAM,width=2,
                      tags=("quad_dot",tag,"quad_dot_oval",*(f"ring:{k}" for k in ids)))
        c.create_text(x,y,text=label,fill=a.marker_text(color),
                      font=(face,-max(8,min(13,43//len(label))),"bold"),tags=("quad_dot",tag))
        if len(nodes)>60:continue
        # Never cover a neighbour or a region heading just to fit another title.
        left,right=(x0,mx) if x<mx else (mx,x1)
        for direction in (1,-1):
            room=int(min(155,right-x-27 if direction==1 else x-left-27))
            if room<58:continue
            name=shorten(label_face,items[0]["title"] if not grouped else f"{len(items)} 个事项",room)
            edge=x+direction*20
            l,r=sorted((edge,edge+direction*label_face.measure(name)))
            if any(l-4<R and r+4>L and y-13<B and y+13>T for L,T,R,B in reserved):continue
            c.create_text(edge,y,text=name,font=label_face,fill=INK if not grouped else GREEN,
                          anchor="w" if direction==1 else "e",tags=(tag,"marker_label"))
            reserved.append((l,y-12,r,y+12))
            break
    a._on_quad_select()


def hover(a,event=None):
    from desk import Desk
    c=a.quad_canvas
    key=a._quadrant_item_task_id(event) if event and not a.quad_drag else None
    if getattr(c,"hot",None)==key:return
    c.hot=key
    c.delete("peek")
    c.configure(cursor="hand2" if key else "arrow")
    group=a.quad_groups.get(key)
    if not group:return
    t=group[0]
    x,y,u,v=c.coords(f"ring:{key}")
    w=min(300,c.winfo_width()-18)
    left=max(8,min(c.winfo_width()-w-8,event.x-w/2))
    top=y-77 if y>85 else v+8
    # Prefer the less crowded side of a point. The hint never takes its click.
    def overlap(candidate):
        return len(c.find_overlapping(left,candidate,left+w,candidate+66))
    if y>85 and v+78<c.winfo_height() and overlap(v+8)<overlap(top):
        top=v+8
    face=font.Font(root=c,family=a.desk.family,size=-15,weight="bold")
    title=shorten(face,t["title"] if len(group)==1 else f"{len(group)} 个事项 · 点击展开",int(w-28))
    detail=(t["kind"]+"  ·  "+core.cycles.plan(t)) if len(group)==1 else "先选一项，再拖动它调整位置"
    for dx,dy,color in ((1,3,"#d3cbb6"),(0,0,CREAM)):
        c.addtag_withtag("peek",Desk.rounded(c,(left+dx,top+dy,left+w+dx,top+66+dy),11,color,RULE))
    c.create_text(left+13,top+20,text=title,font=face,fill=GREEN,anchor="w",tags="peek")
    c.create_text(left+13,top+45,text=shorten(face,detail,int(w-28)),font=(a.desk.family,-14),
                  anchor="w",fill=INK,tags="peek")


def menu(a,event,tree=False):
    if tree:
        item=a.quad_side_tree.identify_row(event.y)
        if not item:return
        key=int(item)
    else:
        key=a._quadrant_item_task_id(event)
        if not key:return
        hover(a)
        items=a.quad_groups[key]
        if len(items)>1:return a._pick_group(items)
    a.quad_side_tree.selection_set(str(key))
    actions.menu(a,core.get_task(a.conn,key),event.x_root,event.y_root)
