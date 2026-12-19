"""Per-pixel alpha on a no-activate Windows tool window. All calls stay on the Tk thread."""
import ctypes as C
from ctypes import wintypes as W
from types import SimpleNamespace

U=C.WinDLL("user32",use_last_error=True)
G=C.WinDLL("gdi32",use_last_error=True)
MM=C.WinDLL("winmm")
P=C.c_void_p

def api(lib,name,result,*args):
    f=getattr(lib,name)
    f.restype=result
    f.argtypes=args
    return f

position=api(U,"SetWindowPos",W.BOOL,P,P,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
update=api(U,"UpdateLayeredWindow",W.BOOL,P,P,P,P,P,P,W.DWORD,P,W.DWORD)
create_dc=api(G,"CreateCompatibleDC",P,P)
make_dib=api(G,"CreateDIBSection",P,P,P,W.UINT,P,P,W.DWORD)
select=api(G,"SelectObject",P,P,P)
delete=api(G,"DeleteObject",W.BOOL,P)
free_dc=api(G,"DeleteDC",W.BOOL,P)
monitor_at=api(U,"MonitorFromPoint",P,W.POINT,W.DWORD)
cursor_pos=api(U,"GetCursorPos",W.BOOL,C.POINTER(W.POINT))
window_at=api(U,"WindowFromPoint",P,W.POINT)
monitor_info=api(U,"GetMonitorInfoW",W.BOOL,P,P)

class Monitor(C.Structure):
    _fields_=[("cb",W.DWORD),("bounds",W.RECT),("work",W.RECT),("flags",W.DWORD)]

def workarea(point=None):
    info=Monitor()
    info.cb=C.sizeof(info)
    m=monitor_at(W.POINT(*(point or (0,0))),2)
    if not monitor_info(m,C.byref(info)):
        raise C.WinError(C.get_last_error())
    r=info.work
    return r.left,r.top,r.right,r.bottom

def bounded(xy,wh):
    w,h=wh
    x,y=xy
    l,t,r,b=workarea((x+w//2,y+h//2))
    return max(l,min(r-w,x)),max(t,min(b-h,y))

# Dedicated window class, owned by this process. Only native mouse messages
# for this window are dispatched. No Tk calls in the Win32 callback.
K=C.WinDLL("kernel32",use_last_error=True)
PROC=C.WINFUNCTYPE(C.c_ssize_t,P,W.UINT,C.c_size_t,C.c_ssize_t)
default=api(U,"DefWindowProcW",C.c_ssize_t,P,W.UINT,C.c_size_t,C.c_ssize_t)
create=api(U,"CreateWindowExW",P,W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,
           C.c_int,C.c_int,C.c_int,C.c_int,P,P,P,P)
destroy=api(U,"DestroyWindow",W.BOOL,P)
capture=api(U,"SetCapture",P,P)
show=api(U,"ShowWindow",W.BOOL,P,C.c_int)
module=api(K,"GetModuleHandleW",P,W.LPCWSTR)(None)
name="XiaotangWorkspacePet"
windows={}
registered=False

class Class(C.Structure):
    _fields_=[("style",W.UINT),("proc",PROC),("extra",C.c_int),("window",C.c_int),
              ("instance",P),("icon",P),("cursor",P),("background",P),
              ("menu",W.LPCWSTR),("name",W.LPCWSTR)]

@PROC
def dispatch(hwnd,msg,wp,lp):
    surface=windows.get(hwnd)
    if surface is not None:
        if msg==0x21:return 3  # MA_NOACTIVATE
        if msg==0x201:capture(hwnd)
        if msg==0x200 and not wp&1:return 0
        action={0x201:"press",0x200:"move",0x202:"release",0x205:"menu",
                0x215:"cancel_drag",0x10:"hide",0x7e:"reposition"}.get(msg)
        if action:
            x=surface.xy[0]+C.c_short(lp&65535).value
            y=surface.xy[1]+C.c_short((lp>>16)&65535).value
            surface.defer(action,SimpleNamespace(x_root=x,y_root=y))
            if msg==0x202:U.ReleaseCapture()
            return 0
    return default(hwnd,msg,wp,lp)

def register():
    global registered
    if registered:return
    cursor=api(U,"LoadCursorW",P,P,P)(None,32649)
    wc=Class(0,dispatch,0,0,module,None,cursor,None,None,name)
    if not U.RegisterClassW(C.byref(wc)):raise C.WinError(C.get_last_error())
    registered=True

class Surface:
    def __init__(self,owner,wh,point,top):
        self.dc=self.bitmap=self.old=self.hwnd=None
        self.owner=owner
        self.events=[]
        self.pending=None
        self.precise=False
        try:
            register()
            w,h=self.wh=wh
            self.xy=bounded(point,wh)
            # WS_EX_NOACTIVATE | LAYERED | TOOLWINDOW, WS_POPUP
            self.hwnd=create(0x08080080,name,"小棠桌宠",0x80000000,*self.xy,w,h,None,None,module,None)
            if not self.hwnd:raise C.WinError(C.get_last_error())
            windows[self.hwnd]=self
            self.top=top
            self.dc=create_dc(None)
            self.bits=P()
            info=(W.LONG*11)(40,w,-h,32*65536+1)
            self.bitmap=make_dib(self.dc,C.byref(info),0,C.byref(self.bits),None,0)
            if not self.dc or not self.bitmap or not self.bits:
                raise C.WinError(C.get_last_error())
            self.old=select(self.dc,self.bitmap)
            self.dim=W.SIZE(w,h)
            self.origin=W.POINT(0,0)
            self.alpha=(C.c_ubyte*4)(0,0,255,1)
            self.visible=False
            self.pending=owner.app.after(15,self.drain)
        except Exception:
            self.close()
            raise

    def defer(self,action,event):
        if action=="move" and self.events and self.events[-1][0]=="move":
            self.events.pop()
        self.events.append((action,event))

    def precision(self,active):
        # Balance the Windows timer-resolution request over this burst only.
        if active and not self.precise:
            self.precise=MM.timeBeginPeriod(1)==0
        elif not active and self.precise:
            MM.timeEndPeriod(1)
            self.precise=False

    def pointer(self):
        pt=W.POINT()
        if not cursor_pos(C.byref(pt)):return None
        x,y=pt.x-self.xy[0],pt.y-self.xy[1]
        if not (0<=x<self.wh[0] and 0<=y<self.wh[1]):return None
        if window_at(pt)!=self.hwnd:return None
        return x,y

    def drain(self):
        # One outstanding callback owns input, long press, animation and settling.
        self.pending=None
        try:
            self.dispatch_events()
            if self.owner.surface is self:
                self.owner.advance()
        finally:
            if self.hwnd and self.owner.surface is self:
                self.pending=self.owner.app.after(self.owner.delay(),self.drain)

    def dispatch_events(self):
        events,self.events=self.events,[]
        for action,event in events:
            if self.owner.surface is not self:return
            callback=getattr(self.owner,action)
            if action in ("hide","reposition","cancel_drag"):callback()
            else:callback(event)

    def replace(self,wh,point,top,pixels):
        """Keep the single HWND, including across size changes. Swap the DIB atomically."""
        if self.wh==wh:
            self.blit(pixels)
        else:
            w,h=wh
            bits=P()
            info=(W.LONG*11)(40,w,-h,32*65536+1)
            bitmap=make_dib(self.dc,C.byref(info),0,C.byref(bits),None,0)
            if not bitmap:raise C.WinError(C.get_last_error())
            saved=self.bitmap,self.bits,self.wh,self.dim,self.xy
            if not select(self.dc,bitmap):
                delete(bitmap)
                raise C.WinError(C.get_last_error())
            self.bitmap,self.bits,self.wh,self.dim,self.xy=bitmap,bits,wh,W.SIZE(w,h),bounded(point,wh)
            try:
                self.blit(pixels)
            except Exception:
                self.bitmap,self.bits,self.wh,self.dim,self.xy=saved
                select(self.dc,self.bitmap)
                delete(bitmap)
                raise
            delete(saved[0])
        self.top=top
        self.move(point)

    def move(self,point):
        self.xy=bounded(point,self.wh)
        position(self.hwnd,-1 if self.top else -2,*self.xy,0,0,0x11)
        # SetWindowPos(HWND_TOPMOST) also raises an already pinned pet. Keep the
        # dialog above it without taking keyboard focus from the current control.
        dialog=self.owner.dialog
        if self.top and dialog and dialog.winfo_ismapped():
            position(int(dialog.wm_frame(),16),-1,0,0,0,0,0x13)

    def paint(self,im):
        if im.size!=self.wh:
            raise ValueError("桌宠画布尺寸不匹配")
        # The desktop compositor expects premultiplied BGRA, not a colour key.
        self.blit(im.convert("RGBa").tobytes("raw","BGRa"))

    def blit(self,pixels):
        if len(pixels)!=self.dim.cx*self.dim.cy*4:raise ValueError("桌宠帧尺寸不匹配")
        C.memmove(self.bits,pixels,len(pixels))
        pt=W.POINT(*self.xy)
        if not update(self.hwnd,None,C.byref(pt),C.byref(self.dim),self.dc,
                      C.byref(self.origin),0,self.alpha,2):
            raise C.WinError(C.get_last_error())
        if not self.visible:
            self.visible=True
            show(self.hwnd,4)
            self.move(self.xy)

    def close(self):
        self.precision(False)
        if self.old:select(self.dc,self.old)
        if self.bitmap:delete(self.bitmap)
        if self.dc:free_dc(self.dc)
        self.dc=self.bitmap=self.old=None
        if self.pending is not None:
            self.owner.app.after_cancel(self.pending)
            self.pending=None
        if self.hwnd:
            windows.pop(self.hwnd,None)
            destroy(self.hwnd)
            self.hwnd=None
