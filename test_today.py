from pathlib import Path
import app,core,tempfile,tkinter as tk
from datetime import date,timedelta
def walk(w):
    for child in w.winfo_children():
        yield child
        yield from walk(child)
def main():
    app.enable_dpi_awareness()
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/'demo.db'
        c=core.connect(db)
        for i,(title,time) in enumerate([('补交会议纪要','17:00'),('核对预算','00:00'),('汇总各部门下一季度重点项目推进情况并核对预算执行明细及负责人签字页（东区）','16:00'),('预约会议室','23:58'),('发送通知','10:00')]):
            k=core.create_task(c,dict(title=title,notes='长备注\n'*55,due_at=str(date.today()-timedelta(days=int(i==0)))+' '+time,remind_option='不提醒',importance=[75,95,90,50,60][i],urgency=[80,99,92,45,55][i]))
            if i==4:core.set_status(c,k,'已完成')
        c.close()
        orig=tk.Tk.__init__
        def init(self,*x,**kw):
            orig(self,*x,**kw)
            self.tk.call('tk','scaling',120/72)
        tk.Tk.__init__=init
        a=app.DirectorDeskApp(db)
        a.show_view("list")  # Legacy list remains available via Alt+L
        try:
            def find(cls):
                return next(w for w in walk(a.view_area) if isinstance(w,cls))
            for size in ('1040x660','1040x880','1440x660','1440x880','1040x660'):
                a.geometry(size)
                a.update()
                t=find(app.ttk.Treeview)
                d=find(app.TodayDetail)
                print(size,round(a.winfo_fpixels('1i')),t.winfo_width(),t.bbox('1','priority'),d.content.winfo_height())
                assert tuple(t['displaycolumns'])==('due','status','title','priority')
                assert [int(i) for i in t.get_children()]==[r['id'] for r in core.list_today(a.conn)]
                x,y,w,h=t.bbox('1','priority')
                assert x+w<=t.winfo_width() and d.content.winfo_height()>60
                buttons=[v for v in walk(d) if isinstance(v,app.ttk.Button)]
                assert len(buttons)==3 and all(v.winfo_ismapped() and v.winfo_width()>=v.winfo_reqwidth() for v in buttons)
                t.selection_set('1');t.focus('1');t.focus_force();a.update()
                for _ in range(2):
                    t.event_generate('<Down>');a.update()
                assert t.selection()==('3',) and a.focus_get()==t
                assert d.content.get('1.0','1.end')==core.get_task(a.conn,3)['title']
                d.content.yview_moveto(1);a.update()
                assert d.content.yview()[0]>0
                t.event_generate('<Up>');a.update()
                assert d.content.yview()[0]==0 and t.selection()==('2',)
                t.event_generate('<Tab>');a.update()
                assert a.focus_get()==buttons[0],a.focus_get()
            for expected in ('已完成','待办'):
                t=find(app.ttk.Treeview)
                t.selection_set('2');a.update()
                next(v for v in walk(a.view_area) if isinstance(v,app.ttk.Button) and v['text']=='完成/恢复').invoke();a.update()
                assert core.get_task(a.conn,2)['status']==expected
            print('passed')
        finally:a._on_close()

if __name__ == "__main__":
    main()
