from visual_check import *

def run():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        a=app.DirectorDeskApp(Path(tmp)/"w.db")
        try:
            settle(a)
            for size in ("1040x660","1584x990"):
                a.geometry(size+"+0+0")
                settle(a)
                d=a.desk
                for i,value in enumerate(["棠"*n for n in (5,30,100,500)]+["一句\n第二句","\n甲\n\n乙\n","混合 hello world 工作"*20,"a"*500,"https://example.org/"+"address"*95,"0123456789"*100]):
                    core.set_setting(a.conn,"desk.memo",value)
                    d.draw(); settle(a)
                    a.update()
                    assert core.get_setting(a.conn,"desk.memo")==value
                    if not i:continue
                    t=d.memo_body
                    assert t.get("1.0","end-1c")==value
                    assert t.xview()==(0.0,1.0),t.xview()
                    if len(value)>90:
                        assert t.yview()[1]<1,(i,t.yview())
                        t.yview_moveto(1)
                        a.update()
                        assert t.yview()[1]==1
                    if "--shots" in sys.argv and i in (3,5,8):shot(a,"wrap-"+size+"-"+str(i))
                print(size,"10 cases OK")
        finally:a._on_close()
if __name__=="__main__":run()
