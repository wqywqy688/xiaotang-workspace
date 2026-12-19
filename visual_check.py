from pathlib import Path
from datetime import date,timedelta
import tempfile,sys,ctypes,time
from PIL import ImageGrab, ImageChops
import app,core,desk

def settle(a):
    a.update()
    a.after(180,a.quit)
    a.mainloop()
    a.update()

def shot(a,name):
    settle(a)
    api=ctypes.windll.user32
    hwnd=api.GetParent(a.winfo_id())
    im=ImageGrab.grab(window=hwnd)
    if im.height>a.winfo_screenheight():
        api.SetWindowPos(hwnd,0,0,-300,0,0,0x15)
        settle(a)
        lower=ImageGrab.grab(window=hwnd)
        cut=im.height//2
        overlap=(0,cut-30,im.width,cut)
        assert not ImageChops.difference(im.crop(overlap),lower.crop(overlap)).getbbox()
        im.paste(lower.crop((0,cut,im.width,im.height)),(0,cut))
        api.SetWindowPos(hwnd,0,0,0,0,0,0x15)
    print(name,im.size,a.winfo_width(),a.winfo_height(),a.title(),flush=True)
    Path("test-output").mkdir(exist_ok=True)
    im.save(Path("test-output")/(name+".png"))
    im.thumbnail((880,590))

def populate(a):
    day=date.today()
    c=a.conn
    add=lambda title,**kv:core.create_task(c,dict(title=title,kind="其他",remind_option="不提醒",**kv))
    add("年度资料整理",span_start=str(day-timedelta(days=1)),span_end=str(day+timedelta(days=1)))
    for t,hm in [("整理报销单据","09:00"),("项目例会","14:00"),("散步","19:30")]:
        add(t,due_at=str(day)+" "+hm)
    add("修改游戏原型")
    add("给家里打电话")
    for title in ["背单词","复习初级会计","睡前阅读"]:
        core.create_daily_template(c,dict(title=title))
    core.set_status(c,core.list_daily_instances(c)[0]["id"],"已完成")
    core.set_setting(c,"desk.memo","周末去看展")
    a.refresh_current()

if __name__=="__main__":
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        a=app.DirectorDeskApp(Path(tmp)/"visual.db")
        try:
            a.maxsize(4400,3200)
            settle(a)
            def resize(w,h):
                a.geometry(f"{w}x{h}+0+0")
                settle(a)
                a.geometry(f"{2*w-a.winfo_width()}x{2*h-a.winfo_height()}+0+0")
                settle(a)
                assert (a.winfo_width(),a.winfo_height())==(w,h)
            resize(1584,990)
            populate(a)
            shot(a,sys.argv[1] if len(sys.argv)>1 else "today")
            if len(sys.argv)>2:
                for size in ("1366x768","1040x660","1920x1080","2560x1600"):
                    resize(*map(int,size.split("x")))
                    shot(a,"home-"+size)
        finally:a._on_close()
