"""Isolate Windows input and non-client window behavior from the Tk views."""
import sys


def move_window(root, origin):
    """Let Windows track a real held title drag. Synthetic and remote input can fall back."""
    if sys.platform != "win32":
        return False
    import ctypes as ct
    from ctypes import wintypes as win
    user = ct.windll.user32
    pointer = win.POINT()
    try:
        # Do not enter a modal move loop after a queued mouse-up or on a Tk replay.
        if not user.GetAsyncKeyState(1) & 0x8000 or not user.GetCursorPos(ct.byref(pointer)):
            return False
        hwnd = user.GetParent(win.HWND(root.winfo_id()))
        if not hwnd or not user.IsWindowVisible(hwnd) or user.IsZoomed(hwnd):
            return False
        pos = (pointer.x & 0xffff) | ((pointer.y & 0xffff) << 16)
        # Native tracking starts at the current cursor. Include the first motion
        # without changing Tk's client size or losing the original grab point.
        rect = win.RECT()
        if not user.GetWindowRect(hwnd, ct.byref(rect)):
            return False
        dx, dy = pointer.x-origin[0], pointer.y-origin[1]
        if (dx or dy) and not user.SetWindowPos(hwnd, 0, rect.left+dx, rect.top+dy,
                                                0, 0, 0x0015):  # NOSIZE | NOZORDER | NOACTIVATE
            return False
        user.ReleaseCapture()
        user.SendMessageW(hwnd, 0x00A1, 2, pos)  # WM_NCLBUTTONDOWN, HTCAPTION
        return True
    except (AttributeError, OSError):
        return False


def composing(widget):
    if sys.platform!="win32":
        return False
    import ctypes as ct
    imm=ct.windll.imm32
    hwnd=ct.c_void_p(widget.winfo_id())
    imm.ImmGetContext.restype=ct.c_void_p
    context=ct.c_void_p(imm.ImmGetContext(hwnd))
    if not context:
        return False
    try:
        return imm.ImmGetCompositionStringW(context,8,None,0)>0
    finally:
        imm.ImmReleaseContext(hwnd,context)

def work_area(widget):
    if sys.platform!="win32":
        return None
    import ctypes as ct
    from ctypes import wintypes as win
    class Monitor(ct.Structure):
        _fields_=[("size",win.DWORD),("rect",win.RECT),("area",win.RECT),("flags",win.DWORD)]
    info=Monitor()
    info.size=ct.sizeof(info)
    user=ct.windll.user32
    user.MonitorFromWindow.restype=win.HANDLE
    monitor=user.MonitorFromWindow(win.HWND(widget.winfo_id()),2)
    if monitor and user.GetMonitorInfoW(win.HANDLE(monitor),ct.byref(info)):
        a=info.area
        return a.left,a.top,a.right,a.bottom


def round_corners(widget,radius):
    if sys.platform!="win32":
        return
    import ctypes as ct
    from ctypes import wintypes as win
    gdi,user=ct.windll.gdi32,ct.windll.user32
    user.GetParent.restype=win.HWND
    parent=user.GetParent(win.HWND(widget.winfo_id()))
    gdi.CreateRoundRectRgn.restype=win.HANDLE
    region=win.HANDLE(gdi.CreateRoundRectRgn(0,0,widget.winfo_width()+1,widget.winfo_height()+1,2*radius,2*radius))
    if region and not user.SetWindowRgn(win.HWND(parent),region,True):
        gdi.DeleteObject(region)


def guard_composition(widget):
    """IMM may end composition immediately before Tk dispatches Return."""
    if sys.platform!="win32":
        return
    import ctypes as ct
    from ctypes import wintypes as win
    from time import monotonic
    dll=ct.windll.comctl32
    pointer=ct.c_size_t
    proc=ct.WINFUNCTYPE(ct.c_ssize_t,win.HWND,win.UINT,pointer,ct.c_ssize_t,pointer,pointer)
    dll.DefSubclassProc.argtypes=[win.HWND,win.UINT,pointer,ct.c_ssize_t]
    dll.DefSubclassProc.restype=ct.c_ssize_t
    @proc
    def handle(hwnd,msg,wp,lp,uid,data):
        if msg==0x010D:widget._composing=True
        if msg in (0x010E,0x0008):
            widget._composing=False
            if msg==0x010E:widget._ime_end=monotonic()
        if msg==0x0082:
            dll.RemoveWindowSubclass(win.HWND(hwnd),handle,pointer(uid))
        return dll.DefSubclassProc(hwnd,msg,wp,lp)
    if dll.SetWindowSubclass(win.HWND(widget.winfo_id()),handle,pointer(2),pointer(0)):
        widget._ime_handler=handle


def confirming(widget):
    from time import monotonic
    return bool(getattr(widget,"_composing",False) or composing(widget) or monotonic()-getattr(widget,"_ime_end",0)<.18)
