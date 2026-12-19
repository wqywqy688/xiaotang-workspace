"""Two-layer imports, replacement and offline persistence in a fresh profile."""
from pathlib import Path
import tempfile
from time import perf_counter,sleep
from unittest.mock import patch
from PIL import Image, ImageDraw

import app
import pet_surface


def fixture(folder):
    for name,bounds,color in [('first',(25,6,175,194),'#88aa77'),('second',(30,8,172,182),'#b4d2ef'),
                               ('palm',(9,37,175,118),'#e8c59f')]:
        im=Image.new('RGBA',(200,200))
        ImageDraw.Draw(im).ellipse(bounds,fill=color)
        im.save(folder/(name+'.png'))


def exercise(folder):
    fixture(folder)
    db=folder/'模拟 资料.db'
    errors=[]
    def pump(duration=.14):
        end=perf_counter()+duration
        while perf_counter()<end:
            a.update()
            assert not errors,errors
            sleep(.002)
    def new():
        win=app.DirectorDeskApp(db)
        win.report_callback_exception=lambda *e:errors.append(e[1])
        return win
    a=new()
    try:
        pump(.65)
        p=a.pet
        assert not p.surface and not p.cfg['enabled']
        p.settings()
        pump()
        d=p.dialog
        assert not any(t.picture for t in d.cards.values())
        d.toggle()
        assert not p.surface
        with patch("pet_ui.filedialog.askopenfilename",return_value=str(folder/'first.png')):
            d.choose('body')
        assert not p.surface and p.cfg["slot1"]
        d.load("hand",str(folder/'palm.png'))
        assert not p.surface
        d.toggle()
        assert p.surface and d.visible.title=='隐藏桌宠'
        handle=p.surface.hwnd
        with patch("pet_ui.filedialog.askopenfilename",return_value=str(folder/'second.png')):
            d.pick('slot2')
        assert p.cfg['role']=='slot2' and p.surface.hwnd==handle
        assert p.cfg['hand']==str(folder/'palm.png')
        for i in range(30):
            d.pick("slot1" if i%2==0 else "slot2")
            assert p.surface.hwnd==handle and len(pet_surface.windows)==1
        for i in range(30):
            d.toggle()
            assert not pet_surface.windows
            d.toggle()
            assert len(pet_surface.windows)==1
        d.adjust('depth',111)
        d.destroy()
        p.pat()
        pump(.42)
        assert p.job=='normal'
        pump(1.6)
        assert not p.job
        p.hide()
    finally:a._on_close()
    a=new()
    try:
        pump(.62)
        p=a.pet
        assert not p.surface and p.cfg['role']=='slot2' and p.cfg['normal_depth']==111
        p.settings()
        d=p.dialog
        d.toggle()
        assert p.surface
        other=folder/'bad.png'
        other.write_bytes(b"not an image")
        assert not d.load("hand",str(other))
        assert p.cfg['hand']==str(folder/'palm.png')
        d.clear('hand')
        assert not p.surface and not p.cfg['hand']
        assert not d.load("body",r"\\unavailable\example\item.png")
        d.destroy()
    finally:a._on_close()
    assert not pet_surface.windows
    print("Empty profile, local imports, 30 switches, 30 cycles, normal, invalid input and restart OK")


if __name__=='__main__':
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory(prefix='桌面 伙伴 ') as td:exercise(Path(td))
