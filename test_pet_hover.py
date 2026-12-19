"""Isolated Tk/Win32 regression. Input coordinates are synthetic, no global cursor moves."""
import ctypes, json
from pathlib import Path
import tempfile
from time import perf_counter, sleep
from unittest.mock import patch
import app
import pet
import pet_surface
from pet_motion import Rig, Rush, load_layer
from test_pet import fixture


def exercise(folder):
    fixture(folder)
    path=folder/"companion.local.json"
    assert pet.options(path)["mode"]=="normal"
    assert pet.options(path)["hz"]==10
    for bad in ("false","2","16","null"):
        path.write_text('{"hz":'+bad+',"mode":"oops"}')
        opts=pet.options(path)
        assert opts["hz"]==10 and opts["mode"]=="normal"
    path.write_text(json.dumps(dict(enabled=True,size="小",xy=[220,140],slot1=str(folder/"first.png"),
                          slot2=str(folder/"second.png"),hand=str(folder/"palm.png"))))
    body=load_layer(folder/"first.png")
    hand=load_layer(folder/"palm.png")
    rig=Rig(body,hand,182,"slot1")
    rush=Rush(rig)
    for rate in range(4,16):
        rush.cache.clear()
        for frame in range(61):
            rush.beat(frame/60,rate)
        assert len(rush.cache)<=13
    assert not rush.contains((rig.base[0],rig.base[1]))
    print("defaults, invalid settings, all 12 rates and bounded frame cache OK")
    # Rounding expanded widths after positioning used to move the feet by one pixel.
    for size in (132,165,182,228,273,363):
        figure=Rig(load_layer(folder/"first.png"),hand,size,"figure")
        burst=Rush(figure)
        feet=(0,burst.floor-round(figure.child.height*.12),figure.canvas[0],burst.floor)
        resting=burst.render(0).crop(feet).tobytes()
        for n in range(-1,21):
            frame=burst.render(n/20)
            assert frame.crop(feet).tobytes()==resting,(size,n)
    print("figure feet anchored across odd and even widths OK")
    cursor=[None]
    def point(ptr):
        if cursor[0] is None:return False
        ptr._obj.x,ptr._obj.y=cursor[0]
        return True
    errors=[]
    with patch("pet_surface.cursor_pos",new=point), \
         patch("pet.design.motion_allowed",return_value=True):
        a=app.DirectorDeskApp(folder/"synthetic.db")
        p=a.pet
        a.report_callback_exception=lambda *args:errors.append(args[1])
        def wait(until=lambda:False,limit=1.5,required=True):
            end=perf_counter()+limit
            while perf_counter()<end:
                a.update()
                assert not errors,errors
                if until():return
                sleep(.001)
            if required:raise AssertionError(("timeout",p.job,p.drag,p.popup,cursor[0]))
        def pause(t):
            wait(limit=t,required=False)
        def post(message,x=65,y=110):
            hwnd=ctypes.c_void_p(p.surface.hwnd)
            assert ctypes.windll.user32.PostMessageW(hwnd,message,int(message in (512,513)),(y<<16)|x)
        def place(point):
            cursor[0]=tuple(x+y for x,y in zip(p.surface.xy,point))
        def crown():
            bx,by=p.rig.base
            x=p.rig.anchor
            y=next(y for y in range(p.rush.mask.height) if p.rush.mask.getpixel((x,y)))
            return bx+x,by+y
        def timer_count():
            jobs=a.tk.call("after","info")
            return sum("drain" in a.tk.call("after","info",job)[0] for job in jobs)
        try:
            wait(lambda:p.surface is not None,3.)
            assert p.cfg["mode"]=="normal"
            post(517)
            wait(lambda:p.popup is not None)
            assert "✓" in p.popup.items[3]["text"]
            p.popup.items[4].invoke()
            wait(lambda:p.cfg["mode"]=="crazy")
            assert pet.options(path)["mode"]=="crazy"
            p.settings()
            d=p.dialog
            assert d.modes["crazy"].active and d.sliders["hz"][0].enabled
            d.adjust("hz",15)
            d.sizes["大"].invoke()
            d.destroy()
            assert p.cfg["hz"]==15 and p.cfg["size"]=="大"
            assert pet.options(path)["hz"]==15
            tip=crown()
            place((tip[0],tip[1]-1))
            pause(.09)
            assert p.job is None
            place(tip)
            wait(lambda:p.job=="hover")
            start=p.start_time
            pause(.55)
            assert p.job=="hover" and p.start_time==start
            assert len(p.rush.cache)>1 and timer_count()==1
            print("native WindowFromPoint on stationary crown, one timer, settings/menu sync and 15 Hz OK")
            # Held over the hand only, outside the uncompressed body.
            place((tip[0],p.rig.base[1]-10))
            wait(lambda:p.job=="release")
            wait(lambda:p.job is None)
            assert not p.rush.cache and not p.surface.precise
            for _ in range(100):
                place(tip)
                wait(lambda:p.job=="hover")
                cursor[0]=None
                wait(lambda:p.job=="release")
                assert not p.rush.cache and timer_count()==1
            wait(lambda:p.job is None)
            assert not p.surface.precise
            print("100 enter/exit cycles, exclusion above crown and release cleanup OK")
            place(tip)
            wait(lambda:p.job=="hover")
            old=p.surface.xy
            post(513)
            wait(lambda:p.drag is not None)
            post(512,95,150)
            wait(lambda:p.drag and p.drag[-1])
            assert not p.job and p.surface.xy==(old[0]+30,old[1]+40)
            place(tip)
            pause(.08)
            assert not p.job
            post(514)
            wait(lambda:p.job=="hover")
            post(517)
            wait(lambda:p.popup is not None)
            pause(.12)
            assert not p.job and not p.rush.cache and "✓" in p.popup.items[4]["text"]
            p.popup.dismiss()
            wait(lambda:p.job=="hover")
            post(517)
            wait(lambda:p.popup is not None)
            cursor[0]=None
            p.popup.dismiss()
            pause(.09)
            assert not p.job
            print("drag pause + release, menu pause + both close positions OK")
            p.settings("gallery")
            d=p.dialog
            d.pick("slot2")
            d.adjust("hz",4)
            d.sizes["中"].invoke()
            d.destroy()
            place(crown())
            wait(lambda:p.job=="hover")
            assert p.cfg["role"]=="slot2" and p.cfg["hz"]==4
            assert p.cfg["size"]=="中" and len(pet_surface.windows)==1
            for _ in range(25):
                p.set_mode("normal")
                assert not p.rush and not p.job
                p.set_mode("crazy")
                wait(lambda:p.job=="hover")
                assert timer_count()==1 and p.cfg["hz"]==4
            p.settings()
            d=p.dialog
            d.modes["normal"].invoke()
            assert not d.sliders["hz"][0].enabled
            d.destroy()
            pause(.09)
            assert not p.rush and not p.job and p.cfg["hz"]==4
            post(517)
            wait(lambda:p.popup is not None)
            assert "✓" in p.popup.items[3]["text"]
            p.popup.dismiss()
            p.pat()
            assert p.job=="normal"
            with patch("pet.design.motion_allowed",return_value=False):
                p.set_mode("crazy")
                place(crown())
                wait(lambda:p.job=="hover")
                assert p.reduced and p.due==float("inf") and not p.surface.precise
                cursor[0]=None
                wait(lambda:p.job is None)
            p.hide()
            assert timer_count()==0 and not pet_surface.windows and not p.rush
            print("role, size, 4 Hz, 50 mode changes, reduced motion, hide, no timer leaks OK")
        finally:
            a._on_close()
        assert not errors and not pet_surface.windows


if __name__=="__main__":
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as td:
        exercise(Path(td))
