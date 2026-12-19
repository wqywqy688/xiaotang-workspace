"""Shared note body. Preserve the original string, including trailing blank lines."""
import tkinter as tk
from tkinter import font
import desk_art as art

def body(parent,value,color,face,size,open_note=None):
    t=tk.Text(parent,width=1,height=1,bg=color,fg=art.INK,font=(face,-size),
              highlightthickness=0,bd=0,padx=3,pady=1,wrap="word",undo=True,
              spacing2=2,spacing3=2,insertbackground=art.INK)
    t.insert("1.0",value)
    t.mark_set("insert","1.0")
    t.edit_reset()
    if open_note:
        t.configure(state="disabled",cursor="hand2",takefocus=False)
        t.bind("<Button-1>",lambda e:(open_note(),"break")[1])
    def scroll(e):
        t.yview_scroll(-2 if e.delta>0 else 2,"units")
        return "break"
    t.bind("<MouseWheel>",scroll)
    return t

def home(d,value):
    if getattr(d,"memo_body",None):
        d.memo_body.destroy()
        d.memo_body=None
    x,y,w=d.g.memo
    s=d.g.s
    f=font.Font(root=d,family=d.hand,size=-round(49*s))
    if "\n" not in value and f.measure(value)<=268*s:
        return False
    t=d.memo_body=body(d,value,art.NOTE,d.hand,max(15,round(26*s)),d.memo)
    d.create_window(x+65*s,y+85*s,width=270*s,height=163*s,anchor="nw",window=t)
    def thumb(a,b):
        d.delete("thumb")
        if float(b)-float(a)<.999:
            d.create_line(x+338*s,y+(85+163*float(a))*s,x+338*s,y+(85+163*float(b))*s,
                          fill="#bb9542",width=3,tags="thumb")
    t.configure(yscrollcommand=thumb)
    return True
