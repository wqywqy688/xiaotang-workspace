from __future__ import annotations

import argparse
import calendar
import ctypes
import os
import sys
import wood_ui
import traceback
import winsound

if __name__=="__main__":
    sys.modules["app"]=sys.modules[__name__]
from datetime import date, datetime, timedelta
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, ttk
import prompts as messagebox

import flow,day_drawer
import design
import composer
import daily
import desk
import skins
import priority
import core

UI_FONT = "Microsoft YaHei UI"
globals().update(skins.PALETTE)
KIND_COLORS=skins.KIND_COLORS
from product import VERSION
WINDOW_TITLE = f"{core.APP_NAME} {VERSION} · {skins.NAME}"


def enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def resource_path(relative: str) -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    return Path(__file__).resolve().parent / relative


def date_part(value: str | None) -> str:
    return (value or "")[:10]


def next_monday() -> date:
    today = date.today()
    days = (7 - today.weekday()) % 7
    if days == 0:
        days = 7
    return today + timedelta(days=days)


def shorten(text: str, length: int) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= length:
        return text
    return text[: max(0, length - 1)] + "…"


def text_color_on(color: str) -> str:
    try:
        red = int(color[1:3], 16)
        green = int(color[3:5], 16)
        blue = int(color[5:7], 16)
    except (ValueError, TypeError):
        return desk.art.CREAM
    luminance = (0.299 * red + 0.587 * green + 0.114 * blue) / 255
    return "#1F2A2E" if luminance > 0.62 else desk.art.CREAM


TAG_BG = {"重要":ORANGE,"一般":HEADING_BG,"立即处理":RED,"尽快处理":ORANGE,
          "近期处理":TEAL2,"无需着急":SOFT_BG,"待完成":SELECT_BG,"已完成":HEADING_BG,
          "已逾期":RED,"进行中":HOVER_BG}
TAG_FG = {key: TEXT if key in ("一般","无需着急","待完成","已完成","进行中")
          else text_color_on(color) for key,color in TAG_BG.items()}


def summarize_items(items: list[str], limit: int = 5) -> str:
    if not items:
        return "—"
    text = "、".join(items[:limit])
    if len(items) > limit:
        text += f"…（共{len(items)}项）"
    return text


DISPLAY_STATUS = ["待处理",*core.STATUSES[1:]]

def priority_text(task):
    return core.importance_label(task["importance"])+" · "+core.urgency_label(task["urgency"])


class ScoreControl(tk.Frame):
    """Slider + minus/plus + numeric entry + text category, kept in sync."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        choices: list[str],
        label_for,
        value_for_choice: dict[str, int],
        initial: int = 50,
    ):
        super().__init__(parent, bg=WHITE)
        self._label_for = label_for
        self._value_for_choice = value_for_choice
        self._updating = False
        self.value_var = tk.DoubleVar(value=initial)
        self.entry_var = tk.StringVar()
        self.choice_var = tk.StringVar()
        self.value_var.trace_add("write", self._on_value_change)

        self.on_manual = lambda: None
        bar = tk.Frame(self,bg=WHITE)
        bar.pack(fill="x")
        for label in sorted(choices,key=value_for_choice.get):
            ttk.Radiobutton(bar,text=label,variable=self.choice_var,value=label,
                style="Segment.TRadiobutton",takefocus=True,
                command=self._on_choice).pack(side="left",padx=1)
        tk.Label(bar,textvariable=self.entry_var,font=(UI_FONT,8),fg=MUTED,bg=WHITE,width=4).pack(side="left")
        fine = tk.Frame(self,bg=WHITE)
        def toggle():
            if fine.winfo_manager():
                fine.pack_forget()
            else:
                fine.pack(fill="x")
            top = self.winfo_toplevel()
            top.update_idletasks()
            top.geometry(f"{top.winfo_width()}x{min(top.winfo_screenheight()-100,max(top.winfo_height(),top.winfo_reqheight()))}")
        ttk.Button(bar,text="精细调整",command=toggle,style="Small.TButton").pack(side="right")
        tk.Button(
            fine, text="−", width=2, command=lambda: self.step(-1),
            bg=WHITE, fg=TEXT, activebackground=HOVER_BG, relief="flat",
            borderwidth=1, highlightthickness=0, cursor="hand2", font=(UI_FONT, 11, "bold"),
        ).pack(side="left")
        self.scale = ttk.Scale(fine, from_=0, to=100, variable=self.value_var)
        self.scale.pack(side="left", fill="x", expand=True, padx=4)
        tk.Button(
            fine, text="+", width=2, command=lambda: self.step(1),
            bg=WHITE, fg=TEXT, activebackground=HOVER_BG, relief="flat",
            borderwidth=1, highlightthickness=0, cursor="hand2", font=(UI_FONT, 11, "bold"),
        ).pack(side="left")
        self.entry = ttk.Entry(fine, textvariable=self.entry_var, width=4, justify="center")
        self.entry.pack(side="left", padx=(6, 4))
        self.entry.bind("<FocusOut>", lambda _event: self._normalize_entry())
        self.entry.bind("<Return>", lambda _event: self._normalize_entry())
        self.entry_var.trace_add("write", self._on_entry_change)
        self.set_value(initial)

    def _clamp(self, value) -> int:
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError):
            return 50
        return max(0, min(100, number))

    def set_value(self, value) -> None:
        number = self._clamp(value)
        if self._updating:
            return
        self._updating = True
        self.value_var.set(float(number))
        self.entry_var.set(str(number))
        self.choice_var.set(self._label_for(number))
        self._updating = False

    def get(self) -> int:
        return self._clamp(self.value_var.get())

    def step(self, delta: int) -> None:
        self.on_manual()
        self.set_value(self.get() + delta)

    def _on_value_change(self, *_args) -> None:
        if self._updating:
            return
        self.on_manual()
        number = self._clamp(self.value_var.get())
        self._updating = True
        self.entry_var.set(str(number))
        self.choice_var.set(self._label_for(number))
        self._updating = False

    def _on_entry_change(self, *_args) -> None:
        if self._updating:
            return
        text = self.entry_var.get().strip()
        if not text:
            return
        if not text.isdecimal() or len(text)>7:
            return
        number = int(text)
        if 0 <= number <= 100:
            self.value_var.set(float(number))

    def _normalize_entry(self) -> None:
        text = self.entry_var.get().strip()
        if not text:
            self.set_value(self.get())
        elif text.isdecimal() and len(text)<=7:
            if int(text)!=self.get():
                self.on_manual()
            self.set_value(int(text))
        else:
            self.set_value(self.get())

    def _on_choice(self, _event=None) -> None:
        value = self._value_for_choice.get(self.choice_var.get())
        if value is not None:
            self.on_manual()
            self.set_value(value)


class PriorityDialog(tk.Toplevel):
    def mode_row(self):
        row = tk.Frame(self.urgency_control,bg=WHITE)
        row.pack(fill="x",pady=3)
        self.mode,self.minutes,self.reason = tk.StringVar(),tk.StringVar(),tk.StringVar()
        for label,key in (("自动判断","auto"),("手动设置","manual")):
            ttk.Radiobutton(row,text=label,variable=self.mode,value=key,style="Segment.TRadiobutton").pack(side="left")
        tk.Label(row,text="预计(分)",bg=WHITE).pack(side="left")
        ttk.Entry(row,width=5,textvariable=self.minutes).pack(side="left")
        tk.Label(self.urgency_control,textvariable=self.reason,bg=WHITE,fg=MUTED,font=(UI_FONT,8)).pack(anchor="w")

    def start_preview(self,task):
        self.mode.set((task or {}).get("urgency_mode","auto"))
        self.minutes.set((task or {}).get("minutes") or "")
        self.urgency_control.on_manual = lambda: self.mode.set("manual")
        for var in (self.minutes,self.due_date_var,self.due_time_var,self.mode):
            var.trace_add("write",self.preview)
        self.tick_preview()
        self.bind("<Destroy>",lambda e:self.after_cancel(self._preview_job) if e.widget==self else None,add="+")

    def tick_preview(self):
        self.preview()
        self._preview_job=self.after(30000,self.tick_preview)

    def preview(self,*args):
        try:
            due=core.parse_due_input(date.today().isoformat(),self.repeat_time_var.get() or "23:59")
            value,hint = priority.evaluate(due,int(self.minutes.get() or 0))
        except ValueError:
            self.reason.set("请检查时间和耗时")
            return
        if self.mode.get()=="auto":
            self.urgency_control.set_value(value)
        elif hint!="已逾期":
            hint = "已锁定手动值"
        self.reason.set(hint)


class TaskDialog(composer.TaskForm):
    def __init__(self, app, task=None, default_date=None, **context):
        super().__init__(app,sys.modules[__name__],task,default_date,**context)


class DailyTemplateDialog(PriorityDialog):
    def __init__(self, parent: tk.Widget, app: "DirectorDeskApp", template: dict | None = None):
        super().__init__(parent)
        self.app = app
        self.template = template
        self.result = False
        self.title("编辑周期任务 · 每天" if template else "新建周期任务 · 每天")
        self.configure(bg=WHITE)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _event: self._cancel())
        self._build()
        self._fill()
        self.due_date_var = tk.StringVar()
        self.due_time_var = self.repeat_time_var
        self.start_preview(template)
        self.update_idletasks()
        self._center_over_parent(parent)
        self.grab_set()
        self.title_entry.focus_set()
        flow.guard(self,lambda:flow.form_data(self))
        design.fade(self)

    def _center_over_parent(self, parent: tk.Widget) -> None:
        self.update_idletasks()
        width = min(self.winfo_screenwidth()-48,max(self.form.winfo_reqwidth()+58,min(1080,int(self.app.winfo_width()*.84))))
        height = min(self.winfo_screenheight()-100,self.form.winfo_reqheight()+32)
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{max(0,min(x,self.winfo_screenwidth()-width-18))}+{max(0,min(y,self.winfo_screenheight()-height-80))}")

    def _build(self) -> None:
        self.form = form = design.scroll_form(self,WHITE)
        form.grid_columnconfigure(1, weight=1)
        form.grid_columnconfigure(3, weight=1)
        self.title_var = tk.StringVar()
        self.kind_var = tk.StringVar(value="规定动作")
        self.repeat_time_var = tk.StringVar()

        tk.Label(form, text="事项", bg=WHITE, fg=TEXT, font=(UI_FONT, 10), anchor="w").grid(
            row=0, column=0, sticky="w", pady=(0, 8)
        )
        self.title_entry = ttk.Entry(form, textvariable=self.title_var, font=(UI_FONT, 11))
        self.title_entry.grid(row=0, column=1, columnspan=3, sticky="ew", pady=(0, 8))

        tk.Label(form, text="类型", bg=WHITE, fg=TEXT, font=(UI_FONT, 10), anchor="w").grid(
            row=1, column=0, sticky="w", pady=(0, 4)
        )
        wood_ui.Choice(
            form, textvariable=self.kind_var, values=core.KINDS, state="readonly", width=14,
        ).grid(row=1, column=1, sticky="w", pady=(0, 4))
        tk.Label(form, text="每天截止时间", bg=WHITE, fg=TEXT, font=(UI_FONT, 10), anchor="w").grid(
            row=1, column=2, sticky="w", padx=(18, 6), pady=(0, 4)
        )
        ttk.Entry(form, textvariable=self.repeat_time_var, width=9).grid(
            row=1, column=3, sticky="w", pady=(0, 4)
        )
        tk.Label(
            form, text="时间格式 HH:MM；留空表示当天结束（23:59）前完成。",
            bg=WHITE, fg=MUTED, font=(UI_FONT, 9), anchor="w",
        ).grid(row=2, column=1, columnspan=3, sticky="w", pady=(0, 10))

        tk.Label(form, text="重要程度", bg=WHITE, fg=TEXT, font=(UI_FONT, 10), anchor="w").grid(
            row=3, column=0, sticky="w"
        )
        self.importance_control = ScoreControl(
            form, choices=core.IMPORTANCE_CHOICES,
            label_for=core.importance_label,
            value_for_choice=core.IMPORTANCE_TEXT_VALUES, initial=50,
        )
        choices=tk.Frame(form,bg=WHITE)
        choices.grid(row=3,column=1,columnspan=3,sticky="ew",pady=6)
        composer.binary(choices,self.importance_control,"importance",("重要","一般"))
        tk.Label(form, text="紧急程度", bg=WHITE, fg=TEXT, font=(UI_FONT, 10), anchor="w").grid(
            row=4, column=0, sticky="w", pady=(4, 8)
        )
        self.urgency_control = ScoreControl(
            form, choices=core.URGENCY_CHOICES,
            label_for=core.urgency_label,
            value_for_choice=core.URGENCY_TEXT_VALUES, initial=50,
        )
        choices=tk.Frame(form,bg=WHITE)
        choices.grid(row=4,column=1,columnspan=3,sticky="ew",pady=6)
        composer.binary(choices,self.urgency_control,"urgency",("紧急","不紧急"))

        modes=tk.Frame(choices,bg=WHITE)
        modes.pack(side="right")
        self.mode,self.minutes,self.reason=tk.StringVar(),tk.StringVar(),tk.StringVar()
        for label,key in (("自动","auto"),("手动","manual")):
            ttk.Radiobutton(modes,text=label,variable=self.mode,value=key,style="Segment.TRadiobutton").pack(side="left")
        tk.Label(modes,text="耗时(分)",bg=WHITE,fg=TEXT).pack(side="left")
        ttk.Entry(modes,width=5,textvariable=self.minutes).pack(side="left")
        tk.Label(form,textvariable=self.reason,bg=WHITE,fg=MUTED,font=(UI_FONT,9)).grid(row=6,column=0,columnspan=4,sticky="w")
        tk.Label(form, text="日志 / 备注", bg=WHITE, fg=TEXT, font=(UI_FONT, 10), anchor="nw").grid(
            row=5, column=0, sticky="nw", pady=(0, 4)
        )
        notes_frame = tk.Frame(form, bg=WHITE)
        notes_frame.grid(row=5, column=1, columnspan=3, sticky="nsew", pady=(0, 12))
        form.grid_rowconfigure(5, weight=1)
        self.notes_text = tk.Text(
            notes_frame, height=5, width=48, wrap="word", font=(UI_FONT, 10), bg=INPUT_BG,
            fg=TEXT, relief="solid", borderwidth=1, highlightthickness=0, insertbackground=TEAL,
        )
        self.notes_text.pack(side="left", fill="both", expand=True)
        notes_scroll = ttk.Scrollbar(notes_frame, orient="vertical", command=self.notes_text.yview)
        self.notes_text.configure(yscrollcommand=notes_scroll.set)
        notes_scroll.pack(side="right", fill="y")

        buttons = tk.Frame(form, bg=WHITE)
        buttons.grid(row=7, column=0, columnspan=4, sticky="e", pady=(6, 0))
        ttk.Button(buttons, text="取消", command=self._cancel, style="Secondary.TButton").pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="保存", command=self._save, style="Primary.TButton").pack(side="right")

    def _fill(self) -> None:
        if self.template:
            self.title_var.set(self.template.get("title", ""))
            self.kind_var.set(self.template.get("kind", "规定动作"))
            self.repeat_time_var.set(self.template.get("repeat_time", ""))
            self.importance_control.set_value(self.template.get("importance", 50))
            self.urgency_control.set_value(self.template.get("urgency", 50))
            self.notes_text.insert("1.0", self.template.get("notes", ""))
        else:
            self.kind_var.set("规定动作" if "规定动作" in core.KINDS else "其他")
            self.importance_control.set_value(25)
            self.urgency_control.set_value(12)

    def _save(self) -> None:
        if self.minutes.get() and (not self.minutes.get().isdecimal() or len(self.minutes.get())>7):
            return messagebox.showwarning("预计耗时","请输入最多七位非负整数",parent=self)
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("提示", "请填写事项标题。", parent=self)
            return
        payload = {
            "title": title,
            "kind": self.kind_var.get(),
            "urgency_mode":self.mode.get(),"minutes":self.minutes.get(),
            "repeat_time": self.repeat_time_var.get().strip(),
            "importance": self.importance_control.get(),
            "urgency": self.urgency_control.get(),
            "notes": self.notes_text.get("1.0", "end").strip(),
        }
        try:
            if self.template:
                core.update_daily_template(self.app.conn, int(self.template["id"]), payload)
            else:
                core.create_daily_template(self.app.conn, payload)
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc), parent=self)
            return
        self.result = True
        self.destroy()

    def _cancel(self):
        return self.cancel_edit()


class DailyTemplateManager(tk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,bg=WHITE)
        self.app=app
        self._build()
        self.refresh()

    def _build(self) -> None:
        header = tk.Frame(self, bg=WHITE)
        header.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(header, text="周期任务", bg=WHITE, fg=TEAL2, font=(UI_FONT, 13, "bold")).pack(side="left")
        tk.Label(
            self, text="每天自动生成。修改规则只影响今天未完成的任务及以后生成的任务。",
            bg=WHITE, fg=MUTED, font=(UI_FONT, 9), anchor="w", justify="left", wraplength=700,
        ).pack(fill="x", padx=18, pady=(0, 10))

        tree_frame = tk.Frame(self, bg=WHITE)
        tree_frame.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(tree_frame, columns=("title", "time", "kind", "priority"), show="headings",
                                 height=1, selectmode="browse")
        for key, label, width, anchor in [
            ("title", "事项", 185, "w"), ("priority","优先级",170,"center"), ("time", "每天截止时间", 155, "center"),
            ("kind", "类型", 90, "center"),
        ]:
            self.tree.heading(key, text=label, anchor=anchor)
            self.tree.column(key, width=width, anchor=anchor, stretch=(key == "title"))
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Double-1>", lambda _event: self._edit())

        buttons = tk.Frame(self, bg=WHITE)
        buttons.pack(fill="x", padx=18, pady=(0, 16))
        ttk.Button(buttons, text="编辑", command=self._edit, style="Secondary.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="删除", command=self._delete, style="Secondary.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="返回今日执行", command=self._close, style="Secondary.TButton").pack(side="right")

    def refresh(self) -> None:
        if not self.winfo_exists():
            return
        for child in self.tree.get_children():
            self.tree.delete(child)
        for template in core.list_daily_templates(self.app.conn):
            self.tree.insert(
                "", "end", iid=str(template["id"]),
                values=(
                    shorten(template.get("title", ""), 34),
                    core.cycles.LABELS[template["repeat_rule"]]+" "+(template.get("repeat_time") or "全天"),
                    template.get("kind", "规定动作"),
                    "自动判断" if template["urgency_mode"]=="auto" else priority_text(template),
                ),
            )

    def _selected_id(self) -> int | None:
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选择一条周期任务。", parent=self)
            return None
        try:
            return int(selected[0])
        except (TypeError, ValueError):
            return None

    def _edit(self) -> None:
        template_id = self._selected_id()
        if template_id is None:
            return
        template = core.get_task(self.app.conn, template_id)
        if not template:
            return
        dialog = TaskDialog(self.app,template)
        self.app.wait_window(dialog)
        if dialog.result:
            self.app.after_idle(self.app.refresh_current)

    def _delete(self) -> None:
        template_id = self._selected_id()
        if template_id is None:
            return
        template = core.get_task(self.app.conn, template_id)
        if not template:
            return
        if not messagebox.askyesno(
            "确认删除",
            f"删除周期任务“{shorten(template.get('title', ''), 30)}”？\n"
            "规则和未完成实例移入回收站。保留已完成和已归档的记录。",
            parent=self,
        ):
            return
        import actions
        ticket=core.delete_daily_template(self.app.conn, template_id)
        actions.removed(self.app,"周期系列",ticket)
        self.app.after_idle(self.app.refresh_current)

    def _close(self) -> None:
        self.app.show_daily("今日执行")


class StickyWindow(tk.Toplevel):
    def __init__(self, app: "DirectorDeskApp"):
        super().__init__(app)
        self.app = app
        self.title("周期清单")
        self.configure(bg=BG)
        self.geometry("540x620")
        self.minsize(460, 420)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.topmost_var = tk.BooleanVar(value=False)
        self._build()
        self.refresh()

    def _build(self) -> None:
        from desk_art import CREAM, SAGE, GREEN, MUTED
        s=wood_ui.ui.theme(self)
        self.configure(bg=CREAM)
        header=tk.Frame(self,bg=CREAM)
        header.pack(fill="x",padx=18,pady=(14,10))
        tk.Label(header,text="周期清单",bg=CREAM,fg=GREEN,font=s.font(23,True)).pack(side="left")
        wood_ui.action(header,"",self._close,"subtle","close").pack(side="right",ipadx=6,ipady=5)
        wood_ui.check(header,text=" 置顶",variable=self.topmost_var,command=self._toggle_topmost,
                      bg=CREAM,fg=GREEN,font=s.font(16)).pack(side="right",padx=8)
        toolbar=tk.Frame(self,bg=SAGE,padx=12,pady=8)
        toolbar.pack(fill="x",padx=14)
        self.date_label=tk.Label(toolbar,text="",bg=SAGE,fg=GREEN,font=s.font(15,True))
        self.date_label.pack(side="left")
        self.remaining=tk.Label(toolbar,bg=SAGE,fg=GREEN,font=s.font(15))
        self.remaining.pack(side="right")
        footer=tk.Frame(self,bg=CREAM)
        footer.pack(side="bottom",fill="x",padx=14,pady=(6,14))
        wood_ui.action(footer,"完成记录",lambda:self.app.show_daily("完成记录"),"plain").pack(side="left",ipadx=10,ipady=6)
        wood_ui.action(footer,"管理周期任务",self._manage_templates,"prime").pack(side="right",ipadx=12,ipady=6)
        body=tk.Frame(self,bg=CREAM)
        body.pack(fill="both",expand=True,padx=14,pady=8)
        self.canvas=tk.Canvas(body,bg=CREAM,highlightthickness=0,bd=0,yscrollincrement=20)
        self.canvas.pack(fill="both",expand=True)
        wood_ui.auto_bar(body,self.canvas)
        self.inner=tk.Frame(self.canvas,bg=CREAM)
        self.window_id=self.canvas.create_window((0,0),window=self.inner,anchor="nw")
        self.inner.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",self._layout_rows)
        self.bind("<MouseWheel>",self._mousewheel)
        self.bind("<Escape>",lambda e:self._close())
        self._last_rows=None
        self._titles=[]

    def _layout_rows(self,event):
        self.canvas.itemconfigure(self.window_id,width=event.width)
        for title in self._titles:
            title.configure(wraplength=max(130,event.width-135))

    def _mousewheel(self, event) -> None:
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _toggle_topmost(self) -> None:
        self.attributes("-topmost", bool(self.topmost_var.get()))

    def refresh(self) -> None:
        if not self.winfo_exists():
            return
        core.ensure_daily_instances(self.app.conn)
        today = date.today()
        instances = core.list_daily_instances(self.app.conn, today)
        done,left=daily.progress(instances)
        state=(today,instances,[core.is_overdue(t) for t in instances])
        if state==self._last_rows:
            return
        from desk_art import CREAM, GREEN, MUTED, INK
        s=wood_ui.ui.theme(self)
        self.date_label.configure(text=f"{today.month}月{today.day}日  {core.chinese_weekday(today)}")
        self.remaining.configure(text=f"剩余 {left} 条   ·   已完成 {done} / {len(instances)}")
        self._titles=[]
        for child in self.inner.winfo_children():
            child.destroy()
        if not instances:
            tk.Label(self.inner,text="今天暂无任务，点击「管理周期任务」添加计划。",
                     bg=CREAM,fg=MUTED,font=s.font(16)).pack(pady=32)
        for task in instances:
            key=task["id"]
            completed=task["status"]=="已完成"
            late=core.is_overdue(task)
            row=tk.Frame(self.inner,bg=CREAM,highlightthickness=0)
            row.pack(fill="x")
            var=tk.BooleanVar(row,value=completed)
            toggle=wood_ui.check(row,variable=var,command=lambda k=key,v=var:self._toggle_task(k,v),bg=CREAM)
            toggle.pack(side="left",padx=(4,10))
            toggle.bind("<FocusIn>",lambda e,r=row:self._reveal(r))
            status="已完成" if completed else "已逾期" if late else "待处理"
            tk.Label(row,text=status,bg=CREAM,fg=MUTED if completed else "#a44932" if late else GREEN,
                     font=s.font(14)).pack(side="right",padx=8)
            text=tk.Frame(row,bg=CREAM)
            text.pack(side="left",fill="both",expand=True,pady=10)
            label=tk.Label(text,text=task["title"],bg=CREAM,fg=MUTED if completed else INK,
                           anchor="w",justify="left",font=s.font(17,True),
                           wraplength=max(130,self.canvas.winfo_width()-135))
            label.pack(fill="x")
            self._titles.append(label)
            tk.Label(text,text=daily.execution_time(task)+"   ·   "+priority_text(task),
                     font=s.font(14),bg=CREAM,fg=MUTED,anchor="w").pack(fill="x")
            tk.Frame(row,bg="#e6ddce",height=1).place(relx=0,rely=1,relwidth=1,anchor="sw")
        self._last_rows=state

    def _reveal(self,row):
        y=row.winfo_y()
        height=self.canvas.winfo_height()
        if y<self.canvas.canvasy(0) or y+row.winfo_height()>self.canvas.canvasy(height):
            self.canvas.yview_moveto(y/max(1,self.inner.winfo_height()))

    def _toggle_task(self, task_id: int, var: tk.BooleanVar) -> None:
        self.app.toggle_daily(task_id,var.get())

    def _manage_templates(self) -> None:
        self.app.open_template_manager()

    def _close(self) -> None:
        self.app.sticky_window = None
        self.destroy()


class AlmanacDialog(tk.Toplevel):
    def __init__(self, parent: tk.Widget, initial_date: date):
        super().__init__(parent)
        self.title("黄历")
        self.configure(bg=WHITE)
        self.geometry("540x600")
        self.minsize(460, 420)
        self.transient(parent)
        self.date_var = tk.StringVar(value=initial_date.isoformat())
        self._build()
        self._show(initial_date)
        self.grab_set()

    def _build(self):
        import overlays
        overlays.almanac(self)

    def _shift(self, delta: int) -> None:
        try:
            day = date.fromisoformat(self.date_var.get().strip())
            self._show(day + timedelta(days=delta))
        except ValueError:
            messagebox.showwarning("提示", "日期格式应为 YYYY-MM-DD。", parent=self)

    def _today(self) -> None:
        self._show(date.today())

    def _show_from_entry(self) -> None:
        try:
            day = date.fromisoformat(self.date_var.get().strip())
        except ValueError:
            messagebox.showwarning("提示", "日期格式应为 YYYY-MM-DD。", parent=self)
            return
        self._show(day)

    def _show(self,day):
        import overlays
        overlays.show_day(self,day)


class DetailPanel(tk.Frame):
    def __init__(self, parent: tk.Widget):
        super().__init__(parent, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        self.configure(width=260)
        self.pack_propagate(False)
        self.notes=tk.Text(self,width=1,height=1,wrap="char",font=(UI_FONT,9),bg=WHITE,fg=TEXT,
            relief="flat",padx=10,pady=10,spacing3=4)
        scroll=ttk.Scrollbar(self,command=self.notes.yview)
        scroll.pack(side="right",fill="y")
        self.notes.configure(yscrollcommand=scroll.set)
        self.notes.pack(fill="both",expand=True)
        self.notes.tag_configure("title",font=(UI_FONT,11,"bold"),foreground=TEAL2,spacing3=10)
        self.clear()

    def clear(self):
        self.show_message("未选择事项","从左侧选择一条事项，查看详细内容。")

    def show_message(self,title,body):
        self.notes.configure(state="normal")
        self.notes.delete("1.0","end")
        self.notes.insert("end",title+"\n","title")
        self.notes.insert("end",body)
        self.notes.yview_moveto(0)
        self.notes.configure(state="disabled")

    def show(self,task):
        self.show_message(task["title"],"\n".join(self._metadata(task))+"\n\n日志 / 备注\n"+(task.get("notes") or "（无）"))

    @staticmethod
    def _metadata(task: dict) -> list[str]:
        lines = [
            f"截止：{core.format_task_due(task)}",
            f"类型 / 状态：{task.get('kind', '')} · {task.get('status', '').replace('待办','待处理')}",
            f"完成状态：{core.completion_state(task)}",
            f"来源 / 交办领导：{task.get('source') or '—'}",
            f"地点：{task.get('location') or '—'}",
            f"{priority_text(task)} · {task.get('importance', 0)} / {task.get('urgency', 0)}",
        ]
        if task.get("span_start") and task.get("span_end"):
            lines.insert(
                1, f"时间段：{task.get('span_start')} 至 {task.get('span_end')}"
            )
        if task.get("remind_at"):
            lines.append(f"提醒：{task.get('remind_option', '')}（{core.format_due(task.get('remind_at'))}）")
        else:
            lines.append("提醒：不提醒")
        return lines

class TodayDetail(tk.Frame):
    """Keep the actions visible while the selection's full text scrolls."""

    def __init__(self, parent: tk.Widget):
        super().__init__(parent, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        self.actions = tk.Frame(self, bg=WHITE)
        self.actions.pack(fill="x", padx=12, pady=(6, 4))
        tk.Label(self.actions, text="事项详情", bg=WHITE, fg=TEAL2,
                 font=(UI_FONT, 10, "bold")).pack(side="left")
        self.content = tk.Text(
            self, width=1, height=1, wrap="word", font=(UI_FONT, 10), bg=WHITE, fg=TEXT,
            relief="flat", highlightthickness=0, spacing3=3, state="disabled",
        )
        self.content.tag_configure("title", font=(UI_FONT, 12, "bold"), spacing3=5)
        scroll = ttk.Scrollbar(self, command=self.content.yview)
        scroll.pack(side="right", fill="y")
        self.content.configure(yscrollcommand=scroll.set)
        self.content.pack(fill="both", expand=True, padx=14, pady=(0, 6))

    def clear(self) -> None:
        self._render("未选择事项", "从上方选择一条事项，查看详细内容。")

    def show(self, task: dict) -> None:
        meta = "      ".join(DetailPanel._metadata(task))
        self._render(task.get("title", ""), f"{meta}\n日志 / 备注：{task.get('notes') or '（无）'}")

    def _render(self, title: str, body: str) -> None:
        self.content.configure(state="normal")
        self.content.delete("1.0", "end")
        self.content.insert("end", title + "\n", "title")
        self.content.insert("end", body)
        self.content.yview_moveto(0)
        self.content.configure(state="disabled")


class DirectorDeskApp(flow.Navigation,tk.Tk):
    def __init__(self, db_path: str | None = None):
        super().__init__()
        global UI_FONT
        UI_FONT = design.font_family(self)
        self.conn = core.connect(db_path)
        import center
        center.sync_colors(self.conn)
        core.ensure_daily_instances(self.conn)
        self.db_path = Path(db_path) if db_path else core.default_db_path()
        self.sticky_window: StickyWindow | None = None
        self.template_manager_window=None
        self.daily_tab="今日执行"
        self.daily_focus=None
        # Older databases may contain arbitrary theme JSON. Leave it untouched for rollback.
        self.theme_name = skins.NAME
        self.title(WINDOW_TITLE)
        self.configure(bg=BG)
        self.resizable(True, True)
        self.geometry(self._default_geometry())
        self.minsize(330, 380)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Control-n>", lambda _event: self.new_task())
        self.bind("<F5>", lambda _event: self.refresh_current())

        icon = resource_path("assets/app.ico")
        if icon.exists():
            try:
                self.iconbitmap(str(icon))
            except tk.TclError:
                pass

        self.current_view = "today"
        self.page_title_text = "今日"
        self.query_date = date.today()
        self.cal_year = date.today().year
        self.cal_month = date.today().month
        self.cal_selected = date.today()

        self.list_state={}

        self.style = ttk.Style(self)
        self._setup_style()
        self._build_shell()
        self.drawer=day_drawer.DayPanel(self)
        self.setup_navigation()
        start=core.get_setting(self.conn,"start.view","today")
        self.show_view(start if start in flow.PRIMARY else "today")
        self._last_date = date.today()
        self._checked = core.now_str()
        from pet import Companion
        self.pet = Companion(self)
        self.after(150, self._update_clock)
        self.after(1500, self._check_reminders)

    def _default_geometry(self) -> str:
        width = min(1840, max(330, self.winfo_screenwidth() - 96))
        height = min(round(width/1.6), max(380, self.winfo_screenheight() - 100))
        width = min(width,round(height*1.6))
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 10)
        return f"{width}x{height}+{x}+{y}"

    def _setup_style(self) -> None:
        style = self.style
        try:
            if style.theme_use()!="clam":style.theme_use("clam")
        except tk.TclError:
            pass
        design.configure(style,UI_FONT,TEAL,WHITE,TEXT,HOVER_BG,BORDER,DISABLED_FG,RED)
        design.widgets(style,UI_FONT,TEAL,WHITE,TEXT,HOVER_BG,BORDER,DISABLED_FG,RED,TEAL2,HEADING_BG,SELECT_BG,HEADING_ACTIVE_BG,INPUT_BG,SCALE_TROUGH)

        style.configure(".",background=WHITE,foreground=TEXT,troughcolor=BG,bordercolor=BORDER,
            lightcolor=BORDER,darkcolor=BORDER,selectbackground=SELECT_BG,selectforeground=TEXT)
        style.configure("TEntry",foreground=TEXT,insertcolor=TEXT)
        style.configure("TCombobox",foreground=TEXT,arrowcolor=TEXT)
        style.map("TCombobox",fieldbackground=[("readonly",INPUT_BG)],foreground=[("readonly",TEXT)],
            selectbackground=[("readonly",INPUT_BG)],selectforeground=[("readonly",TEXT)])
        style.map("TButton",background=[("active",HOVER_BG)],foreground=[("disabled",DISABLED_FG)])
        style.map("Primary.TButton",foreground=[("disabled",MUTED),("!disabled",text_color_on(TEAL))],
            background=[("disabled",SOFT_BG),("pressed",TEAL2),("active",TEAL2)])
        for opt,color in (("background",WHITE),("foreground",TEXT),("selectBackground",SELECT_BG),("selectForeground",TEXT)):
            self.option_add("*TCombobox*Listbox."+opt,color)

        wood_ui.install(self)

    def _build_shell(self) -> None:
        self.workspace=design.viewport(self,BG)
        self.desk=desk.Desk(self)
        self.bind("<Alt-p>", lambda e: desk.portable.open_window(self, self.desk.home_day)
                  if self.current_view == "today" and not self.grab_current() else None)
        self.content=content=tk.Frame(self.workspace,bg=BG)
        header = tk.Frame(content, bg=BG)
        header.pack(fill="x", padx=24, pady=(18, 8))
        self.return_button=ttk.Button(header,text="‹ 返回",command=self.back,style="Small.TButton")
        self.return_button.pack(side="left",padx=(0,14))
        self.page_title = tk.Label(header, text="今日", bg=BG, fg=TEXT,
                                   font=(UI_FONT, 19, "bold"), anchor="w")
        self.page_title.pack(side="left")
        self.today_hint=tk.Label(header,text="今天的安排、无日期待办和逾期事项",bg=BG,fg=MUTED,font=(UI_FONT,-14))
        self.new_task_button = ttk.Button(
            header, text="＋ 新建事项", style="Primary.TButton", command=self.new_task,
        )
        self.new_task_button.pack(side="right")
        self.sticky_button = ttk.Button(
            header, text="周期清单悬窗", style="Secondary.TButton", command=self.open_sticky_window,
        )
        self.sticky_button.pack(side="right", padx=(0, 8))

        self.view_area = tk.Frame(content, bg=BG)
        self.view_area.pack(fill="both", expand=True, padx=24, pady=(0, 20))

    def show_all_tasks(self):
        self.navigate("all")

    def _update_clock(self) -> None:
        now = datetime.now()
        new_date = now.date()
        if getattr(self,"quad_drag",None) or self.desk.moving or self.grab_current():
            self.after(1000,self._update_clock)
            return
        stamp = now.strftime(core.TIME_FMT)
        crossed = self.conn.execute("""SELECT 1 FROM active_tasks WHERE due_at>=? AND due_at<?
            AND repeat_rule='' AND status NOT IN ('已完成','已归档') LIMIT 1""",(self._checked,stamp)).fetchone()
        self._checked = stamp
        changed = priority.refresh(self.conn,now)
        if self.current_view=="quadrant" and not self.manual_order:
            ordered = sorted(self.quad_tasks,key=priority.order)
            changed = changed or ordered!=self.quad_tasks
        if self._last_date != new_date or changed or crossed:
            if self._last_date!=new_date:self.desk.rollover(self._last_date,new_date)
            if self.cal_selected == self._last_date:
                self.cal_selected = new_date
                self.cal_year,self.cal_month = new_date.year,new_date.month
            if self._last_date!=new_date:core.records.maintain(self.conn)
            self._last_date = new_date
            core.ensure_daily_instances(self.conn,None if new_date==date.today() else new_date)
            if self.current_view in {"today", "list", "calendar", "all", "todos", "quadrant", "daily","board","month","cycles"}:
                self.refresh_current()
            else:
                self._refresh_auxiliary_windows()
        self.after(15000, self._update_clock)

    def _clear_view(self) -> None:
        for child in self.view_area.winfo_children():
            child.destroy()

    def open_day(self,day):
        same=self.current_view=="month" and (self.cal_year,self.cal_month)==(day.year,day.month)
        self.cal_selected=day
        self.cal_year,self.cal_month=day.year,day.month
        if not same:self.show_view("month")
        if self.desk.page:self.desk.page.select_day(day)
        self.drawer.show(day)

    def show_view(self, name: str, remember=True) -> None:
        if name=="settings":
            name="preferences"  # Old shortcuts and command line routes.
        changed=name!=self.current_view
        if name=="month" and not changed and self.desk.page:
            self.desk.page.reload()
            if self.drawer.visible:self.drawer.render(self.cal_selected)
            return
        self.remember_view(name,remember)
        self.capture_scroll()
        builders = {
            "daily":lambda parent:daily.build(self,parent,sys.modules[__name__]),
            "today": lambda parent:None,
            "list": self._build_today,
            "calendar": self._build_calendar,
            "quadrant": self._build_quadrant,
        }
        titles = {
            "daily":self.daily_tab,
            "today": "今日",
            "list": "今日列表",
            "calendar": "日历",
            "quadrant": "规划",
            "all": "全部事项",
        }
        for route in desk.worktop.VIEWS:
            builders[route]=lambda parent:None
            titles[route]="小棠"
        self.template_manager_window=None
        self.daily_tree=None
        self._clear_view()
        previous=self.current_view
        self.current_view = name
        if "month" in (name,previous):
            self.workspace.reflow()
        if name=="month":
            self.drawer.restore(self.cal_selected)
        self.new_task_button.configure(text="＋ 新建周期任务" if name=="daily" else "＋ 新建事项")
        title = titles[name]
        if name in ("preferences","categories","theme"):
            import center
            title = center.section_title(self.desk,name)
        elif name in ("todos","all"):
            title = "待办事项" if name=="todos" else "全部事项"
        self.page_title.configure(text=title)
        if name=="list":
            self.today_hint.pack(side="left",padx=12)
        else:
            self.today_hint.pack_forget()
        self.title(WINDOW_TITLE if title=="小棠" else f"{title} · {WINDOW_TITLE}")
        self.desk.layout()
        builders[name](self.view_area)
        self.desk.draw(transition=changed)
        self.restore_scroll()

    def scroll_controls(self):
        if self.current_view in ("all","todos") and getattr(self,"all_canvas",None) and self.all_canvas.winfo_exists():
            yield self.library.scroll_key,self.all_canvas
        for attr in {"daily":["daily_tree"],
                     "list":["today_tree"],"quadrant":["quad_side_tree"]}.get(self.current_view,[]):
            target=getattr(self,attr,None)
            if target is not None and target.winfo_exists():
                yield attr,target

    def capture_scroll(self):
        for attr,target in self.scroll_controls():
            self.scroll_memory[attr]=target.yview()[0]

    def restore_scroll(self):
        for attr,target in self.scroll_controls():
            pos=self.scroll_memory.get(attr,0)
            if pos:target.after_idle(lambda w=target,y=pos:w.yview_moveto(y) if w.winfo_exists() else None)

    def refresh_current(self) -> None:
        self.show_view(self.current_view)
        self._refresh_auxiliary_windows()

    def open_sticky_window(self) -> None:
        if self.sticky_window is not None and self.sticky_window.winfo_exists():
            self.sticky_window.refresh()
            self.sticky_window.lift()
            self.sticky_window.focus_force()
            return
        self.sticky_window = StickyWindow(self)

    def show_daily(self,tab):
        if tab=="任务管理":return self.open_template_manager()
        self.daily_tab=tab
        self.show_view("daily")

    def open_template_manager(self):
        self.deiconify()
        self.navigate("cycles")
        self.lift()
        self.focus_force()

    def new_daily(self):
        import center
        return center.rule(self,None)

    def toggle_daily(self,key,complete):
        task=core.get_task(self.conn,key)
        if task and task["repeat_template_id"]:
            core.set_status(self.conn,key,"已完成" if complete else "待办")
        self.after_idle(self.refresh_current)

    def _refresh_auxiliary_windows(self) -> None:
        if self.sticky_window is not None and self.sticky_window.winfo_exists():
            self.sticky_window.refresh()

    def _get_selected_id(self, tree: ttk.Treeview) -> int | None:
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先在列表中选择一条事项。", parent=self)
            return None
        try:
            return int(selected[0])
        except (TypeError, ValueError):
            return None

    def notice(self,text):
        previous=getattr(self,"_notice",None)
        if previous and previous.winfo_exists():previous.destroy()
        self._notice=bar=tk.Label(self,text=("!   " if "失败" in text else "✓   ")+text,bg=TEAL,fg=text_color_on(TEAL),padx=16,pady=8,font=(UI_FONT,10))
        bar.place(relx=.5,rely=1,y=-5,anchor="s")
        token=bar.after(1650,bar.destroy)
        bar.bind("<Destroy>",lambda e:bar.after_cancel(token))

    def new_task(self) -> None:
        if self.current_view in ("daily","cycles"):
            return self.new_daily()
        # The first day selected internally by month navigation is not user input.
        default_date = self.cal_selected if self.current_view=="calendar" or (
            self.current_view=="month" and self.drawer.visible) else None
        if self.current_view in ("today","todos") and self.desk.home_day!=date.today():
            stamp=str(self.desk.home_day)
            dialog=TaskDialog(self,seed=dict(span_start=stamp,span_end=stamp))
        else:
            dialog = TaskDialog(self, default_date=default_date)
        self.wait_window(dialog)
        if dialog.result:
            self.refresh_current()

    def edit_task(self, task_id: int) -> None:
        task = core.get_task(self.conn, task_id)
        if not task:
            return
        dialog = TaskDialog(self, task=task)
        self.wait_window(dialog)
        if dialog.result:
            self.refresh_current()

    def edit_selected(self, tree: ttk.Treeview) -> None:
        task_id = self._get_selected_id(tree)
        if task_id is not None:
            self.edit_task(task_id)

    def toggle_selected(self, tree: ttk.Treeview) -> None:
        task_id = self._get_selected_id(tree)
        if task_id is None:
            return
        task = core.get_task(self.conn, task_id)
        if not task:
            return
        new_status = "待办" if task["status"] in ("已完成","已暂停","已归档") else "已完成"
        core.set_status(self.conn, task_id, new_status)
        self.notice("已完成事项" if new_status=="已完成" else "已恢复待处理")
        self.refresh_current()

    def delete_selected(self, tree: ttk.Treeview) -> None:
        task_id = self._get_selected_id(tree)
        if task_id is None:
            return
        task = core.get_task(self.conn, task_id)
        if not task:
            return
        import actions
        actions.delete(self,task)

    def _make_task_tree(self, parent: tk.Widget, height: int = 14) -> tuple[tk.Frame, ttk.Treeview]:
        frame = tk.Frame(parent, bg=WHITE)
        tree = ttk.Treeview(
            frame, columns=("due", "title", "priority", "status"),
            show="headings", height=height, selectmode="browse",
        )
        for key, label, width, anchor in [
            ("due", "截止", 194, "w"),
            ("title", "事项", 250, "w"),
            ("priority", "优先级", 154, "center"),
            ("status", "完成状态", 100, "center"),
        ]:
            tree.heading(key, text=label, anchor=anchor)
            tree.column(key, width=width, minwidth=50, anchor=anchor, stretch=(key == "title"))
        tree.tag_configure("overdue", foreground=RED)
        tree.tag_configure("done", foreground=DONE_GRAY)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return frame, tree

    def _fill_task_tree(self, tree: ttk.Treeview, tasks: list[dict]) -> None:
        for child in tree.get_children():
            tree.delete(child)
        now = datetime.now()
        for task in tasks:
            labels = core.task_labels(task, now)
            tag = "done" if labels["completion"] == "已完成" else ("overdue" if labels["is_overdue"] else "")
            tree.insert(
                "", "end", iid=str(task["id"]),
                values=(
                    core.format_task_due(task),
                    task.get("title", ""),
                    priority_text(task),
                    "已逾期" if labels["is_overdue"] else task["status"].replace("待办","待处理"),
                ),
                tags=(tag,) if tag else (),
            )

    def _bind_task_tree(self, tree: ttk.Treeview, detail: DetailPanel | TodayDetail) -> None:
        tree.bind("<<TreeviewSelect>>", lambda _event: self._on_task_select(tree, detail))
        tree.bind("<Double-1>", lambda _event: self.edit_selected(tree))

    def _on_task_select(self, tree: ttk.Treeview, detail: DetailPanel | TodayDetail) -> None:
        selected = tree.selection()
        if not selected:
            detail.clear()
            return
        try:
            task = core.get_task(self.conn, int(selected[0]))
        except (TypeError, ValueError):
            task = None
        if task:
            detail.show(task)
        else:
            detail.clear()

    def _select_first(self, tree: ttk.Treeview, detail: DetailPanel | TodayDetail) -> None:
        children = tree.get_children()
        if not children:
            detail.clear()
            return
        first = children[0]
        tree.selection_set(first)
        tree.focus(first)
        self._on_task_select(tree, detail)

    def _stat_card(self, parent: tk.Widget, label: str, value: str, color: str) -> tk.Frame:
        card = tk.Frame(parent, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        tk.Label(card, text=label, bg=WHITE, fg=MUTED, font=(UI_FONT, 9), anchor="w").pack(side="left", padx=14, pady=8)
        tk.Label(card, text=value, bg=WHITE, fg=color, font=(UI_FONT, 20, "bold"), anchor="w").pack(side="right", padx=14, pady=5)
        return card

    def _build_today(self, parent: tk.Widget) -> None:
        view = tk.Frame(parent, bg=BG)
        view.pack(fill="both", expand=True)
        today = date.today()
        tasks = core.list_today(self.conn, today)
        today_text = today.isoformat()
        due_today = [t for t in tasks if t["status"] != "已完成" and date_part(t.get("due_at")) == today_text]
        overdue = [t for t in tasks if core.is_overdue(t)]
        done_today = [t for t in tasks if t["status"] == "已完成"]
        cards = tk.Frame(view, bg=BG)
        cards.pack(fill="x", pady=(0, 12))
        for i in range(3):
            cards.grid_columnconfigure(i, weight=1)
        self._stat_card(cards, "今日到期", str(len(due_today)), TEAL).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self._stat_card(cards, "已逾期", str(len(overdue)), RED).grid(row=0, column=1, sticky="ew", padx=8)
        self._stat_card(cards, "今日完成", str(len(done_today)), GREEN).grid(row=0, column=2, sticky="ew", padx=(8, 0))

        body = tk.Frame(view, bg=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=3, uniform="today")
        body.grid_rowconfigure(1, weight=2, uniform="today")

        tree_frame, tree = self._make_task_tree(body, height=1)
        self.today_tree=tree
        tree.configure(displaycolumns=("due", "status", "title", "priority"))
        tree_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 8))

        detail = TodayDetail(body)
        detail.grid(row=1, column=0, sticky="nsew")
        buttons = tk.Frame(detail.actions, bg=WHITE)
        buttons.pack(side="right")
        ttk.Button(buttons, text="编辑", command=lambda: self.edit_selected(tree), style="Small.TButton").pack(side="left")
        ttk.Button(buttons, text="完成/恢复", command=lambda: self.toggle_selected(tree),
                   style="Primary.TButton").pack(side="left", padx=8)
        ttk.Button(buttons, text="删除", command=lambda: self.delete_selected(tree), style="Small.TButton").pack(side="left")

        self._fill_task_tree(tree, tasks)
        self._bind_task_tree(tree, detail)
        self._select_first(tree, detail)
        if not tasks:
            detail.clear()

    def _all_select_single(self, task_id: int) -> None:
        self.all_selected_ids = {task_id}
        self._all_update_actions()

    def _all_select_all(self) -> None:
        self.all_selected_ids = set(self.all_tasks_by_id)
        self._all_update_actions()

    def _all_clear_selection(self) -> None:
        self.all_selected_ids.clear()
        self._all_update_actions()

    def _all_update_actions(self) -> None:
        selected = [tid for tid in self.all_selected_ids if tid in self.all_tasks_by_id]
        self.all_selected_ids = set(selected)
        count = len(selected)
        self.all_selected_label.configure(text=f"已选 {count} 条")
        for key, button in self.all_action_buttons.items():
            if key in {"edit", "toggle","history"}:
                button.configure(state="normal" if count == 1 else "disabled")
            elif key in {"delete", "clear"}:
                button.configure(state="normal" if count else "disabled")
            elif key == "select_all":
                button.configure(state="normal" if self.all_tasks_by_id else "disabled")
        self.library.selection()

    def _history(self):
        if len(self.all_selected_ids)==1:
            key = next(iter(self.all_selected_ids))
            self.history_window = design.history(self,self.all_tasks_by_id[key],
                core.status_history(self.conn,key),WHITE,TEAL)

    def _all_edit_one(self) -> None:
        if len(self.all_selected_ids) != 1:
            messagebox.showinfo("提示", "请只选择一条事项。", parent=self)
            return
        self.edit_task(next(iter(self.all_selected_ids)))

    def _all_edit_task(self, task_id: int) -> None:
        self._all_select_single(task_id)
        self.edit_task(task_id)

    def _all_toggle_one(self) -> None:
        if len(self.all_selected_ids) != 1:
            messagebox.showinfo("提示", "请只选择一条事项。", parent=self)
            return
        task_id = next(iter(self.all_selected_ids))
        task = core.get_task(self.conn, task_id)
        if not task:
            return
        new_status = "待办" if task["status"] in ("已完成","已暂停","已归档") else "已完成"
        core.set_status(self.conn, task_id, new_status)
        self.notice("已完成事项" if new_status=="已完成" else "已恢复待处理")
        self.refresh_current()

    def _all_delete_selected(self) -> None:
        ids = [tid for tid in self.all_selected_ids if tid in self.all_tasks_by_id]
        if not ids:
            messagebox.showinfo("提示", "请先选择要删除的事项。", parent=self)
            return
        titles = [
            "· " + shorten(self.all_tasks_by_id[tid].get("title", ""), 30)
            for tid in ids[:5]
        ]
        more = f"\n……另有 {len(ids) - 5} 条" if len(ids) > 5 else ""
        message = f"将删除以下 {len(ids)} 条事项：\n\n" + "\n".join(titles) + more + "\n\n可在回收站恢复。"
        if not messagebox.askyesno("确认删除", message, parent=self):
            return
        import actions
        tickets=[core.delete_task(self.conn,k) for k in ids]
        actions.removed(self,f"{len(ids)} 条事项",*tickets)
        self.refresh_current()

    def _reset_filters(self) -> None:
        self.library.filters.clear()
        self.scroll_memory[self.library.scroll_key]=0
        self.all_selected_ids.clear()
        self.all_canvas.yview_moveto(0)
        self.refresh_current()

    def _build_calendar(self, parent: tk.Widget) -> None:
        view = tk.Frame(parent, bg=BG)
        view.pack(fill="both", expand=True)
        header = tk.Frame(view, bg=BG)
        header.pack(fill="x", pady=(0, 10))
        ttk.Button(header, text="‹ 上月", style="Secondary.TButton", command=lambda: self._shift_month(-1)).pack(side="left")
        ttk.Button(header, text="下月 ›", style="Secondary.TButton", command=lambda: self._shift_month(1)).pack(side="left", padx=(6, 0))
        tk.Label(header, text=f"{self.cal_year}年{self.cal_month}月", bg=BG, fg=TEXT,
                 font=(UI_FONT, 16, "bold")).pack(side="left", padx=18)
        ttk.Button(header, text="今天", style="Secondary.TButton", command=self._go_today).pack(side="left")
        tk.Label(header, text="点击日期查看当天事项", bg=BG, fg=MUTED, font=(UI_FONT, 9)).pack(side="right")

        body = tk.Frame(view, bg=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=3,uniform="calendar")
        body.grid_columnconfigure(1, weight=2,uniform="calendar")
        body.grid_rowconfigure(0, weight=1)

        left_card = tk.Frame(body, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        left_card.grid(row=0, column=0, sticky="nsew")
        weekday = tk.Frame(left_card, bg=WHITE)
        weekday.pack(fill="x", padx=6, pady=(8, 2))
        for col, text in enumerate(["一", "二", "三", "四", "五", "六", "日"]):
            weekday.grid_columnconfigure(col, weight=1,uniform="days")
            tk.Label(weekday, text=text, bg=WHITE, fg=(RED if col >= 5 else MUTED),
                     font=(UI_FONT, 9, "bold")).grid(row=0, column=col, sticky="ew")

        month_tasks = core.list_month_tasks(self.conn, self.cal_year, self.cal_month)
        self.cal_month_tasks = month_tasks
        month_spans = core.list_month_spans(self.conn, self.cal_year, self.cal_month)
        self.cal_month_spans = month_spans
        month_start = date(self.cal_year, self.cal_month, 1)
        next_year, next_month = core.add_month(self.cal_year, self.cal_month, 1)
        next_month_start = date(next_year, next_month, 1)
        lane_ends: list[str] = []
        ordered_spans = sorted(month_spans, key=lambda item: item["span_end"], reverse=True)
        ordered_spans = sorted(ordered_spans, key=lambda item: item["span_start"])
        span_lane: dict[int, int] = {}
        for span in ordered_spans:
            assigned = None
            for lane, lane_end in enumerate(lane_ends):
                if lane_end < span["span_start"]:
                    assigned = lane
                    lane_ends[lane] = span["span_end"]
                    break
            if assigned is None:
                assigned = len(lane_ends)
                lane_ends.append(span["span_end"])
            span_lane[int(span["id"])] = assigned
        spans_by_day: dict[str, list[tuple[int, dict]]] = {}
        span_overflow: dict[str, int] = {}
        for span in month_spans:
            start = max(date.fromisoformat(span["span_start"]), month_start)
            end = min(date.fromisoformat(span["span_end"]), next_month_start - timedelta(days=1))
            current = start
            lane = span_lane[int(span["id"])]
            while current <= end:
                key = current.isoformat()
                spans_by_day.setdefault(key, []).append((lane, span))
                if lane >= 3:
                    span_overflow[key] = span_overflow.get(key, 0) + 1
                current += timedelta(days=1)
        day_ids: dict[str, set[int]] = {}
        for task in month_tasks:
            key = date_part(task.get("due_at"))
            if key:
                day_ids.setdefault(key, set()).add(int(task["id"]))
        for span in month_spans:
            start = max(date.fromisoformat(span["span_start"]), month_start)
            end = min(date.fromisoformat(span["span_end"]), next_month_start - timedelta(days=1))
            current = start
            while current <= end:
                day_ids.setdefault(current.isoformat(), set()).add(int(span["id"]))
                current += timedelta(days=1)
        counts = {key: len(ids) for key, ids in day_ids.items()}
        self.cal_spans_by_day = spans_by_day
        self.cal_span_overflow = span_overflow

        cal = calendar.Calendar(firstweekday=0)
        weeks = cal.monthdayscalendar(self.cal_year, self.cal_month)
        while len(weeks) < 6:
            weeks.append([0] * 7)
        grid = tk.Frame(left_card, bg=WHITE)
        grid.pack(fill="both", expand=True, padx=6, pady=6)
        for col in range(7):
            grid.grid_columnconfigure(col, weight=1,uniform="days")
        for row in range(6):
            grid.grid_rowconfigure(row, weight=1,uniform="weeks")
        self.cal_day_cells: dict[date, tuple[tk.Frame, list[tk.Widget]]] = {}
        for row, week in enumerate(weeks[:6]):
            for col, day_num in enumerate(week):
                if not day_num:
                    tk.Frame(grid, bg=SOFT_BG).grid(row=row, column=col, sticky="nsew", padx=1, pady=1)
                    continue
                d = date(self.cal_year, self.cal_month, day_num)
                selected = d == self.cal_selected
                is_today = d == date.today()
                cell_bg = SELECT_BG if selected else WHITE
                cell = tk.Frame(grid, bg=cell_bg, highlightbackground=TEAL if selected else BORDER,
                                highlightthickness=1)
                cell.grid(row=row, column=col, sticky="nsew", padx=1, pady=1)
                cell.pack_propagate(False)
                top = tk.Frame(cell, bg=cell_bg)
                compact = self.winfo_height() < 760
                top.pack(fill="x", padx=2, pady=(0 if compact else 3, 0))
                day_fg = TEAL if is_today else (RED if col >= 5 else TEXT)
                day_label = tk.Label(top, text=str(day_num), bg=cell_bg, fg=day_fg,
                                     font=(UI_FONT, 9 if compact else 11, "bold" if is_today else "normal"), anchor="w")
                day_label.pack(side="left")
                day_key = d.isoformat()
                count = counts.get(day_key, 0)
                overflow = span_overflow.get(day_key, 0)
                count_text = ("99+" if count>99 else str(count)) if count else ""
                if overflow:
                    count_text += "+"
                count_label = tk.Label(top, text=count_text, bg=cell_bg,
                                       fg=TEAL, font=(UI_FONT, 8), anchor="e")
                count_label.pack(side="right")
                day_spans = spans_by_day.get(day_key, [])
                bar_area = None
                if day_spans:
                    bar_area = tk.Frame(cell, bg=cell_bg)
                    bar_area.pack(fill="x", padx=6, pady=(1, 0))
                    for lane, span in day_spans:
                        if lane >= 3:
                            continue
                        bar = tk.Frame(
                            bar_area, height=4,
                            bg=span.get("span_color") or core.DEFAULT_SPAN_COLOR,
                        )
                        bar.pack(fill="x", pady=1)
                        bar.bind("<Button-1>", lambda _event, value=d: self._select_date(value))
                lunar_label = tk.Label(cell, text=core.lunar_short(d), bg=cell_bg, fg=MUTED,
                                       font=(UI_FONT, 7 if compact else 8), anchor="w")
                lunar_label.pack(fill="x", padx=6, pady=(0, 3))
                widgets = [top, day_label, count_label, lunar_label]
                if bar_area is not None:
                    widgets.append(bar_area)
                self.cal_day_cells[d] = (cell, widgets)
                for widget in (cell, *widgets):
                    widget.bind("<Button-1>", lambda _event, value=d: self._select_date(value))

        right = tk.Frame(body, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        right.pack_propagate(False)
        self.cal_right_body = tk.Frame(right, bg=WHITE)
        self.cal_right_body.pack(fill="both", expand=True)
        self._render_calendar_day()

    def _render_calendar_day(self) -> None:
        right = self.cal_right_body
        for child in right.winfo_children():
            child.destroy()
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(3, weight=1)
        title_area = tk.Frame(right, bg=WHITE)
        title_area.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 2))
        tk.Label(title_area, text=f"{self.cal_selected:%Y年%m月%d日} {core.chinese_weekday(self.cal_selected)}",
                 bg=WHITE, fg=TEXT, font=(UI_FONT, 10, "bold"), anchor="w").pack(side="left")
        ttk.Button(title_area, text="＋ 新建",width=5, style="Small.TButton",
                   command=lambda: self._new_on_date(self.cal_selected)).pack(side="right")
        tk.Label(right, text=core.lunar_full(self.cal_selected), bg=WHITE, fg=MUTED,
                 font=(UI_FONT, 9), anchor="w").grid(row=1, column=0, sticky="w", padx=14, pady=(0, 6))

        almanac = core.almanac_for(self.cal_selected)
        almanac_box = tk.Frame(right, bg=WHITE)
        almanac_box.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 6))
        almanac_frame = tk.Frame(almanac_box, bg=WHITE)
        almanac_frame.pack(fill="x")
        tk.Label(
            almanac_frame, text="黄历", bg=WHITE, fg=TEAL2, font=(UI_FONT, 9, "bold"),
        ).pack(side="left")
        ttk.Button(
            almanac_frame, text="完整黄历", style="Small.TButton",
            command=lambda: self._open_almanac(self.cal_selected),
        ).pack(side="right")
        self.cal_almanac_yi = tk.Label(
            almanac_box, text=f"宜：{summarize_items(almanac['yi'])}", bg=WHITE, fg=GREEN,
            font=(UI_FONT, 9), anchor="w", justify="left", wraplength=270,
        )
        self.cal_almanac_yi.pack(fill="x", pady=(2, 0))
        self.cal_almanac_ji = tk.Label(
            almanac_box, text=f"忌：{summarize_items(almanac['ji'])}", bg=WHITE, fg=RED,
            font=(UI_FONT, 9), anchor="w", justify="left", wraplength=270,
        )
        self.cal_almanac_ji.pack(fill="x")

        selected_iso = self.cal_selected.isoformat()
        selected_map: dict[int, tuple[dict, bool]] = {}
        for task in self.cal_month_tasks:
            if date_part(task.get("due_at")) == selected_iso:
                selected_map[int(task["id"])] = (task, True)
        for task in getattr(self, "cal_month_spans", []):
            if task.get("span_start") and task.get("span_end") and task["span_start"] <= selected_iso <= task["span_end"]:
                selected_map.setdefault(int(task["id"]), (task, False))
        selected_tasks = [entry[0] for entry in selected_map.values()]
        tree_frame = tk.Frame(right, bg=WHITE)
        tree_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=(4, 6))
        tree = ttk.Treeview(tree_frame, columns=("time", "title", "status"), show="headings",
                            height=10, selectmode="browse")
        for key, label, width, anchor in [
            ("time", "时间", 62, "center"), ("title", "事项", 85, "w"), ("status", "状态", 77, "center"),
        ]:
            tree.heading(key, text=label, anchor=anchor)
            tree.column(key, width=width, anchor=anchor, stretch=(key == "title"))
        tree.tag_configure("done", foreground=DONE_GRAY)
        tree.tag_configure("overdue", foreground=RED)
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        now = datetime.now()
        for task in selected_tasks:
            labels = core.task_labels(task, now)
            due_today = date_part(task.get("due_at")) == selected_iso
            if due_today:
                if task.get("repeat_template_id") and not task.get("repeat_time"):
                    time_text = "全天"
                else:
                    time_text = (task.get("due_at") or "")[11:16] or "—"
            else:
                time_text = "时段"
            tree.insert("", "end", iid=str(task["id"]),
                        values=(time_text, task.get("title", ""), labels["completion"]),
                        tags=("done",) if labels["completion"] == "已完成" else (
                            ("overdue",) if labels["is_overdue"] else ()
                        ))
        if selected_tasks:
            details = tk.Label(right,bg=WHITE,fg=TEAL2,font=(UI_FONT,9),anchor="w")
            details.grid(row=5,column=0,sticky="ew",padx=12,pady=(0,6))
            def describe(event=None):
                if tree.selection():
                    item = core.get_task(self.conn,int(tree.selection()[0]))
                    if item:
                        details.configure(text=f"{priority_text(item)}  ·  {item['importance']} / {item['urgency']}")
            tree.bind("<<TreeviewSelect>>",describe)
            tree.selection_set(tree.get_children()[0])
            describe()
        tree.bind("<Double-1>", lambda _event: self._edit_from_tree(tree))
        buttons = tk.Frame(right, bg=WHITE)
        buttons.grid(row=4, column=0, sticky="e", padx=12, pady=(0, 12))
        ttk.Button(buttons, text="编辑", command=lambda: self._edit_from_tree(tree), style="Small.TButton").pack(side="left", padx=(0, 4))
        ttk.Button(buttons, text="完成/恢复", command=lambda: self._toggle_from_tree(tree), style="Small.TButton").pack(side="left", padx=(0, 4))
        ttk.Button(buttons, text="删除", command=lambda: self._delete_from_tree(tree), style="Small.TButton").pack(side="left")
        if not selected_tasks:
            tree_frame.grid_remove()
            tk.Label(right, text="这一天还没有事项。", bg=WHITE, fg=MUTED, font=(UI_FONT, 9)).grid(
                row=3, column=0, sticky="nsew", pady=(20, 0)
            )

    def _open_almanac(self, day: date) -> None:
        dialog = AlmanacDialog(self, day)
        self.wait_window(dialog)

    def _paint_calendar_day(self, value: date, selected: bool) -> None:
        entry = getattr(self, "cal_day_cells", {}).get(value)
        if not entry:
            return
        cell, widgets = entry
        cell_bg = SELECT_BG if selected else WHITE
        cell.configure(
            bg=cell_bg,
            highlightbackground=TEAL if selected else BORDER,
        )
        for widget in widgets:
            widget.configure(bg=cell_bg)

    def _shift_month(self, delta: int) -> None:
        self.cal_year, self.cal_month = core.add_month(self.cal_year, self.cal_month, delta)
        today = date.today()
        if (self.cal_year, self.cal_month) == (today.year, today.month):
            self.cal_selected = today
        else:
            self.cal_selected = date(self.cal_year, self.cal_month, 1)
        self.refresh_current()

    def _go_today(self) -> None:
        self.cal_year = date.today().year
        self.cal_month = date.today().month
        self.cal_selected = date.today()
        self.refresh_current()

    def _select_date(self, value: date) -> None:
        if value == self.cal_selected:
            return
        previous = self.cal_selected
        self.cal_selected = value
        self._paint_calendar_day(previous, False)
        self._paint_calendar_day(value, True)
        self._render_calendar_day()

    def _new_on_date(self, value: date) -> None:
        dialog = TaskDialog(self, default_date=value)
        self.wait_window(dialog)
        if dialog.result:
            self.refresh_current()

    def _edit_from_tree(self, tree: ttk.Treeview) -> None:
        self.edit_selected(tree)

    def _toggle_from_tree(self, tree: ttk.Treeview) -> None:
        self.toggle_selected(tree)

    def _delete_from_tree(self, tree: ttk.Treeview) -> None:
        self.delete_selected(tree)

    def _build_quadrant(self, parent: tk.Widget) -> None:
        import center,plan_chart
        from desk_art import CREAM,GREEN,INK,MUTED
        view=tk.Frame(parent,bg=CREAM)
        view.pack(fill="both",expand=True)
        hint=tk.Frame(view,bg=CREAM)
        hint.pack(fill="x",pady=(0,9))
        self.marker_text=text_color_on
        self.chart_colors={k:v["color"] for k,v in center.registry(self.conn).items()}
        tk.Label(hint,text="点击组合点展开   ·   横向拖动改为手动   ·   Esc 取消",
                 bg=CREAM,fg=MUTED,font=(UI_FONT,-14),anchor="w").pack(side="left")
        legend=tk.Frame(hint,bg=CREAM)
        legend.pack(side="right")
        for kind,color in list(self.chart_colors.items())[:6]:
            tk.Label(legend,text="●",bg=CREAM,fg=color,font=(UI_FONT,-15)).pack(side="left",padx=(8,0))
            tk.Label(legend,text=shorten(kind,5),bg=CREAM,fg=MUTED,font=(UI_FONT,-13)).pack(side="left")
        body=tk.Frame(view,bg=CREAM)
        body.pack(fill="both",expand=True)
        self.manual_order = core.get_setting(self.conn,"quadrant_sort")=="manual"
        inline=self.current_view=="board"
        self.quad_tasks = desk.worktop.board_tasks(self.desk) if inline else sorted(core.list_quadrant_tasks(self.conn),key=priority.order)
        if self.manual_order:
            self.quad_tasks.sort(key=lambda t:t["sort_rank"] if t["sort_rank"] is not None else 10**9)
        self.quad_canvas=tk.Canvas(body,bg=CREAM,highlightthickness=0,bd=0,cursor="arrow")
        rail=max(298,min(435,round(self.winfo_width()*.277))) if inline else 350
        side=tk.Frame(body,bg=CREAM,width=rail)
        side.pack(side="right",fill="y")
        side.pack_propagate(False)
        self.quad_canvas.pack(side="left",fill="both",expand=True,padx=(0,12))
        tools=tk.Frame(side,bg=CREAM)
        tools.pack(fill="x",pady=(0,8))
        def reorder(step):
            ids = list(side_tree.get_children())
            if not step:
                self.manual_order = not self.manual_order
            elif side_tree.selection():
                key = side_tree.selection()[0]
                i = ids.index(key)
                if not 0 <= i+step < len(ids):
                    return
                desk.worktop.reorder(self.conn,ids,i,step)
                self.manual_order = True
            else:
                return
            core.set_setting(self.conn,"quadrant_sort","manual" if self.manual_order else "auto")
            self.refresh_current()
            self.notice("已更新手动顺序" if self.manual_order else "已恢复自动排序")
            if step:
                self.quad_side_tree.selection_set(key)
                self.quad_side_tree.see(key)
        import form_widgets
        controls=form_widgets.theme(self,.85 if rail<348 else 1)
        tools.columnconfigure(0,weight=2,uniform="plan")
        buttons=[("完成 / 恢复",lambda:self.toggle_selected(side_tree)),
                 ("编辑",lambda:self.edit_selected(side_tree))] if inline else [
                    ("手动排序" if self.manual_order else "自动排序",lambda:reorder(0))]
        buttons.extend([("上移",lambda:reorder(-1)),("下移",lambda:reorder(1))])
        for i,(label,fn) in enumerate(buttons):
            tools.columnconfigure(i,weight=1 if i else 2,uniform="plan")
            controls.button(tools,label,fn,"plain").grid(row=0,column=i,padx=2,sticky="ew",ipady=2)
        self.quad_detail_label=tk.Label(side,text="选择坐标点或右侧事项查看详情",bg="#eeefe3",fg=GREEN,
            font=(UI_FONT,-14),height=3,justify="left",anchor="w",padx=10)
        self.quad_detail_label.pack(side="bottom",fill="x",pady=(8,0))
        side_frame=tk.Frame(side,bg=CREAM)
        side_frame.pack(fill="both",expand=True)
        side_tree=ttk.Treeview(side_frame,columns=("num","title","priority"),
                               style="Paper.Treeview",show="headings",height=1,selectmode="browse")
        for col,label,width,anchor in [("num","#",34,"center"),("title","事项",76,"w"),("priority","优先级",132,"center")]:
            side_tree.heading(col,text=label,anchor=anchor)
            side_tree.column(col,width=width,anchor=anchor,stretch=col=="title")
        wood_ui.auto_bar(side_frame,side_tree)
        side_tree.pack(side="left",fill="both",expand=True)
        for index, task in enumerate(self.quad_tasks, start=1):
            side_tree.insert("", "end", iid=str(task["id"]),
                             values=(index, ("✓ " if task["status"]=="已完成" else "逾期 · " if core.is_overdue(task) else "")+task["title"],
                                     priority_text(task)))
        side_tree.bind("<Double-1>", lambda _event: self.edit_selected(side_tree))
        side_tree.bind("<Return>",lambda e:self.edit_selected(side_tree))
        self.quad_groups = {}
        side_tree.bind("<<TreeviewSelect>>", lambda _event: self._on_quad_select())
        self.quad_side_tree = side_tree
        self.quad_drag: dict | None = None
        self.quad_bounds: tuple[float, float, float, float] | None = None
        self.quad_numbering = {task["id"]: i for i, task in enumerate(self.quad_tasks, start=1)}
        self.quad_canvas.bind("<Configure>", lambda _event: self._draw_quadrant())
        self.quad_canvas.bind("<Motion>",lambda e:plan_chart.hover(self,e))
        self.quad_canvas.bind("<Leave>",lambda e:plan_chart.hover(self))
        self.quad_canvas.bind("<Button-3>",lambda e:plan_chart.menu(self,e))
        side_tree.bind("<Button-3>",lambda e:plan_chart.menu(self,e,True))
        self.quad_canvas.bind("<ButtonPress-1>", self._quad_press)
        self.quad_canvas.bind("<B1-Motion>", self._quad_motion)
        self.quad_canvas.bind("<ButtonRelease-1>", self._quad_release)
        self.quad_canvas.bind("<Double-Button-1>", self._quad_double_click)
        if inline and hasattr(self.desk,"chart_position"):
            sel,pos=self.desk.chart_position
            if sel and side_tree.exists(sel[0]):side_tree.selection_set(sel[0])
            side_tree.after_idle(lambda:side_tree.yview_moveto(pos))
        self.quad_canvas.after_idle(self._draw_quadrant)

    def _on_quad_select(self) -> None:
        selected = self.quad_side_tree.selection()
        if not selected:
            return
        task = core.get_task(self.conn, int(selected[0]))
        if not task:
            return
        self.quad_canvas.itemconfigure("quad_dot_oval",outline=desk.art.CREAM,width=2)
        self.quad_canvas.itemconfigure("ring:"+selected[0],outline=desk.art.GREEN,width=3)

        self.quad_detail_label.configure(
            text=f"{shorten(task['title'],18)}\n{priority_text(task)} · 重要 {task['importance']} / 紧急 {task['urgency']}"
        )

    def _quadrant_item_task_id(self, event) -> int | None:
        if not self.quad_canvas:
            return None
        item = self.quad_canvas.find_withtag("current")
        if not item:
            item = self.quad_canvas.find_closest(event.x, event.y)
            if item:
                bbox = self.quad_canvas.bbox(item[0])
                if bbox:
                    center_x = (bbox[0] + bbox[2]) / 2
                    center_y = (bbox[1] + bbox[3]) / 2
                    if abs(event.x - center_x) > 18 or abs(event.y - center_y) > 18:
                        return None
        if not item:
            return None
        tags = self.quad_canvas.gettags(item[0])
        for tag in tags:
            if tag.startswith("qtask:"):
                try:
                    return int(tag.split(":", 1)[1])
                except ValueError:
                    return None
        return None

    def _draw_quadrant(self) -> None:
        import plan_chart
        plan_chart.draw(self)

    def _pick_group(self,items):
        def choose(task_id):
            tree = self.quad_side_tree
            if tree.winfo_exists() and tree.exists(str(task_id)):
                tree.selection_set(str(task_id))
                tree.see(str(task_id))
                tree.focus(str(task_id))
                self._on_quad_select()
        self.picker = design.picker(self,items,choose,self.edit_task,WHITE,TEAL)

    def _quad_press(self, event) -> None:
        import plan_chart
        task_id = self._quadrant_item_task_id(event)
        plan_chart.hover(self)
        if task_id is None:
            self.quad_drag = None
            return
        items = self.quad_groups.get(task_id,[])
        group_tag = f"qtask:{task_id}"
        can_move = True
        if len(items)>1:
            selected = self.quad_side_tree.selection()
            can_move = any(str(t["id"]) in selected for t in items)
            task_id = next((t["id"] for t in items if str(t["id"]) in selected),task_id)
        self.quad_side_tree.selection_set(str(task_id))
        self.quad_side_tree.see(str(task_id))
        self.quad_canvas.focus_set()
        self.quad_canvas.bind("<Escape>",self._cancel_drag)
        self.quad_drag = {
            "origin":(event.x,event.y),"task":core.get_task(self.conn,task_id),
            "task_id": task_id, "tag": group_tag, "items":items,"can_move":can_move,
            "last": (event.x, event.y), "moved": False,
        }
        self.quad_canvas.tag_raise(group_tag)

    def _cancel_drag(self,event=None):
        self.quad_drag = None
        self._draw_quadrant()
        self._on_quad_select()
        return "break"

    def _quad_motion(self,event):
        drag = self.quad_drag
        if not drag or not drag["can_move"]:
            return
        imp,urg = priority.drag_values(drag,event.x,event.y,self.quad_bounds)
        task = drag["task"]
        note = " · 松开转手动" if urg!=task["urgency"] and task["urgency_mode"]=="auto" else ""
        self.quad_detail_label.configure(text=f"{core.importance_label(imp)} {imp} · {core.urgency_label(urg)} {urg}{note}")
        x,y = drag["last"]
        if not drag["moved"] and max(abs(event.x-x),abs(event.y-y))<4:
            return
        if not drag["moved"] and len(drag["items"])>1:
            cv=self.quad_canvas
            left,top,right,bottom=cv.coords(drag["tag"])
            drag["tag"]="moving_task"
            cv.create_oval(left,top,right,bottom,fill=TEAL,outline=WHITE,tags=drag["tag"])
            cv.create_text((left+right)/2,(top+bottom)/2,text=str(self.quad_numbering[task["id"]]),
                fill=WHITE,tags=drag["tag"],font=(UI_FONT,-11,"bold"))
        cv=self.quad_canvas
        if not drag["moved"]:cv.itemconfigure("marker_label",state="hidden")
        l,t,r,b=cv.coords(drag["tag"])
        dx=max(1-l,min(event.x-x,cv.winfo_width()-r-1))
        dy=max(1-t,min(event.y-y,cv.winfo_height()-b-1))
        cv.move(drag["tag"],dx,dy)
        drag["last"] = event.x,event.y
        drag["moved"] = True

    def _quad_release(self,event):
        drag,self.quad_drag = self.quad_drag,None
        if drag and len(drag["items"])>1 and not drag["moved"]:
            self._pick_group(drag["items"])
            return
        if drag and drag["moved"]:
            imp,urg = priority.drag_values(drag,event.x,event.y,self.quad_bounds)
            core.update_priority(self.conn,drag["task_id"],imp,urg)
            self.refresh_current()
            self.quad_side_tree.selection_set(str(drag["task_id"]))
            self.quad_side_tree.see(str(drag["task_id"]))

    def _quad_double_click(self, event) -> None:
        task_id = self._quadrant_item_task_id(event)
        if task_id is not None:
            if len(self.quad_groups.get(task_id,[]))>1:
                self._pick_group(self.quad_groups[task_id])
                return
            self.quad_drag = None
            self.edit_task(task_id)

    def _open_data_folder(self) -> None:
        try:
            os.startfile(str(Path(self.db_path).parent))
        except Exception:
            messagebox.showinfo("数据目录", str(Path(self.db_path).parent), parent=self)

    def _export_path(self, title: str, default_name: str, extension: str) -> str | None:
        path = filedialog.asksaveasfilename(
            parent=self, title=title, initialdir=str(Path(self.db_path).parent),
            initialfile=default_name, defaultextension=extension, confirmoverwrite=False,
            filetypes=[(extension.upper().strip("."), f"*{extension}"), ("所有文件", "*.*")],
        )
        return path or None

    def _save_copy(self, extension):
        import safe_files
        backup = extension == ".db"
        what = "数据库" if backup else "事项"
        title = "备份数据库" if backup else "导出事项 " + extension[1:].upper()
        name = f"{core.APP_NAME}{what}_{date.today().isoformat()}{extension}"
        path = self._export_path(title, name, extension)
        if not path:
            return
        try:
            target = safe_files.destination(self.conn, path, extension)
            if target.identity and not messagebox.askyesno(
                    "确认覆盖", f"已有文件「{target.path.name}」。\n确定要用本次导出的内容替换它吗？",
                    parent=self):
                return
            if backup:
                core.backup_db(self.conn, target.path)
                text = "已保存完整数据库备份"
            else:
                export = core.export_json if extension == ".json" else core.export_csv
                count = export(self.conn, target.path, approved=target)
                text = f"已导出 {count} 条事项"
        except Exception as exc:
            messagebox.showerror("未能保存", str(exc) if isinstance(exc, ValueError) else safe_files.FAILED, parent=self)
            return
        messagebox.showinfo("完成", f"{text}\n{target.path}", parent=self)

    def _backup_db(self):
        self._save_copy(".db")

    def _export_json(self):
        self._save_copy(".json")

    def _export_csv(self):
        self._save_copy(".csv")

    def _check_reminders(self) -> None:
        try:
            self._do_reminder_check()
        finally:
            # Schedule the next check even if a popup fails.
            try:
                self.after(15000, self._check_reminders)
            except Exception:
                pass

    def _do_reminder_check(self) -> None:
        self.desk.update_bell()
        if core.get_setting(self.conn,"alerts","1")=="0":return
        # Don't place a new modal above an editor, search or a popup menu.
        # Keep each notification pending for the next poll after dismissal.
        if self.tk.call("grab","current",self._w):return
        tasks = core.due_reminders(self.conn)
        if not tasks:
            return
        try:
            if core.get_setting(self.conn,"sound","1")=="1":winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass
        lines = []
        for task in tasks[:8]:
            lines.append(f"· {task.get('title', '')}（截止：{core.format_due(task.get('due_at'))}）")
        if len(tasks) > 8:
            lines.append(f"……另有 {len(tasks) - 8} 条，请到今日或全部事项查看。")
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.update_idletasks()
        messagebox.showinfo("事项提醒", "\n".join(lines), parent=self)
        core.mark_notified(self.conn, [int(task["id"]) for task in tasks])
        self.attributes("-topmost", False)
        if self.current_view in {"today", "all", "todos", "calendar", "quadrant","board","month","cycles"}:
            self.refresh_current()

    def destroy(self):
        if hasattr(self, "pet"):
            self.pet.close()
        # Cancel timers before destroying their Tcl commands, including test roots.
        for job in self.tk.call("after","info"):
            try:self.tk.call("after","cancel",job)
            except tk.TclError:pass
        super().destroy()

    def _on_close(self) -> None:
        if getattr(self.desk,"category_dirty",False) and not messagebox.askyesno("放弃修改","分类修改尚未保存，确认退出？",parent=self):return
        try:
            self.conn.close()
        except Exception:
            pass
        self.destroy()


def run_smoke(app: DirectorDeskApp) -> None:
    if not app.desk.winfo_ismapped() or app.desk.winfo_width()<300:
        raise RuntimeError("首页尚未布局")
    if app.current_view=="today" and not getattr(app.desk,"days",None):
        raise RuntimeError("首页台历未渲染")
    for view in ("month","board","memo","preferences","theme","categories","cycles","todos","calendar", "quadrant", "all", "daily", "settings", "today"):
        app.show_view(view)
        app.update_idletasks()
        app.update()
    app.open_day(date.today())
    app.update_idletasks()
    if not app.drawer.visible or not app.drawer.groups:
        raise RuntimeError("日期面板没有内容")
    app.drawer.hide(immediate=True)
    app.show_view("board")
    previous=app.desk.coordinate
    app.desk.coordinate=True
    app.desk.draw()
    app.update_idletasks()
    if not app.quad_canvas.winfo_ismapped():
        raise RuntimeError("规划坐标没有渲染")
    app.desk.coordinate=previous
    app.show_view("today")
    import actions
    def weekly():
        dlg=TaskDialog(app)
        if dlg.due_date_var.get() or dlg.due_time_var.get() or dlg.summary.get()!="未设置日期和时间":
            raise RuntimeError("新建表单初始日期错误")
        for open_picker,target in ((composer.choose_date,dlg.due_date_var),(composer.choose_time,dlg.due_time_var)):
            picker=open_picker(dlg,target=target)
            app.update_idletasks()
            if not picker.winfo_ismapped():raise RuntimeError("选择器未显示")
            picker.dismiss(instant=True)
        dlg.repeat.set("每周")
        dlg.week[0].set(1)
        dlg.due_date_var.set(str(date.today()))
        if "每周" not in dlg.hint.get():raise RuntimeError("重复规则没有更新")
        return dlg
    for factory in (weekly,lambda:actions.browse(app),lambda:actions.browse(app,"回收站"),
                    lambda:actions.browse(app,"逾期事项"),lambda:TaskDialog(app),lambda:DailyTemplateDialog(app,app),
                    lambda:AlmanacDialog(app,date.today()),app.desk.memo,app.desk.search,app.desk.reminders):
        popup=factory()
        app.update_idletasks()
        if popup.winfo_width()<100:raise RuntimeError("弹窗尺寸错误")
        popup.destroy()
    app.after(250, app.destroy)


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--db", default=None)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--view", choices=["today", "calendar", "quadrant", "all", "daily", "settings"], default=None)
    args, _unknown = parser.parse_known_args()

    enable_dpi_awareness()
    try:
        if args.smoke and not args.db:
            # A smoke test may create demo rows. Never target a default database.
            import tempfile
            with tempfile.TemporaryDirectory() as isolated:
                args.db = str(Path(isolated) / "smoke.db")
                run_application(args)
        else:
            run_application(args)
    except Exception as exc:
        traceback.print_exc()
        try:
            (core.data_dir() / "error.log").write_text(type(exc).__name__, encoding="utf-8")
        except OSError:
            pass
        raise


def run_application(args):
    app = DirectorDeskApp(db_path=args.db)
    if not args.smoke:
        from introduction import schedule
        schedule(app)
    if args.view:
        app.after(200, lambda: app.show_view({"calendar":"month","quadrant":"board","settings":"preferences","daily":"cycles"}.get(args.view,args.view)))
    if args.smoke:
        failed = False

        def smoke_error(*exc):
            nonlocal failed
            failed = True
            traceback.print_exception(*exc)
            app.after_idle(app.quit)

        app.report_callback_exception = smoke_error
        app.after(500, lambda: run_smoke(app))
    try:
        app.mainloop()
    finally:
        # Release the SQLite handle before the temporary profile is removed on Windows.
        if args.smoke:
            app.conn.close()
    if args.smoke and failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
