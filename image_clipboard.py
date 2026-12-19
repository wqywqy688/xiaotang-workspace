"""Publish an opaque CF_DIB and optional lossless PNG on Windows."""
import ctypes as ct
from ctypes import wintypes as win
import sys


def put(hwnd, dib, png):
    if sys.platform != "win32":
        raise OSError("当前系统不支持图片复制，请保存图片")
    kernel, user = ct.WinDLL("kernel32", use_last_error=True), ct.WinDLL("user32", use_last_error=True)

    def api(dll, name, result, *args):
        fn = getattr(dll, name)
        fn.argtypes, fn.restype = args, result
        return fn

    allocate = api(kernel,"GlobalAlloc",win.HANDLE,win.UINT,ct.c_size_t)
    lock = api(kernel,"GlobalLock",ct.c_void_p,win.HANDLE)
    unlock = api(kernel,"GlobalUnlock",win.BOOL,win.HANDLE)
    free = api(kernel,"GlobalFree",win.HANDLE,win.HANDLE)
    register = api(user,"RegisterClipboardFormatW",win.UINT,win.LPCWSTR)
    open_clip = api(user,"OpenClipboard",win.BOOL,win.HWND)
    close = api(user,"CloseClipboard",win.BOOL)
    empty = api(user,"EmptyClipboard",win.BOOL)
    send = api(user,"SetClipboardData",win.HANDLE,win.UINT,win.HANDLE)

    # Prepare all memory before changing the current clipboard. The system owns
    # successful transfers, including after the exporting window has closed.
    pending = {}
    try:
        for fmt, payload in ((8,dib),(register("PNG"),png)):
            if not fmt:
                continue
            handle = allocate(2,len(payload))
            if not handle:
                raise MemoryError
            pending[fmt] = handle
            dest = lock(handle)
            if not dest:
                raise ct.WinError(ct.get_last_error())
            try:
                ct.memmove(dest,payload,len(payload))
            finally:
                unlock(handle)
        if not hwnd or not open_clip(hwnd):
            raise OSError("剪贴板正忙，请稍后重试或保存图片")
        try:
            if not empty():
                raise ct.WinError(ct.get_last_error())
            for fmt,handle in list(pending.items()):
                if send(fmt,handle):
                    del pending[fmt]
                elif fmt == 8:
                    raise ct.WinError(ct.get_last_error())
        finally:
            close()
    finally:
        for handle in pending.values():
            free(handle)
