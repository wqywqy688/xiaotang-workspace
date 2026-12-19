import sys,tempfile,ctypes
from pathlib import Path
import app,core
from datetime import date
def shot(w,name):
    from PIL import ImageGrab
    w.update()
    im=ImageGrab.grab(window=ctypes.windll.user32.GetParent(w.winfo_id()))
    Path("test-output").mkdir(exist_ok=True)
    im.save(Path("test-output")/(name+".png"))
    im.thumbnail((520,360))

def main():
    app.enable_dpi_awareness()
    before="--before" in sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        a=app.DirectorDeskApp(Path(tmp)/"calendar.db")
        a.geometry("1180x760+0+0")
        a.cal_year,a.cal_month,a.cal_selected=2026,12,date(2026,12,18)
        def measure():
            a.show_view("calendar")
            a.update()
            grid=next(iter(a.cal_day_cells.values()))[0].master
            return [grid.grid_bbox(i,1)[2] for i in range(7)]
        try:
            base=measure()
            print("empty",base)
            ids=[]
            for i in range(11):
                ids.append(core.create_task(a.conn,dict(title="青禾读书会 · "+str(i+1),due_at="2026-12-18 18:00",remind_option="不提醒")))
                if not before: assert measure()==base
            core.update_task(a.conn,ids[0],dict(title="春季读书会场地清单与志愿者排班"*20))
            for k,state in zip(ids[1:],["已暂停","已完成","进行中"]):
                core.set_status(a.conn,k,state)
            print("11 mixed",measure())
            if "--shots" in sys.argv:shot(a,"calendar-before" if before else "calendar-after")
            if before:
                shot(app.TaskDialog(a),"create-before")
                return
            assert measure()==base and max(base)-min(base)<=1
            core.delete_task(a.conn,ids[0])
            a.show_view("today")
            assert measure()==base
            for size in ("1040x660","1440x880"):
                a.geometry(size)
                a.show_view("theme")
                a.update()
                widths=measure()
                print(a.theme_name,size,widths)
                assert max(widths)-min(widths)<=1
        finally:a.conn.close();a.destroy()
if __name__=="__main__":main()
