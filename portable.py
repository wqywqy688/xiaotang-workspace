"""Home action and offline export window. Only the main thread touches Tk."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
import json
from queue import SimpleQueue
import sqlite3
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageTk

import agenda_export as export
import agenda_snapshot as data
import core
import form_widgets as ui
import image_clipboard
import pickers
import prompts
import safe_files
import wood_ui


PREF = "portable_layout_v1"
MODES = ("按天分图", "连续长图")
# Shared so that rapid close/reopen never starts multiple large render jobs.
_WORKER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="portable")


def _preview(path, dates, options, combined, snapshot=None, pages=None, index=0):
    if snapshot is None:
        with closing(data.reader(path)) as conn:
            snapshot = data.capture(conn, *dates, options)
    if pages is None:
        pages = export.paginate(snapshot, "combined" if combined else "daily")
    image = export.render(pages[index], snapshot, count=len(pages))
    return snapshot, pages, image


def _publish(path, targets, snapshot, pages, pdf, progress):
    with closing(data.reader(path)) as conn:
        def tick(i, n):
            progress.put((i, n))
        if pdf:
            return export.save_pdf(conn, targets[0], snapshot, tick)
        return export.save_png(conn, targets, snapshot, pages, tick)


def open_window(app, home_day):
    existing = getattr(app, "portable_window", None)
    if existing:
        existing.lift()
        return existing
    app.portable_window = Window(app, home_day)
    return app.portable_window


class Window(tk.Toplevel):
    def __init__(self, app, home_day):
        super().__init__(app)
        self.withdraw()
        self.app, self.home_day = app, home_day
        self.path = app.conn.execute("PRAGMA database_list").fetchone()[2]
        self.title("随身日程")
        self.transient(app)
        w = min(1110, app.winfo_width()-36, self.winfo_screenwidth()-36)
        h = min(930, app.winfo_height()-64, self.winfo_screenheight()-95)
        w, h = max(780, w), max(520, h)
        x = min(max(0, app.winfo_rootx()+(app.winfo_width()-w)//2), self.winfo_screenwidth()-w-12)
        y = min(max(40, app.winfo_rooty()+(app.winfo_height()-h)//2), self.winfo_screenheight()-h-58)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(780,520)
        self.s = ui.theme(self)
        self.configure(bg=self.s.paper)
        self.popup = self.pending = self.redraw = self.job = None
        self.timer = self.poller = None
        self.snapshot = self.pages = self.image = self.photo = None
        self.index, self.zoom = 0, 1.0
        self.busy = self.ready = self.dirty = False
        self.progress = SimpleQueue()
        self.fields, self.field_names = {}, {}
        self.preset = tk.StringVar(self, "今天" if home_day == date.today() else data.PRESETS[4])
        self.start, self.end = (tk.StringVar(self, str(home_day)) for _ in range(2))
        self.mode = tk.StringVar(self, MODES[0])
        self.options = {k:tk.BooleanVar(self,v) for k,v in vars(data.Options()).items()}
        try:
            settings = json.loads(core.get_setting(app.conn, PREF, "{}"))
        except (ValueError, TypeError):
            settings = {}
        if isinstance(settings, dict):
            if settings.get("combined") is True:
                self.mode.set(MODES[1])
            for k in ("category","timestamp"):
                if isinstance(settings.get(k), bool):
                    self.options[k].set(settings[k])
        self.build()
        for var in (self.start,self.end):
            var.trace_add("write", self.request)
        self.bind("<Escape>", self.close)
        self.bind("<MouseWheel>", self.scroll_body)
        self.bind("<Alt-c>", lambda e:self.copy())
        self.bind("<Alt-s>", lambda e:self.save())
        self.bind("<Alt-p>", lambda e:self.save(True))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.deiconify()
        self.grab_set()
        self.focus_set()
        self.version = self.revision()
        self.request()
        self.timer = self.after(1500, self.watch)

    def build(self):
        s = self.s
        header = tk.Frame(self,bg=s.paper)
        header.pack(fill="x",padx=22,pady=(12,9))
        s.label(header,"随身日程",26,s.ink,True).pack(side="left")
        s.label(header,"导出后可在手机上离线查看",15,s.secondary).pack(side="left",padx=15)
        s.button(header," 刷新预览",self.refresh,"subtle","daily",width=0).pack(side="right",padx=(10,0))
        s.button(header,"恢复默认",self.reset,"subtle",width=0).pack(side="right")

        foot = tk.Frame(self,bg=s.paper)
        foot.pack(side="bottom",fill="x",padx=20,pady=(9,14))
        self.status = s.label(foot,"",15,s.green,justify="left")
        self.status.pack(fill="x",pady=(0,7))
        actions = tk.Frame(foot,bg=s.paper)
        actions.pack(fill="x")
        self.copy_btn = s.button(actions,"复制图片",self.copy,"prime")
        self.png = s.button(actions,"保存图片",self.save)
        self.pdf = s.button(actions,"导出 PDF",lambda:self.save(True))
        for i,b in enumerate((self.copy_btn,self.png,self.pdf)):
            actions.columnconfigure(i,weight=1,uniform="actions")
            b.grid(row=0,column=i,sticky="ew",padx=4,ipady=5)
        tk.Frame(self,bg=s.line,height=1).pack(side="bottom",fill="x")

        left = tk.Frame(self,bg=s.paper,width=400)
        left.pack(side="left",fill="y",padx=(16,10))
        left.pack_propagate(False)
        self.settings = tk.Canvas(left,bg=s.paper,highlightthickness=0,width=1,height=1)
        self.settings.pack(side="left",fill="both",expand=True)
        wood_ui.auto_bar(left,self.settings)
        body = tk.Frame(self.settings,bg=s.paper)
        child = self.settings.create_window(0,0,anchor="nw",window=body)
        body.bind("<Configure>",lambda e:self.settings.configure(scrollregion=self.settings.bbox("all")))
        self.settings.bind("<Configure>",lambda e:self.settings.itemconfigure(child,width=e.width-6))
        self.controls(body)
        self.preview_panel()

    def controls(self, body):
        s = self.s
        def band(title):
            bar = tk.Frame(body,bg=s.soft)
            bar.pack(fill="x",pady=(9,7))
            s.label(bar,title,17,s.green,True).pack(side="left",padx=11,pady=5)
            return bar

        band("日期范围")
        for indices in ((0,1,4),(2,3,5)):
            s.segments(body,self.preset,[data.PRESETS[i] for i in indices],self.request).pack(fill="x",pady=2)
        self.custom = tk.Frame(body,bg=s.paper)
        self.span = s.label(body,"",15,s.green)
        self.span.pack(fill="x",padx=4,pady=(6,2))
        for i,(var,name) in enumerate(((self.start,"开始日期"),(self.end,"结束日期"))):
            def choose(v=var):
                pickers.choose_date(self,target=v,on_choose=lambda day:v.set(str(day)))
            f = ui.Field(self.custom,s,var,icon="calendar",open_panel=choose)
            self.fields[str(var)] = f
            self.field_names[str(var)] = name
            self.custom.columnconfigure(i,weight=1,uniform="dates")
            f.grid(row=0,column=i,sticky="ew",padx=2)
        band("导出内容")
        checks = tk.Frame(body,bg=s.paper)
        checks.pack(fill="x")
        self.checks = {}
        for i,(key,label) in enumerate(zip(self.options,("日程","待办事项","周期任务","首页便利贴",
                                                          "逾期事项","已完成事项","事项备注","分类标签","生成时间"))):
            b = wood_ui.check(checks,text="  "+label,variable=self.options[key],command=self.request,
                              bg=s.paper,fg=s.ink,activeforeground=s.green,font=s.font(16),anchor="w")
            b.grid(row=i//2,column=i%2,sticky="ew",padx=5,pady=3)
            checks.columnconfigure(i%2,weight=1,uniform="checks")
            self.checks[key] = b
        self.hint = s.label(body,"",14,s.secondary,wraplength=365,justify="left")
        self.hint.pack(fill="x",padx=5,pady=(4,1))
        band("多日图片")
        s.segments(body,self.mode,MODES,self.request).pack(fill="x",pady=2)
        s.label(body,"超长图片自动分段。PDF 按日期另起新页。",14,s.secondary).pack(fill="x",padx=4,pady=(7,3))
        s.button(body,"记住分图方式、分类和生成时间设置",self.remember,"subtle",width=0).pack(pady=4)

    def preview_panel(self):
        s = self.s
        bar = tk.Frame(self,bg=s.paper)
        bar.pack(fill="x",padx=(0,16),pady=(0,6))
        self.prev = s.button(bar,"",lambda:self.turn(-1),"subtle","left")
        self.prev.pack(side="left",ipadx=2)
        self.counter = s.label(bar,"预览",15,s.green,True)
        self.counter.pack(side="left",padx=3)
        self.next = s.button(bar,"",lambda:self.turn(1),"subtle","right")
        self.next.pack(side="left",ipadx=2)
        for title,delta in (("＋",.25),("适宽",0),("－",-.25)):
            s.button(bar,title,lambda n=delta:self.scale(n),"small",width=0).pack(side="right",padx=2,ipadx=5)
        box = tk.Frame(self,bg=s.track)
        box.pack(fill="both",expand=True,padx=(0,16))
        self.canvas = c = tk.Canvas(box,bg="#e9e7da",highlightthickness=0,width=1,height=1)
        self.hbar = ttk.Scrollbar(box,orient="horizontal",command=c.xview)
        c.pack(side="left",fill="both",expand=True)
        wood_ui.auto_bar(box,c)
        c.configure(xscrollcommand=self.hbar.set)
        c.bind("<Configure>",self.resize)
        c.bind("<Prior>",lambda e:c.yview_scroll(-1,"pages"))
        c.bind("<Next>",lambda e:c.yview_scroll(1,"pages"))
        c.bind("<Button-1>",lambda e:c.focus_set())

    def remember(self):
        if self.busy:
            return
        prefs = {k:self.options[k].get() for k in ("category","timestamp")}
        prefs["combined"] = self.mode.get() == MODES[1]
        try:
            core.set_setting(self.app.conn,PREF,json.dumps(prefs))
        except sqlite3.Error:
            self.tell("未能保存偏好，请检查本地数据目录。",True)
        else:
            self.version = self.revision()
            self.tell("已记住版式。备注、逾期和已完成事项下次仍默认关闭。")

    def reset(self):
        if self.busy:
            return
        for key,value in vars(data.Options()).items():
            self.options[key].set(value)
        self.preset.set("今天" if self.home_day == date.today() else data.PRESETS[4])
        self.start.set(str(self.home_day))
        self.end.set(str(self.home_day))
        self.mode.set(MODES[0])
        self.scale(0)
        self.request()

    def scroll_body(self,e):
        view = self.settings if e.x_root < self.canvas.winfo_rootx() else self.canvas
        view.yview_scroll(-int(e.delta/120),"units")
        return "break"

    def tell(self,message,error=False):
        self.status.configure(text=message,fg=self.s.error if error else self.s.green)

    def revision(self):
        c = self.app.conn
        return date.today(), c.total_changes, c.execute("PRAGMA data_version").fetchone()[0]

    def watch(self):
        if not self.busy and self.revision() != self.version:
            self.refresh()
        self.timer = self.after(1500,self.watch)

    def refresh(self):
        self.request()

    def enable(self,ready):
        self.ready = ready
        for b,allowed in ((self.copy_btn,True),(self.png,True),(self.pdf,True),
                          (self.prev,self.index>0),(self.next,self.index+1<len(self.pages or ()))):
            b.configure(state="normal" if ready and allowed else "disabled")

    def request(self,*_):
        if self.busy:
            self.dirty = True
            return
        self.version = self.revision()
        self.enable(False)
        if self.pending:
            self.after_cancel(self.pending)
        if self.job:
            self.job.cancel()
            self.job = None
            if self.poller:
                self.after_cancel(self.poller)
                self.poller = None
        self.index = 0
        if self.preset.get() in data.PRESETS[4:]:
            self.custom.pack(fill="x",before=self.span,pady=(7,0))
            f = self.fields[str(self.end)]
            if self.preset.get()==data.PRESETS[-1]:
                f.grid()
            else:
                f.grid_remove()
        else:
            self.custom.pack_forget()
        notes = self.options["notes"].get()
        self.hint.configure(text=("已包含备注，分享前请检查私人信息。" if notes else
                                  "无日期待办和逾期只在今天列出。便利贴仅显示一次。"),
                            fg=self.s.error if notes else self.s.secondary)
        self.tell("正在准备预览…")
        self.pending = self.after(115,self.prepare)

    def prepare(self):
        self.pending = None
        try:
            dates = data.interval(self.preset.get(), date.today(), self.start.get(), self.end.get())
        except ValueError as exc:
            self.span.configure(text="请检查日期")
            self.invalid(str(exc))
            return
        first,last = dates
        self.span.configure(text=f"{first}  至  {last}   ·   {(last-first).days+1} 天")
        opts = data.Options(**{k:v.get() for k,v in self.options.items()})
        self.submit(self.show, _preview,self.path,dates,opts,self.mode.get()==MODES[1])

    def submit(self,callback,fn,*args):
        job = self.job = _WORKER.submit(fn,*args)
        def poll():
            self.poller = None
            if self.job is not job:
                return
            while not self.progress.empty():
                i,n = self.progress.get()
                self.tell(f"正在导出  {i} / {n}，请稍候…")
            if not job.done():
                self.poller = self.after(32,poll)
                return
            self.job = None
            try:
                callback(job.result())
            except Exception as exc:
                if isinstance(exc,ValueError):
                    message = str(exc)
                elif isinstance(exc,MemoryError):
                    message = "可用内存不足，请缩短日期范围或分天导出。"
                elif isinstance(exc,sqlite3.Error):
                    message = "无法读取日程，请检查数据文件并刷新预览。"
                else:
                    message = safe_files.FAILED if self.busy else "无法绘制预览，请检查字体和程序素材后重试。"
                if self.busy:
                    self.finish("导出失败，请重试或另选位置。",True)
                    prompts.showerror("未能导出",message,parent=self)
                else:
                    self.invalid(message)
        self.poller = self.after(25,poll)

    def invalid(self,message):
        self.photo = self.image = self.snapshot = self.pages = None
        self.counter.configure(text="预览")
        self.canvas.delete("all")
        self.canvas.configure(scrollregion=(0,0,0,0))
        self.tell(message,True)

    def show(self,result):
        self.snapshot,self.pages,self.image = result
        n = len(self.pages)
        self.counter.configure(text=f"图片  {self.index+1} / {n}")
        self.copy_btn.configure(text="复制当前图片" if n>1 else "复制图片")
        self.png.configure(text=f"保存 {n} 张图片" if n>1 else "保存图片")
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        self.draw()
        self.enable(True)
        text = f"{self.image.width} × {self.image.height}    ·    "
        if n>1:
            text += f"共 {n} 张，复制仅取当前图片。可导出 PDF 查看全部。"
        else:
            text += "高清图片可直接粘贴。分享前请检查私人信息。"
        self.tell(text)

    def turn(self,step):
        if self.ready and 0 <= self.index+step < len(self.pages):
            self.enable(False)
            self.index += step
            self.tell("正在切换图片…")
            self.submit(self.show,_preview,self.path,None,None,None,self.snapshot,self.pages,self.index)

    def resize(self,*_):
        if self.redraw:
            self.after_cancel(self.redraw)
        self.redraw = self.after(90,self.draw)

    def scale(self,delta):
        self.zoom = max(.5,min(2,self.zoom+delta)) if delta else 1.0
        if self.zoom>1:
            self.hbar.pack(side="bottom",fill="x",before=self.canvas)
        else:
            self.hbar.pack_forget()
        self.resize()

    def draw(self):
        if self.redraw:
            self.after_cancel(self.redraw)
            self.redraw = None
        if self.image is None:
            return
        c = self.canvas
        width = max(1,min(1600,round((c.winfo_width()-28)*self.zoom)))
        height = round(self.image.height*width/self.image.width)
        with self.image.resize((width,max(1,height)),Image.Resampling.BILINEAR,reducing_gap=2) as small:
            self.photo = ImageTk.PhotoImage(small,master=self)
        c.delete("all")
        c.create_image(max(14,c.winfo_width()//2-width//2),12,image=self.photo,anchor="nw")
        c.configure(scrollregion=(0,0,max(width+28,c.winfo_width()),height+24))

    def begin(self,text):
        self.busy = True
        self.enable(False)
        self.tell(text)

    def finish(self,message,error=False):
        self.busy = False
        self.enable(True)
        self.tell(message,error)
        if self.dirty:
            self.dirty = False
            self.request()

    def copy(self):
        if self.ready:
            self.begin("正在复制高清图片…")
            self.submit(self.copied,export.clipboard_data,self.image)

    def copied(self,formats):
        try:
            image_clipboard.put(self.winfo_id(),*formats)
        except OSError:
            self.finish("剪贴板不可用，请稍后重新复制，或点击「保存图片」。",True)
        else:
            self.finish("图片已复制，可以直接按 Ctrl+V 粘贴。")

    def save(self,pdf=False):
        if not self.ready:
            return
        self.begin("请选择保存位置。")
        ext = ".pdf" if pdf else ".png"
        many = not pdf and len(self.pages)>1
        try:
            path = filedialog.asksaveasfilename(parent=self,confirmoverwrite=False,
                title="选择文件名前缀和保存目录" if many else "保存随身日程",
                initialfile=export.filename(self.snapshot,ext),defaultextension=ext,
                filetypes=[("PDF 文档" if pdf else "PNG 图片","*"+ext)])
            if not path:
                self.finish("已取消保存。")
                return
            batch = export.targets(self.app.conn,path,self.pages,pdf)
            existing = sum(t.identity is not None for t in batch)
            if many or existing:
                message = (f"将保存 {len(batch)} 张图片到\n{batch[0].path.parent}\n"
                           f"从 {batch[0].path.name} 至 {batch[-1].path.name}。" if many else str(batch[0].path))
                if existing:
                    message += f"\n将替换 {existing} 个已有文件，确认覆盖吗？"
                if not prompts.askyesno("确认覆盖" if existing else "确认保存",message,parent=self):
                    self.finish("已取消保存。")
                    return
        except (ValueError, OSError, tk.TclError) as exc:
            self.finish("未保存，请另选位置或文件名。",True)
            prompts.showerror("不能保存",str(exc) if isinstance(exc,ValueError) else safe_files.FAILED,parent=self)
            return
        self.tell("正在准备导出…")
        def done(n):
            self.finish(f"已保存 {n} 页 PDF。" if pdf else f"已保存 {n} 张高清图片。")
        self.submit(done,_publish,self.path,batch,self.snapshot,self.pages,pdf,self.progress)

    def close(self,*_):
        if self.popup:
            self.popup.dismiss()
        elif self.busy:
            self.tell("请等待当前导出完成后再关闭。")
        else:
            self.destroy()
        return "break"

    def destroy(self):
        for handle in (self.timer,self.poller,self.pending,self.redraw):
            if handle:
                self.after_cancel(handle)
        if self.job:
            self.job.cancel()
            self.job = None
        self.app.portable_window = None
        self.image = self.photo = self.snapshot = self.pages = None
        super().destroy()
        self.options.clear()
        self.fields.clear()
        self.checks.clear()
