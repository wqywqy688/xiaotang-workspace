"""Public information and optional, local-first welcome panel."""
import os
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk

from PIL import ImageTk, Image
import product
import desk_art as art
from pet_ui import PaperWindow, Tile, PAPER, GREEN, MUTED, INK, LINE, frame_image
from pet_surface import workarea

PEOPLE = (
    ("QY", "项目发起人、产品负责人及维护者", "项目发起、产品设计、项目管理、需求决策、视觉审核及质量验收。"),
    ("ChatGPT", "AI产品设计与技术顾问", "产品规划、交互设计、视觉方案、技术咨询、开发任务规划及文档建设。"),
    ("OpenAI Codex", "AI软件开发助手", "软件架构、代码实现、功能开发、问题修复、测试及性能优化。"),
    ("DeepSeek Harness", "AI早期原型开发助手", "早期原型构建、初期功能开发及技术探索。"),
)
ACTIONS = (("home","前往GitHub"),("issues","提交问题与建议"),("changes","查看更新日志"),
           ("license","软件许可协议"),("third","第三方资源声明"),("welcome","查看欢迎页面"))


def online(parent, key):
    # Browser navigation is only requested by a deliberate click. No network probe.
    target = product.url(key)
    if not target:
        return False
    try:
        os.startfile(target)
        return True
    except OSError:
        import prompts
        prompts.showinfo("小棠工作台","无法打开默认浏览器，请稍后再试。",parent=parent)
        return False


def visit(app, key):
    if key == "welcome":
        return welcome(app)
    if key not in product.DOCUMENTS:
        return online(app, key)
    title = dict(ACTIONS)[key]
    window = PaperWindow(app, title)
    u = window.px
    window.place_over(app, 680, 505)
    window.label(window,title,19,GREEN,True).pack(anchor="w",padx=u(24),pady=u(14))
    box = tk.Frame(window,bg=PAPER)
    box.pack(fill="both",expand=True,padx=u(21),pady=(0,u(19)))
    scroll = ttk.Scrollbar(box)
    area = tk.Text(box,wrap="word",font=window.font(14),background="#fffdf6",foreground=INK,
                   relief="flat",padx=u(15),pady=u(12),spacing3=u(6),yscrollcommand=scroll.set)
    scroll.configure(command=area.yview)
    scroll.pack(side="right",fill="y")
    area.pack(fill="both",expand=True)
    try:
        data = (product.ROOT/product.DOCUMENTS[key]).read_text("utf-8-sig")
        if key == "license":
            data += "\n\n" + (product.ROOT/"NOTICE").read_text("utf-8-sig")
    except OSError:
        data = "找不到本地说明，请重新完整解压发行包。"
    area.insert("1.0",data)
    area.configure(state="disabled")
    window.bind("<Escape>",lambda _:window.destroy())
    window.deiconify()
    window.grab_set()
    area.focus_force()
    return window


def about(p):
    from desk_art import CREAM, SAGE
    a,d,s = p.a,p.d,p.s
    x,w = 427,p.w-495
    p.rect(x,243,w,140,SAGE,20)
    logo = art.source("blossom.png").resize((round(89*s),)*2,Image.Resampling.LANCZOS)
    d.images["about-flower"] = ImageTk.PhotoImage(logo,master=d)
    d.create_image((x+70)*s,312*s,image=d.images["about-flower"])
    p.text(x+136,289,"小棠工作台",36,GREEN,True)
    p.text(x+136,341,product.NAME+"    "+product.VERSION,22,GREEN)
    p.text(x+w-32,291,"一张属于你的数字书桌。",28,GREEN,True,anchor="e")
    p.text(x+w-32,338,"给生活一点秩序，给日常一点温度。",22,GREEN,anchor="e")
    lines = ("小棠工作台是一款集日程管理、任务规划、日常记录与桌面陪伴于一体的个人桌面应用。",
             "我们希望通过温暖、直观、低干扰的设计，帮助每个人建立属于自己的生活秩序，",
             "让忙碌的日常多一点从容，也多一点乐趣。小棠坚持永久免费、本地优先、尊重隐私的产品理念。")
    for i,line in enumerate(lines):
        d.text((x+8)*s,(416+i*31)*s,line,21,INK)
    p.line(x,510,x+w,510)
    p.text(x+8,545,"项目贡献",25,GREEN,True)
    for i,(name,role,contribution) in enumerate(PEOPLE):
        left=x+8+(w/2+6)*(i%2)
        y=589+79*(i//2)
        d.text(left*s,y*s,name,21,GREEN,"bold")
        d.text((left+216)*s,y*s,role,17,MUTED)
        d.text(left*s,(y+31)*s,contribution,17,INK)
    d.text((x+8)*s,754*s,"小棠工作台由QY主导，借助多种人工智能工具协作开发完成，同时也是一次关于人类创造力与人工智能协作的实践。",18,MUTED)
    for i,(key,label) in enumerate(ACTIONS):
        width=(w-50)/6
        left=x+i*(width+10)
        if key in ("home","issues") and not product.url(key):
            p.rect(left,795,width,58,"#eae5d9",14)
            p.text(left+width/2,812,label,18,MUTED,anchor="center")
            p.text(left+width/2,837,"地址待确认",16,MUTED,anchor="center")
        else:
            p.rect(left,795,width,58,CREAM,14,GREEN)
            d.text((left+width/2)*s,824*s,label,19,GREEN,"bold","center")
            p.hit(left,795,width,58,lambda k=key:visit(a,k),label)
    p.text(x+8,901,"感谢你选择小棠，愿你的每一天都有所期待。",21,GREEN,True)
    p.text(x+w-8,901,"Copyright © 2026 QY",19,MUTED,anchor="e")


def marker(app):
    return Path(app.db_path).parent/"welcome.dismissed"


def schedule(app):
    if getattr(app,"welcome_scheduled",False):
        return
    app.welcome_scheduled=True
    def ready():
        if marker(app).is_file() or getattr(app,"welcome_seen",False):
            return
        if not app.winfo_viewable() or app.grab_current():
            app.after(300,ready)
            return
        welcome(app)
    app.after(350,ready)


def welcome(app):
    current=getattr(app,"welcome_panel",None)
    if current and current.winfo_exists():
        current.lift()
        return current
    app.welcome_seen=True
    app.welcome_panel=Welcome(app)
    return app.welcome_panel


class Welcome(PaperWindow):
    def __init__(self,app):
        super().__init__(app,"欢迎来到小棠工作台")
        self.app=app
        l,t,r,b=workarea((app.winfo_rootx()+app.winfo_width()//2,app.winfo_rooty()+app.winfo_height()//2))
        self.scale=min(self.scale,(r-l-34)/506,(b-t-68)/584)
        u=self.px
        self.place_over(app,506,584)
        self.protocol("WM_DELETE_WINDOW",self.destroy)
        self.bind("<Escape>",lambda _:self.destroy())
        paper=tk.Canvas(self,width=u(506),height=u(584),bg=PAPER,bd=0,highlightthickness=0)
        paper.pack(fill="both",expand=True)
        self.paper=paper
        self.photos=[]
        def ornament(file,x,y,w,h):
            im=art.source(file).resize((u(w),u(h)),Image.Resampling.LANCZOS)
            self.photos.append(ImageTk.PhotoImage(im,master=self))
            paper.create_image(u(x),u(y),image=self.photos[-1])
        def line(y,value,size=15,fg=INK,bold=False):
            return paper.create_text(u(253),u(y),text=value,font=self.font(size,bold),fill=fg)
        ornament("maple.jpg",253,4,506,9)
        ornament("agenda_blossom.png",444,54,122,84)
        ornament("blossom.png",253,58,74,74)
        line(117,"欢迎来到小棠工作台",27,GREEN,True)
        line(160,"很高兴与你相遇。",16,GREEN,True)
        line(193,"从今天开始，这里就是属于你的数字书桌。")
        line(225,"你可以在这里安排日程、记录灵感、")
        line(251,"规划未来，也可以在忙碌之余，摸摸桌面上的小伙伴。")
        paper.create_line(u(74),u(281),u(432),u(281),fill=LINE)
        line(308,"小棠工作台将永久免费，并持续完善。",16,GREEN,True)
        line(341,"如果你喜欢小棠，或者它恰好为你的生活带来了一点帮助，",14)
        line(367,"欢迎前往GitHub点亮一颗小星星。",14)
        line(393,"你的支持，是小棠继续成长的动力。",14)
        def action(x,y,w,text,cmd,primary=False):
            button=Tile(paper,text,cmd,w,39)
            button.set(active=primary)
            paper.create_window(u(x),u(y),window=button)
            return button
        if product.url("home"):
            self.support=action(253,441,222,"前往GitHub支持小棠",lambda:online(self,"home"),True)
        else:
            self.support=None
            disabled=frame_image(u(222),u(39),u(10),"#e6ebda","#beccae",u(1))
            self.photos.append(ImageTk.PhotoImage(disabled,master=self))
            paper.create_image(u(253),u(433),image=self.photos[-1])
            line(432,"前往GitHub支持小棠",14,GREEN,True)
            line(464,"项目地址待确认",12,MUTED)
        self.note=line(490,"更多项目信息，可在「设置 → 关于小棠」中查看。",13,MUTED)
        self.off=action(174,538,142,"不再弹出",self.dismiss)
        self.close=action(332,538,142,"关闭",self.destroy,True)
        self.deiconify()
        self.lift()
        self.grab_set()
        self.close.focus_force()

    def dismiss(self):
        path=marker(self.app)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as file:
                tmp=Path(file.name)
                file.write(b"1\n")
            os.replace(tmp,path)
        except OSError:
            self.paper.itemconfigure(self.note,text="无法保存偏好，请检查数据目录权限。")
            return
        finally:
            if tmp and tmp.exists():
                try:tmp.unlink()
                except OSError:pass
        self.destroy()
