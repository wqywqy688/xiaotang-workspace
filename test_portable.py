"""T29–30, real home click / widget state and publication through a simulated chooser."""
from datetime import date
from pathlib import Path
import tempfile
from tkinter import ttk
import time
import traceback
from unittest.mock import patch

from PIL import Image

import app
import core
import portable
from agenda_snapshot import DAY
from test_form_ux import pump
from test_today import walk


def exercise(a, folder):
    d = a.desk
    errors = []
    a.report_callback_exception = lambda *exc:errors.append(traceback.format_exception(*exc))
    core.set_setting(a.conn,"alerts","0")
    day = date.today()+DAY*3
    for i in range(8):
        core.create_task(a.conn,dict(title=f"准备读书会 {i}",notes="示例备注",due_at=f"{day} 15:00"))
    a.geometry("1040x660+20+20")
    a.refresh_current()
    pump(a,500)

    def until(check):
        limit = time.monotonic()+15
        while not check():
            pump(a,32)
            assert not errors and time.monotonic()<limit, errors or "timeout"

    def launch():
        x,y,u,v = next(r[0] for r in d.regions if r[2]=="随身日程")
        for event in ("<Motion>","<ButtonPress-1>","<ButtonRelease-1>"):
            d.event_generate(event,x=round((x+u)/2),y=round((y+v)/2))
        until(lambda:getattr(a,"portable_window",None) and a.portable_window.ready)
        return a.portable_window

    e = launch()
    assert e.snapshot.days[0].day == date.today()
    assert not e.overrideredirect() and e.protocol("WM_DELETE_WINDOW")
    close_icon = str(e.s.icon("close",22,e.s.green))
    assert not any(close_icon in map(str,e.tk.splitlist(b["image"]))
                   for b in walk(e) if isinstance(b,ttk.Button)), "重复的窗口关闭按钮"
    # The native close command must respect the same in-flight export guard as Esc.
    e.begin("正在保存")
    e.tk.call(e.protocol("WM_DELETE_WINDOW"))
    assert e.winfo_exists() and "等待" in e.status["text"]
    e.finish("已保存")
    e.tk.call(e.protocol("WM_DELETE_WINDOW"))
    assert not e.winfo_exists() and a.portable_window is None and a.winfo_exists()
    d.select_day(day)
    pump(a,260)
    d.page_rows(0,1)
    pump(a,200)
    def home():
        return d.home_day,d.month,tuple(d.offset)
    state = home()
    assert state[2][0] > 0
    before = tuple(a.conn.iterdump())
    e = launch()
    assert e.snapshot.days[0].day == day and not e.snapshot.options.notes
    x,y,_,_ = d.g.sections[0]
    d.event_generate("<MouseWheel>",x=round(x+5),y=round(y+5),delta=120)
    assert home()==state
    assert e.copy_btn.winfo_ismapped() and e.png.winfo_ismapped() and e.pdf.winfo_ismapped()
    e.fields[str(e.start)].open_panel()
    pump(a,200)
    assert e.popup
    e.close()
    pump(a,200)
    assert not e.popup and e.winfo_exists()
    e.preset.set("自定义范围")
    e.start.set("2028-02-30")
    until(lambda:"有效日期" in e.status["text"])
    assert not e.ready
    e.start.set("2028-02-29")
    e.end.set("2028-03-02")
    until(lambda:e.ready)
    assert len(e.pages)==3 and "当前" in e.copy_btn["text"]
    e.next.invoke()
    until(lambda:e.ready)
    assert str(e.pages[e.index].day)=="2028-03-01"
    e.scale(.5)
    pump(a,180)
    assert e.canvas.xview()[1]<1
    e.scale(0)
    for i in range(18):
        e.checks["completed"].invoke()
        pump(a,10)
    e.preset.set("今天")
    e.request()
    until(lambda:e.ready)
    assert not e.snapshot.options.completed and e.snapshot.days[0].day==date.today()
    for key in ("schedule","todos","cycles","memo"):
        e.checks[key].invoke()
    until(lambda:"请至少" in e.status["text"])
    e.reset()
    until(lambda:e.ready)
    e.checks["notes"].invoke()
    until(lambda:e.ready)
    assert e.snapshot.days[0].sections[0].items[0].notes == "示例备注"
    with patch("portable.image_clipboard.put",side_effect=OSError):
        e.copy_btn.invoke()
        until(lambda:e.ready)
        assert "不可用" in e.status["text"]
    path = folder/"带 空格.png"
    with patch("portable.filedialog.asksaveasfilename",return_value=""):
        e.png.invoke()
        assert "取消" in e.status["text"]
    with patch("portable.filedialog.asksaveasfilename",return_value=str(path)):
        e.png.invoke()
        until(lambda:e.ready)
        with Image.open(path) as saved:
            assert saved.tobytes()==e.image.tobytes()
        with patch("portable.prompts.askyesno",return_value=False) as confirm:
            e.png.invoke()
            assert confirm.called and "取消" in e.status["text"]
        with patch("portable.prompts.askyesno",return_value=True) as confirm:
            e.png.invoke()
            until(lambda:e.ready)
            assert confirm.called and "已保存" in e.status["text"]
    e.focus_force()
    pump(a,60)
    e.event_generate("<Escape>")
    pump(a,240)
    assert not e.winfo_exists() and home()==state, (e.winfo_exists(),home(),state)
    assert tuple(a.conn.iterdump()) == before
    e = launch()
    e.mode.set(portable.MODES[1])
    e.options["category"].set(True)
    e.options["notes"].set(True)
    e.remember()
    e.close()
    e = launch()
    assert e.mode.get()==portable.MODES[1] and e.snapshot.options.category and not e.snapshot.options.notes
    e.refresh()
    pump(a,130)
    e.close()
    pump(a,1600)
    assert home()==state and not errors,errors
    print("T29–30 OK, date picker, zoom, switches, clipboard busy, save and cancel, preferences",state)


if __name__ == "__main__":
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as td:
        root = app.DirectorDeskApp(Path(td)/"本地模拟.db")
        try:
            exercise(root,Path(td))
        finally:
            root._on_close()
