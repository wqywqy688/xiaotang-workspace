"""Historical values are data for rollback only. Never select, parse or rewrite them."""
from pathlib import Path
import json
import tempfile
import itertools
import app, core, skins

NAMES=("清新简约","午夜深空","暖阳奶油","樱花物语","森林绿","极简灰阶")


def run(folder):
    configs=[None,"{}",'{broken','{"name":"停用样式"}','{"name":"自定义","roles":{"bg":"#000000"}}']
    configs+=[json.dumps(dict(name=name,light=name,mode=mode),ensure_ascii=False)
              for name,mode in itertools.product(NAMES,("light","dark","system"))]
    for i,old in enumerate(configs):
        path=folder/f"sample-{i}.db"
        c=core.connect(path)
        key=core.create_task(c,dict(title="保护原始标题",importance=87,urgency=14,urgency_mode="manual"))
        if old is not None:core.set_setting(c,"theme",old)
        core.set_setting(c,"sound","0")
        core.set_setting(c,"desk.memo","原样保留")
        before=core.get_task(c,key)
        c.close()
        a=app.DirectorDeskApp(path)
        errors=[]
        a.report_callback_exception=lambda *exc:errors.append(exc)
        try:
            a.geometry("1100x680+20+20")
            a.update()
            assert a.theme_name==skins.NAME=="原木书桌"
            assert not hasattr(a,"_mode_job") and not hasattr(a,"select_skin")
            assert app.WHITE==app.desk.art.CREAM.upper() and app.TEXT!=app.WHITE
            for name,color in skins.PALETTE.items():
                if isinstance(color,str):a.winfo_rgb(color)
                assert getattr(app,name)==color
            assert a.desk.home_day and a.current_view=="today"
            if i in (0,6,12,len(configs)-1):
                for view in ("month","board","cycles","memo","all","preferences","theme","list"):
                    a.show_view(view)
                    a.update()
                    assert a.current_view==view
                w=app.TaskDialog(a)
                a.update()
                assert w.s.paper==app.desk.art.CREAM and w.s.ink!=w.s.paper
                w.destroy()
            assert not errors,errors
        finally:a._on_close()
        c=core.connect(path)
        assert core.get_task(c,key)==before
        assert core.get_setting(c,"theme")==old,(i,old,core.get_setting(c,"theme"))
        assert core.get_setting(c,"sound")=="0" and core.get_setting(c,"desk.memo")=="原样保留"
        c.close()
    print(len(configs),"historical configurations, isolated startups, settings and task readback OK")


if __name__=="__main__":
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as temp:run(Path(temp))
