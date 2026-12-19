"""Shared confirmation and feedback. Escape never commits a destructive action."""
import tkinter as tk
from tkinter import ttk
import design,desk_art as art

def dialog(title,message,parent,confirm=False,alert=False):
    owner=parent.winfo_toplevel()
    previous=owner.grab_current()
    w=tk.Toplevel(owner,bg=art.CREAM)
    if alert or confirm:
        w.configure(highlightthickness=2,highlightbackground="#caa891",highlightcolor="#caa891")
    import form_widgets as ui
    w.overrideredirect(True)
    w.title(title)
    w.transient(owner)
    w.resizable(False,False)
    result=False
    def accept(event=None):
        nonlocal result
        result=True
        w.destroy()
    def cancel(event=None):w.destroy()
    color="#a74936" if alert or confirm else art.GREEN
    face=design.font_family(owner)
    tk.Label(w,text=title,bg=art.CREAM,fg=color,font=(face,-23,"bold")).pack(anchor="w",padx=25,pady=(19,10))
    body=tk.Text(w,width=46,height=1,wrap="word",font=(face,-17),fg=art.INK,bg=art.CREAM,bd=0,highlightthickness=0)
    body.insert("1.0",message)
    body.configure(state="disabled")
    body.pack(fill="x",padx=26)
    bar=tk.Frame(w,bg=art.CREAM)
    bar.pack(fill="x",padx=24,pady=19)
    ok=ttk.Button(bar,text="确认" if confirm else "知道了",command=accept,style="Primary.TButton")
    ok.pack(side="right")
    if confirm:
        no=ttk.Button(bar,text="取消",command=cancel,style="Secondary.TButton")
        no.pack(side="right",padx=8)
        no.focus_set()
    else:w.bind("<Return>",accept)
    w.bind("<Escape>",cancel)
    w.update_idletasks()
    # Windows can report a one-pixel wrapping width before a transient is mapped.
    from tkinter import font
    face=font.Font(root=w,font=body.cget("font"))
    width=max(1,body.winfo_reqwidth()-6)
    lines=0
    for line in str(message).split("\n"):
        lines+=1
        if face.measure(line)>width:
            used=0
            for char in line:
                pixels=face.measure(char)
                if used+pixels>width:
                    lines+=1
                    used=0
                used+=pixels
                if lines>=12:break
        if lines>=12:break
    body.configure(height=12 if lines>=12 else lines+int(lines>1))
    w.update_idletasks()
    x=owner.winfo_rootx()+(owner.winfo_width()-w.winfo_reqwidth())//2
    y=owner.winfo_rooty()+(owner.winfo_height()-w.winfo_reqheight())//2
    w.geometry(f"+{max(0,min(w.winfo_screenwidth()-w.winfo_reqwidth()-20,x))}+{max(0,min(w.winfo_screenheight()-w.winfo_reqheight()-75,y))}")
    w.update_idletasks()
    ui.rounded_window(w,18)
    w.lift()
    w.grab_set()
    (no if confirm else ok).focus_force()
    design.fade(w)
    try:owner.wait_window(w)
    finally:
        if previous and previous.winfo_exists():previous.grab_set()
    return result

def askyesno(title,message,parent):return dialog(title,message,parent,confirm=True)
def showinfo(title,message,parent):dialog(title,message,parent)
def showwarning(title,message,parent):dialog(title,message,parent,alert=True)
showerror=showwarning
