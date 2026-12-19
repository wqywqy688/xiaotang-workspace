"""Workspace navigation and small, interruptible Tk transitions."""
import ctypes
import sys
from time import perf_counter
import tkinter as tk
import design
import prompts

PRIMARY=("today","month","board","cycles","memo","all")
PARENTS={"list":"today","todos":"today","theme":"preferences","calendar":"month","quadrant":"board",
         "daily":"cycles","settings":"preferences","categories":"preferences"}
DURATION={"picker":150,"dismiss":100,"tip":120,"form_change":155,"page":145,"open":180,"close":140,"drawer":225,"hide":195,"hover":115,"press":70,"month":140}

def animate(owner,key,kind,paint,done=None):
    jobs=owner.__dict__.setdefault("_motion",{})
    prior=jobs.pop(key,None)
    if prior:owner.after_cancel(prior)
    start=perf_counter()
    duration=DURATION[kind] if design.motion_allowed() else 0
    def tick():
        if not owner.winfo_exists():return
        frame_start=perf_counter()
        ratio=min(1,(frame_start-start)*1000/duration) if duration else 1
        paint(1-(1-ratio)**3)
        if ratio<1:
            delay=16
            if kind in ("drawer","hide"):
                # Use clock deadlines, never queue catch-up frames after a slow paint.
                elapsed=(frame_start-start)*1000
                deadline=min(duration,(int((elapsed+2)*.06)+1)*1000/60)
                delay=max(3,round(deadline-(perf_counter()-start)*1000)-2)
            jobs[key]=owner.after(delay,tick)
        else:
            jobs.pop(key,None)
            if done:done()
    tick()

def reveal(w):
    if not design.motion_allowed():return
    animate(w,"opacity","open",lambda v:w.attributes("-alpha",.84+.16*v))
    def cleanup(e):
        if e.widget is w:
            for job in tuple(w._motion.values()):w.after_cancel(job)
            w._motion.clear()
    w.bind("<Destroy>",cleanup,add="+")

def close(w):
    if getattr(w,"_exiting",False):return "break"
    w._exiting=True
    if not design.motion_allowed():w.destroy()
    else:
        alpha=float(w.attributes("-alpha"))
        animate(w,"opacity","close",lambda v:w.attributes("-alpha",alpha-.18*v),w.destroy)
    return "break"

def guard(w,read):
    """Only user-authored fields participate. Exclude live urgency previews."""
    w.read_input=read
    w.initial_input=read()
    def cancel(e=None):
        if getattr(w,"_exiting",False):return "break"
        if read()!=w.initial_input and not prompts.askyesno("放弃修改","当前内容尚未保存。确定放弃修改并关闭？",parent=w):
            return "break"
        return close(w)
    w.protocol("WM_DELETE_WINDOW",cancel)
    w.bind("<Escape>",cancel)
    w.bind("<Alt-Left>",cancel)
    w.cancel_edit=cancel

def form_data(w):
    fields=("title_var","kind_var","status_var","source_var","location_var","due_date_var",
            "due_time_var","remind_var","span_start_var","span_end_var","span_color_var",
            "start_time","repeat","until","forever","finish_time","month_num","day_num","mode","minutes","repeat_time_var")
    return (tuple(x.get() for x in getattr(w,"week",[])),tuple(getattr(w,k).get() for k in fields if hasattr(w,k)),
            w.importance_control.get(),w.urgency_control.get() if w.mode.get()=="manual" else None,
            w.notes_text.get("1.0","end-1c"))

def outside(w,finish):
    def click(e):
        if not (0<=e.x_root-w.winfo_rootx()<w.winfo_width() and 0<=e.y_root-w.winfo_rooty()<w.winfo_height()):
            finish()
            return "break"
    w.bind("<ButtonPress-1>",click,add="+")
    w.bind("<Alt-Left>",lambda e:finish())

def windows_back(a):
    """Tk 8.6 has no portable XBUTTON binding. Chain the native Windows handler."""
    if sys.platform!="win32":return
    from ctypes import wintypes
    api=ctypes.windll.comctl32
    ptr=ctypes.c_size_t
    result=ctypes.c_ssize_t
    proc=ctypes.WINFUNCTYPE(result,wintypes.HWND,wintypes.UINT,ptr,result,ptr,ptr)
    api.DefSubclassProc.argtypes=[wintypes.HWND,wintypes.UINT,ptr,result]
    api.DefSubclassProc.restype=result
    api.SetWindowSubclass.argtypes=[wintypes.HWND,proc,ptr,ptr]
    api.RemoveWindowSubclass.argtypes=[wintypes.HWND,proc,ptr]
    @proc
    def dispatch(hwnd,msg,wp,lp,ident,ref):
        if (msg==0x319 and ((lp>>16)&0xfff)==1) or (msg==0x20b and wp>>16==1):
            a.after_idle(a.back)
            return 1
        if msg==0x82:api.RemoveWindowSubclass(hwnd,dispatch,ident)
        return api.DefSubclassProc(hwnd,msg,wp,lp)
    a._back_proc=dispatch
    for hwnd in (ctypes.windll.user32.GetParent(a.winfo_id()),a.desk.winfo_id()):
        api.SetWindowSubclass(hwnd,dispatch,719,0)

class Navigation:
    def setup_navigation(self):
        self.trail=[]
        self._started=False
        self.scroll_memory={}
        self.bind("<Alt-Left>",self.back)
        self.bind("<Escape>",self.escape)
        self.after_idle(lambda:windows_back(self))

    def escape(self,e=None):
        if self.desk.moving:
            self.desk.cancel_move()
        elif getattr(self,"quad_drag",None):
            self._cancel_drag()
        elif self.drawer.visible or self.current_view not in PRIMARY:
            self.back()
        elif self.current_view=="board" and self.desk.coordinate:
            import core
            self.desk.coordinate=False
            core.set_setting(self.conn,"board.coordinate","0")
            self.desk.draw()
        else:self.desk.highlight(None)
        return "break"

    def back(self,e=None):
        modal=self.grab_current()
        if modal and modal.winfo_toplevel()!=self:
            modal.winfo_toplevel().event_generate("<Escape>")
        elif self.drawer.visible:
            self.drawer.hide()
        elif self.trail:
            self.show_view(self.trail.pop(),remember=False)
        elif self.current_view not in PRIMARY:
            self.show_view(PARENTS.get(self.current_view,"today"),remember=False)
        return "break"

    def navigate(self,name):
        if name=="today":
            from datetime import date
            self.desk.select_day(date.today())
        if self.current_view==name:
            return
        self.show_view(name)

    def remember_view(self,name,remember):
        prev=self.current_view
        if self._started and name!=prev:
            # Re-entering the settings root via the gear or reminder panel leaves
            # its child. Never put the just-dismissed child on the way back out.
            if remember and name=="preferences" and prev in ("theme","categories"):
                if self.trail and self.trail[-1]=="preferences":
                    self.trail.pop()
            elif remember:
                if name in self.trail:
                    self.trail=self.trail[:self.trail.index(name)]
                self.trail.append(prev)
                self.trail=self.trail[-16:]
            if self.drawer.visible or self.drawer.fraction:self.drawer.hide(immediate=True,remember=False)
            self.quad_drag=None
        self._started=True
