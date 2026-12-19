from tkinter import font

FAMILIES = ("Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","SimHei")
SPACE = (4,8,12,16,24)
TYPE = dict(caption=8,control=9,body=10,heading=14)
RADIUS = 0  # native ttk borders
SKIN_VERSION = 1
ICONS = dict(new="+",prev="‹",next="›")

def font_family(root):
    owner=root._root()
    if hasattr(owner,"_family"):
        return owner._family
    available = set(font.families(root))
    owner._family = next((f for f in FAMILIES if f in available),"TkDefaultFont")
    return owner._family

def configure(style,family,accent,surface,text,hover,border,disabled,error):
    style.layout("Segment.TRadiobutton",style.layout("TButton"))
    style.configure("Segment.TRadiobutton",padding=(SPACE[1],SPACE[0]),
        font=(family,TYPE["control"]),borderwidth=1,bordercolor=border,background=surface,
        foreground=text,focuscolor=accent)
    style.map("Segment.TRadiobutton",
        background=[("selected",accent),("active",hover)],
        foreground=[("disabled",disabled),("selected",surface)],
        focuscolor=[("selected",surface)])
    style.map("TEntry",bordercolor=[("invalid",error),("focus",accent)])
    style.configure("Empty.TLabel",foreground=disabled,background=surface)

def scroll_form(top,surface,auto_hide=False):
    import tkinter as tk
    from tkinter import ttk
    canvas = tk.Canvas(top,bg=surface,highlightthickness=0)
    scroll = ttk.Scrollbar(top,command=canvas.yview)
    scroll.pack(side="right",fill="y")
    horizontal=ttk.Scrollbar(top,orient="horizontal",command=canvas.xview)
    def horizontal_range(start,end):
        if float(end)-float(start)<0.999:
            horizontal.pack(side="bottom",fill="x",before=canvas)
        else:
            horizontal.pack_forget()
        horizontal.set(start,end)
    def vertical_range(start,end):
        if auto_hide:
            if float(end)-float(start)>=.999:scroll.pack_forget()
            elif not scroll.winfo_manager():scroll.pack(side="right",fill="y",before=canvas)
        scroll.set(start,end)
    canvas.configure(yscrollcommand=vertical_range,xscrollcommand=horizontal_range)
    canvas.pack(fill="both",expand=True)
    form = tk.Frame(canvas,bg=surface)
    window = canvas.create_window(16,12,anchor="nw",window=form)
    def fit(event):
        width,height = form.winfo_reqwidth()+32,form.winfo_reqheight()+24
        canvas.configure(width=width,height=height,scrollregion=(0,0,width,height))
    form.bind("<Configure>",fit)
    canvas.bind("<Configure>",lambda e:canvas.itemconfigure(window,width=max(form.winfo_reqwidth(),e.width-32)))
    top.bind("<MouseWheel>",lambda e:canvas.yview_scroll(-int(e.delta/120),"units") if not isinstance(e.widget,tk.Text) else None)
    def reveal(event):
        if event.widget.winfo_toplevel()!=top:
            return
        y=event.widget.winfo_rooty()-canvas.winfo_rooty()
        if y<0 or y+event.widget.winfo_height()>canvas.winfo_height():
            canvas.yview_moveto((canvas.canvasy(y)-36)/max(1,form.winfo_reqheight()+24))
    top.bind("<FocusIn>",reveal,add="+")
    return form

import tkinter as tk
from tkinter import ttk
from datetime import datetime

def date_field(parent,variable,width=12):
    field = ttk.Entry(parent,textvariable=variable,width=width)
    def validate(event):
        raw = variable.get().strip().replace("/", "-")
        try:
            if raw:
                datetime.strptime(raw,"%Y-%m-%d")
            field.state(["!invalid"])
        except ValueError:
            field.state(["invalid"])
    field.bind("<FocusOut>",validate)
    return field

def badge(parent,text,bg,fg,bold=False):
    return tk.Label(parent,text=text,bg=bg,fg=fg,
        font=(font_family(parent),TYPE["caption"],"bold" if bold else "normal"),padx=5,pady=2)

def card(parent,surface,border,urgent=False):
    return tk.Frame(parent,bg=surface,highlightbackground=border,highlightthickness=2 if urgent else 1)

def panel(parent,title,heading,columns,surface,accent):
    w=tk.Toplevel(parent)
    w.title(title)
    w.transient(parent)
    w.configure(bg=surface)
    w.geometry(f"620x400+{max(0,parent.winfo_rootx()+(parent.winfo_width()-620)//2)}+{max(0,parent.winfo_rooty()+(parent.winfo_height()-400)//2)}")
    w.minsize(510,280)
    old=parent.grab_current()
    def close(event=None):
        w.destroy()
        if old and old.winfo_exists():
            old.grab_set()
    w.protocol("WM_DELETE_WINDOW",close)
    w.bind("<Escape>",close)
    w.close=close
    tk.Label(w,text=heading,fg=accent,bg=surface,font=(font_family(w),11,"bold"),anchor="w").pack(fill="x",padx=16,pady=12)
    w.actions=tk.Frame(w,bg=surface)
    w.actions.pack(side="bottom",fill="x",padx=16,pady=12)
    ttk.Button(w.actions,text="关闭",command=close,style="Secondary.TButton").pack(side="right")
    frame=tk.Frame(w,bg=surface)
    frame.pack(fill="both",expand=True,padx=16)
    import wood_ui
    tree=w.tree=ttk.Treeview(frame,style="Paper.Treeview",columns=[c[0] for c in columns],show="headings",selectmode="browse")
    for key,width in columns:
        tree.heading(key,text=key)
        tree.column(key,width=width,minwidth=70,stretch=True,anchor="center" if "程度" in key else "w")
    wood_ui.auto_bar(frame,tree)
    tree.pack(fill="both",expand=True)
    w.grab_set()
    tree.focus_set()
    return w

def history(parent,task,rows,surface,accent):
    w=panel(parent,"状态历史",task["title"][:22],[("变更时间",230),("原状态",140),("新状态",140)],surface,accent)
    for stamp,before,after in rows:
        w.tree.insert("","end",values=(stamp,before.replace("待办","待处理"),after.replace("待办","待处理")))
    if not rows:
        w.tree.insert("","end",values=("暂无状态变更记录","—","—"))
    tk.Label(w.actions,bg=surface,fg=accent,text="已保存的变更 · 最新在前").pack(side="left")
    return w

def picker(parent,items,choose,edit,surface,accent):
    w=panel(parent,"密集事项",f"附近共有 {len(items)} 条事项",[("事项",310),("重要程度",125),("紧急程度",125)],surface,accent)
    for task in items:
        w.tree.insert("","end",iid=str(task["id"]),values=(task["title"],task["importance"],task["urgency"]))
    preview=tk.Label(w,bg=surface,fg=accent,anchor="w",justify="left",wraplength=555,height=2)
    preview.pack(side="bottom",fill="x",before=w.tree.master,padx=16)
    titles={str(t["id"]):t["title"] for t in items}
    def show_title(event):
        if w.tree.selection():
            preview.configure(text=titles[w.tree.selection()[0]])
    w.tree.bind("<<TreeviewSelect>>",show_title)
    first=w.tree.get_children()[0]
    w.tree.selection_set(first)
    w.tree.focus(first)
    def finish(editing=False):
        if not w.tree.selection():
            return
        key=int(w.tree.selection()[0])
        w.close()
        choose(key)
        if editing:
            edit(key)
    ttk.Button(w.actions,text="选中并返回",style="Primary.TButton",command=finish).pack(side="left")
    ttk.Button(w.actions,text="编辑",command=lambda:finish(True),style="Secondary.TButton").pack(side="left",padx=8)
    w.tree.bind("<Return>",lambda e:finish())
    w.tree.bind("<Double-1>",lambda e:finish(True))
    return w

def widgets(style,UI_FONT,TEAL,WHITE,TEXT,HOVER_BG,BORDER,DISABLED_FG,RED,TEAL2,HEADING_BG,SELECT_BG,HEADING_ACTIVE_BG,INPUT_BG,SCALE_TROUGH):
    style.configure(".", font=(UI_FONT, 10))
    style.configure("TButton",background=WHITE,foreground=TEXT,bordercolor=BORDER,focuscolor=TEAL,font=(UI_FONT, 10), padding=(10, 7))
    style.configure(
        "Primary.TButton", background=TEAL, foreground=WHITE,
        font=(UI_FONT, 10, "bold"), padding=(14, 8), borderwidth=0,
    )
    style.map(
        "Primary.TButton",
        background=[("active", TEAL2), ("pressed", TEAL2)],
        foreground=[("disabled", DISABLED_FG)],
    )
    style.configure(
        "Secondary.TButton", background=WHITE, foreground=TEXT,
        bordercolor=BORDER, padding=(10, 6), font=(UI_FONT, 10),
    )
    style.map("Secondary.TButton", background=[("active", HOVER_BG)])
    style.configure("Small.TButton",width=-4, font=(UI_FONT, 9), padding=(8, 4))
    style.map("Small.TButton",background=[("pressed",SELECT_BG),("active",HOVER_BG)],foreground=[("disabled",DISABLED_FG)])
    style.configure("Danger.TButton", foreground=RED)
    style.configure("Treeview", font=(UI_FONT, 10), rowheight=32, background=WHITE,
                    fieldbackground=WHITE, foreground=TEXT, borderwidth=0)
    style.configure("Treeview.Heading", font=(UI_FONT, 10, "bold"), foreground=TEXT,
                    background=HEADING_BG, relief="flat", padding=(8, 7))
    style.map("Treeview", background=[("selected", SELECT_BG)], foreground=[("selected", TEXT)])
    style.map("Treeview.Heading", background=[("active", HEADING_ACTIVE_BG)])
    style.configure("TEntry", fieldbackground=INPUT_BG, padding=(6, 5))
    style.configure("TCombobox", fieldbackground=INPUT_BG, padding=(4, 3))
    style.configure("Horizontal.TScale", troughcolor=SCALE_TROUGH, background=TEAL)


def fit_title(label,text):
    face = font.Font(root=label,font=label.cget("font"))
    def resize(event):
        limit = event.width-6
        lo,hi=0,min(len(text),150)
        if len(text)<=hi and face.measure(text)<=limit:
            value=text
        else:
            while lo<hi:
                mid=(lo+hi+1)//2
                if face.measure(text[:mid]+"…")<=limit:
                    lo=mid
                else:
                    hi=mid-1
            value=text[:lo]+"…"
        if label.cget("text")!=value:
            label.configure(text=value)
    label.bind("<Configure>",resize,add="+")

def motion_allowed():
    import ctypes
    try:
        enabled=ctypes.c_int()
        return bool(ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(enabled),0) and enabled.value)
    except AttributeError:
        return False

def fade(window):
    from flow import reveal
    reveal(window)

def viewport(root,bg):
    canvas=tk.Canvas(root,bg=bg,highlightthickness=0,width=1,height=1)
    root.rowconfigure(0,weight=1)
    root.columnconfigure(0,weight=1)
    canvas.grid(row=0,column=0,sticky="nsew")
    pane=tk.Frame(canvas,bg=bg)
    item=canvas.create_window(0,0,window=pane,anchor="nw")
    h=ttk.Scrollbar(root,orient="horizontal",command=canvas.xview)
    v=ttk.Scrollbar(root,command=canvas.yview)
    canvas.configure(xscrollcommand=h.set,yscrollcommand=v.set)
    def resize(event=None):
        w,hgt=root.winfo_width(),root.winfo_height()
        if root.current_view=="month":
            h.grid_remove()
            v.grid_remove()
            canvas.xview_moveto(0)
            canvas.yview_moveto(0)
            canvas.itemconfigure(item,width=w,height=hgt)
            canvas.configure(scrollregion=(0,0,w,hgt))
            return
        need_x=w<1040 or (hgt<660 and w<1060)
        need_y=hgt<660 or (w<1040 and hgt<680)
        if need_x:h.grid(row=1,column=0,sticky="ew")
        else:h.grid_remove()
        if need_y:v.grid(row=0,column=1,sticky="ns")
        else:v.grid_remove()
        width,height=max(1040,canvas.winfo_width()),max(660,canvas.winfo_height())
        canvas.itemconfigure(item,width=width,height=height)
        canvas.configure(scrollregion=(0,0,width,height))
    pane.reflow=resize
    canvas.bind("<Configure>",resize)
    return pane
