import tkinter as tk
from tkinter import ttk
import prompts as messagebox
from uuid import uuid4
import json
from functools import lru_cache
from PIL import ImageOps,ImageTk,ImageDraw,Image
import core,desk_art as art,paper,design

COLORS={"淡黄色":"#ffed98","淡绿色":"#deebc7","淡粉色":"#ffd7ce","淡蓝色":"#d3e9f4","淡紫色":"#e6daf4"}
import records
load=records.memos


def save(c,rows):
    with c:
        records.store_memos(c,rows)


def reorder(c,key,target):
    rows=load(c)
    src=next(t for t in rows if t["id"]==key)
    dst=next(t for t in rows if t["id"]==target)
    i=rows.index(dst)
    src["pin"]=dst["pin"]
    rows.remove(src)
    rows.insert(i,src)
    save(c,rows)

@lru_cache(maxsize=24)
def sheet(color,w,h,angle):
    pic=art.source("memo.png").resize((w,h))
    if color!="淡黄色":
        tint=ImageOps.colorize(pic.convert("L"),"#402e22","#fffdf2",COLORS[color],midpoint=230)
        tint.putalpha(pic.getchannel("A"))
        mask=Image.new("L",(w,h),255)
        ImageDraw.Draw(mask).ellipse((w*.455,h*.102,w*.552,h*.212),fill=0)
        pic.paste(tint,(0,0),mask)
    return pic.rotate(angle,resample=2)

def wall(p):
    d=p.d
    p.header("便利贴",lambda:edit(d,None),"＋ 新建便签")
    def choose(v):
        d.color=v
        p.offsets.pop((p.k,'notes'),None)
        d.draw()
    if core.get_setting(p.c,"show.memo","1")!="1":
        p.button(480,170,190,"首页便利贴",d.memo)
    p.combo(255,172,193,["全部颜色"]+list(COLORS),d.color,choose)
    rows=sorted([t for t in load(p.c) if d.color in ("全部颜色",t["color"])],key=lambda t:not t["pin"])
    if not rows:p.text(p.w/2,472,"点击「新建便签」写下第一条备忘",31,b=True,anchor="center")
    pitch=(p.w-140)/3
    visible=p.window("notes",[rows[i:i+3] for i in range(0,len(rows),3)],2,40,218,p.w-80,p.h-234)
    for i,line in enumerate(visible):
        for j,t in enumerate(line):
            x=70+pitch*(j+.5)-220
            y=205+i*356
            key=t["id"]
            pic=ImageTk.PhotoImage(sheet(t["color"],round(440*p.s),round(380*p.s),[2,-2,1][j]),master=d)
            d.images[("memo",i,j)]=pic
            d.create_image(x*p.s,y*p.s,image=pic,anchor="nw")
            p.targets.append((p.box(x+45,y+43,347,292),key))
            op=lambda k=key:edit(d,k)
            p.hit(x+45,y+43,347,292,op,"编辑便签",("note",key))
            color=COLORS[t["color"]]
            p.text(x+81,y+108,("◆ " if t["pin"] else "")+(t["title"] or ("清单" if t["check"] else "随手记")),34,b=True,limit=269,hand=True)
            p.line(x+85,y+134,x+288,y+134)
            if len(t["body"])<=8 and all("\u4e00"<=c<="\u9fff" for c in t["body"]):
                p.text(x+83,y+189,t["body"],26,limit=None,hand=True)
                continue
            body=paper.body(d,t["body"],color,d.hand,max(15,round(24*p.s)),op)
            p.control(body,x+80,y+148,275,143)
            def wheel(e,t=body):
                a,b=t.yview()
                if (a<=0 and e.delta>0) or (b>=1 and e.delta<0):
                    e.x=e.x_root-d.winfo_rootx()
                    e.y=e.y_root-d.winfo_rooty()
                    p.scroll(e)
                else:t.yview_scroll(-2 if e.delta>0 else 2,"units")
                return "break"
            body.bind("<MouseWheel>",wheel)

def edit(d,key="home"):
    a=d.app
    rows=load(a.conn)
    old=next((r for r in rows if (r["home"] if key=="home" else r["id"]==key)),{})
    import form_widgets as ui, wood_ui
    w=tk.Toplevel(a)
    w.withdraw()
    w.overrideredirect(True)
    w.title("编辑便签" if old else "新建便签")
    w.transient(a)
    width=min(830,a.winfo_width()-50,a.winfo_screenwidth()-60)
    height=min(638,a.winfo_height()-60,a.winfo_screenheight()-108)
    x=max(0,min(a.winfo_screenwidth()-width-15,a.winfo_rootx()+(a.winfo_width()-width)//2))
    y=max(0,min(a.winfo_screenheight()-height-80,a.winfo_rooty()+(a.winfo_height()-height)//2))
    w.geometry(f"{width}x{height}+{x}+{y}")
    color=tk.StringVar(w,old.get("color","淡黄色"))
    title=tk.StringVar(w,old.get("title",""))
    pin=tk.BooleanVar(w,old.get("pin",False))
    home=tk.BooleanVar(w,old.get("home",key=="home"))
    check=tk.BooleanVar(w,old.get("check",False))
    def line(side="top"):
        f=tk.Frame(w)
        f.pack(side=side,fill="x",padx=36,pady=10)
        return f
    head=line()
    title_bar=tk.Label(head,text=w.title(),font=(d.family,-28,"bold"),fg="#34512c")
    title_bar.pack(side="left")
    ui.moveable(w,head,title_bar)
    close=tk.Button(head,image=ui.theme(w).icon("close",23),command=lambda:w.cancel_edit(),
                    relief="flat",bd=0,highlightthickness=1,highlightcolor=art.GREEN,cursor="hand2")
    close.pack(side="right",padx=3)
    pin_art=art.source("memo.png").resize((400,350)).crop((180,34,222,76))
    mask=Image.new("L",pin_art.size)
    ImageDraw.Draw(mask).ellipse((2,2,39,39),fill=255)
    pin_art.putalpha(mask)
    w.pin_img=ImageTk.PhotoImage(pin_art,master=w)
    pin_label=tk.Label(w,image=w.pin_img,bd=0)
    pin_label.place(relx=.5,y=8,anchor="n")
    tools=line()
    bottom=line("bottom")
    opts=line("bottom")
    for text,var in [("置顶",pin),("显示在首页",home)]:
        wood_ui.check(opts,text=text,variable=var,font=(d.family,-18)).pack(side="left",padx=6)
    te=tk.Entry(w,textvariable=title,font=(d.hand,-32,"bold"),relief="flat",fg=art.INK)
    te.pack(fill="x",padx=42,pady=7)
    ttk.Separator(w).pack(fill="x",padx=42)
    body=paper.body(w,old.get("body",""),art.NOTE,d.hand,23)
    body.pack(fill="both",expand=True,padx=42,pady=12)
    w.body=body
    w.title_var=title
    def paint(*args):
        bg=COLORS[color.get()]
        for item in [w,head,tools,bottom,opts,te,body,pin_label,*head.winfo_children(),*opts.winfo_children()]:item.configure(bg=bg)
        close.configure(highlightbackground=bg,activebackground=art.SAGE)
        for b in opts.winfo_children():b.configure(highlightbackground=bg,selectcolor=bg)
        for name,b in swatches.items():
            b.configure(bg=bg,highlightbackground=bg)
            b.delete("all")
            b.create_oval(2,2,30,30,fill=COLORS[name],outline=art.GREEN if name==color.get() else "#b6b395",width=2 if name==color.get() else 1)
            if name==color.get():b.create_line(9,16,14,21,24,10,fill=art.GREEN,width=2)
    def toggle(e=None):
        index=body.index("insert linestart")
        first=body.get(index,index+"+2c")
        if first in ("☐ ","☑ "):body.delete(index,index+"+2c")
        body.insert(index,"☐ " if first=="☑ " or first not in ("☐ ","☑ ") else "☑ ")
        body.focus_set()
    mark=ttk.Button(tools,text="切换当前行",command=toggle,style="Small.TButton")
    def choose_mode():
        if not check.get():
            mark.pack_forget()
            return
        mark.pack(side="right")
        body.edit_separator()
        for line in range(1,int(body.index("end-1c").split(".")[0])+1):
            content=body.get(f"{line}.0",f"{line}.end")
            if (content or line==1) and not content.startswith(("☐ ","☑ ")):
                body.insert(f"{line}.0","☐ ")
        body.edit_separator()
        body.focus_set()
    def checklist(event):
        if check.get():
            body.insert("insert","\n☐ ")
            body.see("insert")
            return "break"
    body.bind("<Return>",checklist)
    for txt,val in [("T  文本",False),("☑ 清单",True)]:
        ttk.Radiobutton(tools,text=txt,value=val,variable=check,style="Segment.TRadiobutton",
            command=choose_mode).pack(side="left")
    if check.get():mark.pack(side="right")
    swatches={}
    for name in COLORS:
        b=swatches[name]=tk.Canvas(tools,width=32,height=32,takefocus=True,cursor="hand2",
                                   highlightthickness=1,highlightcolor=art.GREEN)
        b.pack(side="left",padx=5)
        for event in ("<Button-1>","<space>","<Return>"):
            b.bind(event,lambda e,n=name:color.set(n))
        b.bind("<Enter>",lambda e:e.widget.configure(highlightbackground=art.GREEN))
        b.bind("<Leave>",lambda e:e.widget.configure(highlightbackground=COLORS[color.get()]))
    color.trace_add("write",paint)
    paint()
    def store(event=None,convert=False):
        value=body.get("1.0","end-1c")
        if not title.get().strip() and not value.strip() and not old:
            messagebox.showwarning("便签","请输入标题或正文",parent=w)
            return "break"
        r=dict(id=old.get("id") or uuid4().hex,title=title.get(),body=value,color=color.get(),check=check.get(),pin=pin.get(),home=home.get())
        if home.get():
            for t in rows:t["home"]=False
        if old:rows[rows.index(old)]=r
        else:rows.append(r)
        save(a.conn,rows)
        w.destroy()
        d.draw()
        if convert:
            from app import TaskDialog
            dlg=TaskDialog(a)
            dlg.title_var.set(r["title"] or value.strip().split("\n")[0][:60])
            dlg.notes_text.insert("1.0",value)
            a.wait_window(dlg)
            a.refresh_current()
        return "break"
    def remove():
        if messagebox.askyesno("删除便签","确认删除此便签？",parent=w):
            import actions
            actions.removed(a,old['title'] or '便利贴',records.remove_memo(a.conn,old['id']))
            w.destroy()
            d.draw()
    for name,cmd in [("转为事项",lambda:store(convert=True)),("删除",remove)]:
        if old or name!="删除":ttk.Button(bottom,text=name,command=cmd,style="Small.TButton").pack(side="left",padx=4)
    ttk.Button(bottom,text="保存便签",command=store,style="Primary.TButton").pack(side="right")
    ttk.Button(bottom,text="取消",command=w.destroy,style="Secondary.TButton").pack(side="right",padx=10)
    import flow
    flow.guard(w,lambda:(title.get(),body.get("1.0","end-1c"),color.get(),home.get(),pin.get(),check.get()))
    for b in bottom.winfo_children():
        if b.cget("text")=="取消":b.configure(command=w.cancel_edit)
    body.bind("<Control-Return>",store)
    w.bind("<Control-Return>",store)
    w.bind("<Alt-F4>",w.cancel_edit)
    w.deiconify()
    w.lift()
    w.update_idletasks()
    ui.rounded_window(w,19)
    w.grab_set()
    body.focus_force()
    design.fade(w)
    return w
