"""Public-profile, local documentation, welcome and high-DPI checks."""
from pathlib import Path
from datetime import date
import os
import csv
import tkinter as tk
import tempfile
import time
from unittest.mock import patch
import app
import core
import introduction as intro
import product


def exercise(folder):
    def pump(t=.15):
        end=time.monotonic()+t
        while time.monotonic()<end:
            a.update()
            assert not errors,errors
            time.sleep(.004)

    def launch():
        nonlocal a
        a=app.DirectorDeskApp()
        a.report_callback_exception=lambda *e:errors.append(e[1])
        intro.schedule(a)
        intro.schedule(a)
        pump(.85)
        assert not a.pet.surface
        return getattr(a,"welcome_panel",None)

    a=None
    errors=[]
    assert core._csv_value(" =1+1")=="' =1+1"
    assert core._csv_value("普通文字")=="普通文字" and core._csv_value(-5)==-5
    core._DATA_DIR=None
    assert core.default_db_path()==folder/"workspace.db"
    assert core.lunar_short(date(2026,2,17))=="春节"
    assert core.lunar_short(date(2026,2,16))=="除夕"
    assert core.lunar_full(date(2025,7,25)).startswith("农历闰六")
    assert not core.default_db_path().exists()
    with patch("introduction.os.startfile") as browser:
        first=launch()
        assert first and first.winfo_viewable() and not browser.called
        first.support.invoke()
        browser.assert_called_once_with(product.url("home"))
        assert first.winfo_viewable() and not intro.marker(a).exists()
        browser.reset_mock()
        first.close.invoke()
        pump()
        a.iconify()
        pump()
        a.deiconify()
        pump(.5)
        intro.schedule(a)
        pump(.5)
        assert not first.winfo_exists() and not intro.marker(a).exists()
        core.create_task(a.conn,dict(title="留一段空白",remind_option="不提醒"))
        core.backup_db(a.conn,folder/"备份 副本.db")
        core.create_task(a.conn,dict(title="=1+1",remind_option="不提醒"))
        core.export_csv(a.conn,folder/"演示.csv")
        with (folder/"演示.csv").open(encoding="utf-8-sig",newline="") as f:
            assert any("'=1+1" in row for row in csv.reader(f))
        assert any(r["title"]=="=1+1" for r in core.list_tasks(a.conn))
        a._on_close()
        second=launch()
        assert second and len(core.list_tasks(a.conn))==2
        second.event_generate("<Escape>")
        pump()
        assert not second.winfo_exists() and not intro.marker(a).exists()
        a._on_close()
        third=launch()
        third.tk.call(third.protocol("WM_DELETE_WINDOW"))
        pump()
        assert not intro.marker(a).exists()
        a._on_close()
        fourth=launch()
        fourth.off.invoke()
        pump()
        assert intro.marker(a).exists()
        a._on_close()
        assert launch() is None
        try:
            for scale in (1.,1.25,1.5):
                a.tk.call("tk","scaling",scale*96/72)
                # A 16-pixel frame enlarged by Windows looks blurry on the taskbar.
                with patch.object(a, "iconphoto", wraps=a.iconphoto) as install:
                    app.desk.art.install_window_icon(a)
                    photo = install.call_args.args[1]
                    assert photo.width() == photo.height() == round(32 * scale)
                a.geometry(f"{round(1136*scale)}x{round(710*scale)}+10+10")
                a.desk.section="关于小棠"
                a.show_view("preferences")
                pump(.4)
                assert any(label=="查看欢迎页面" for _,_,label in a.desk.regions)
                assert not any(label=="桌宠设置" for _,_,label in a.desk.regions)
                for key in ("home", "issues", "releases"):
                    label=dict(intro.ACTIONS)[key]
                    (box, click), = [(box, fn) for box,fn,text in a.desk.regions if text==label]
                    x1,y1,x2,y2=box
                    region=a.desk.hit((x1+x2)/2, (y1+y2)/2)
                    assert a.desk.regions[region][2]==label
                    click()
                    browser.assert_called_once_with(product.url(key))
                    browser.reset_mock()
                panel=intro.visit(a,"welcome")
                pump()
                for tag in panel.paper.find_all():
                    if panel.paper.type(tag) not in ("text","window"):continue
                    l,t,r,b=panel.paper.bbox(tag)
                    assert l>=0 and t>=0 and r<=panel.winfo_width() and b<=panel.winfo_height()
                assert panel.winfo_rootx()>=0 and panel.winfo_rooty()>=0
                assert panel.off.winfo_viewable() and panel.close.winfo_viewable()
                print("simulated scale",scale,"welcome",panel.winfo_width(),panel.winfo_height())
                panel.close.invoke()
            for key in product.DOCUMENTS:
                doc=intro.visit(a,key)
                pump()
                assert doc.winfo_viewable()
                def descendants(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from descendants(child)
                area=next(x for x in descendants(doc) if isinstance(x,tk.Text))
                expected=(product.ROOT/product.DOCUMENTS[key]).read_text("utf-8-sig")
                assert area.get("1.0","end-1c").startswith(expected)
                assert not browser.called
                doc.web.invoke()
                browser.assert_called_once_with(product.url(key))
                browser.reset_mock()
                doc.destroy()
            assert intro.marker(a).exists() and not browser.called
            with patch("product.GITHUB_OWNER",""):
                assert not intro.online(a,"home") and not browser.called
            home=f"https://github.com/{product.GITHUB_OWNER}/{product.REPOSITORY}"
            assert product.url("home")==home
            assert product.url("issues")==home+"/issues"
            assert product.url("releases")==home+"/releases"
            assert product.url("clone")==home+".git"
            for key, file in product.DOCUMENTS.items():
                assert product.url(key)==home+"/blob/main/"+file
            assert not intro.online(a,"clone") and not browser.called
            with patch("prompts.showinfo") as info:
                browser.side_effect=OSError
                assert not intro.online(a,"home")
                assert info.called and a.winfo_exists()
            with patch("product.GITHUB_OWNER","../other"):
                assert product.url("home") is None
        finally:a._on_close()
    restored=core.connect(folder/"备份 副本.db")
    assert restored.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert core.list_tasks(restored)[0]['title']=="留一段空白"
    restored.close()
    print("local data isolation, welcome dismissal/close/Esc/reopen, no automatic links, restore and calendar OK")


if __name__=="__main__":
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory(prefix="公开 测试 ") as td,patch.dict(os.environ,XIAOTANG_DATA_DIR=td):
        exercise(Path(td))
