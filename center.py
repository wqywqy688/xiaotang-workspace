"""Desk preferences, categories and existing daily rules."""
from datetime import date,datetime,timedelta
from tkinter import ttk
import prompts as messagebox
import tkinter as tk
import core,json,actions,recurrence as rec
import wood_ui
from desk_art import GREEN,CREAM,SAGE,MUTED,RULE,INK
from worktop import kind_color

SECTIONS=["通用设置","日历与时间","分类管理","提醒设置","备份与恢复","关于小棠"]


def section_title(d,route):
    if route=="theme":return "主题设置"
    if route=="categories":return "分类管理"
    return getattr(d,"section",SECTIONS[0])


COLORS=["#85a35c","#ce8377","#659fc6","#dfac53","#a488c7","#679f95"]
ICONS=["▣","◇","⌂","♡","☕","▤"]

def registry(c):
    saved=json.loads(core.get_setting(c,"categories","{}"))
    names=list(saved) or list(core.BASE_KINDS)
    for row in c.execute("SELECT DISTINCT kind FROM tasks"):
        if row[0] and row[0] not in names:names.append(row[0])
    if "其他" not in names:names.append("其他")
    if "未分类" not in names:names.append("未分类")
    return {k:saved.get(k,dict(icon=ICONS[i%6],color=COLORS[i%6])) for i,k in enumerate(names)}

def sync_colors(c):
    import skins
    skins.KIND_COLORS.clear()
    skins.KIND_COLORS.update({k:v["color"] for k,v in registry(c).items()})

def change(c,old,new,icon,color,target='其他'):
    kinds=registry(c)
    if old in ("其他","未分类") and new!=old:raise ValueError(f"“{old}”是系统默认分类，须保留。")
    if new and (new in kinds and new!=old or new in ("全部","全部分类")):raise ValueError("该名称已使用。")
    if new and len(new)>16:raise ValueError("分类名称最多 16 字。")
    if old and not new and (target==old or target not in kinds):
        raise ValueError("请选择其他分类接收事项")
    if old:
        kinds={new if k==old else k:v for k,v in kinds.items() if new or k!=old}
    if new:kinds[new]=dict(icon=icon,color=color)
    with c:
        if old and old!=new:c.execute("UPDATE tasks SET kind=? WHERE kind=?",(new or target,old))
        core.set_setting(c,"categories",json.dumps(kinds,ensure_ascii=False))
    core.KINDS[:]=kinds
    sync_colors(c)

def show(p):
    a,d,c=p.a,p.d,p.c
    if p.k=="cycles":return cycles(p)
    heading=section_title(d,p.k)
    tab=SECTIONS[0] if p.k=="theme" else heading
    p.text(72,199,"设置中心",35,b=True)
    p.button(232,173,119,"‹ 返回",a.back)
    p.line(380,166,380,p.h-60)
    p.button(75,792,236,"回收站",lambda:actions.browse(a,"回收站"))
    def go(t):
        if t==tab and p.k!="theme":return
        if t=="分类管理":
            a.show_view("categories",remember=p.k!="theme")
        else:
            d.section=t
            a.show_view("preferences")
    for i,name in enumerate(SECTIONS):
        y=249+88*i
        if name==tab:p.rect(58,y,292,74,SAGE,19)
        color=GREEN if tab==name else MUTED
        d.symbol(("settings","calendar","quadrant","bell","backup","info")[i],109*p.s,(y+37)*p.s,29,color)
        p.text(149,y+37,name,27,GREEN if tab==name else INK,tab==name)
        p.hit(58,y,292,74,lambda name=name:go(name),name)
    p.text(427,199,heading,39,GREEN,True)
    if p.k=="theme":
        import appearance
        return appearance.show(p)
    if tab=="分类管理":return categories(p)
    def band(y,name):
        p.rect(425,y,p.w-500,55,SAGE)
        p.text(449,y+27,name,26,GREEN,True)
    def line(y,name):
        p.text(456,y,name,26)
        p.line(448,y+40,p.w-84,y+40)
    def action(y,name,cmd,label="打开"):
        line(y,name)
        p.button(p.w-320,y-25,215,label,cmd)
    def toggle(y,name,key,default="1"):
        line(y,name)
        on=core.get_setting(c,key,default)=="1"
        x=p.w-178
        p.switch(x,y,76,39,on)
        def switch():
            core.set_setting(c,key,"0" if on else "1")
            d.draw()
        p.hit(x,y-23,82,46,switch,name)
    if tab=="通用设置":
        p.button(p.w-320,174,215,"桌宠设置",a.pet.settings)
        band(249,"启动与显示")
        line(348,"启动时打开")
        pages={"今日":"today","日历":"month","规划":"board","周期任务":"cycles","便利贴":"memo","全部事项":"all"}
        p.combo(p.w-474,324,365,list(pages),next((k for k,v in pages.items() if v==core.get_setting(c,"start.view")),"今日"),lambda v:core.set_setting(c,"start.view",pages[v]))
        action(435,"当前主题  ·  原木书桌",lambda:a.show_view("theme"),"主题设置")
        band(535,"今日首页")
        for i,(title,key) in enumerate([("显示周期任务","cycles"),("显示便利贴","memo"),("显示黄历入口","lunar")]):toggle(628+84*i,title,"show."+key)
    elif tab=="日历与时间":
        band(249,"月视图")
        toggle(350,"显示农历","lunar.grid")
        action(441,"查看今天黄历",lambda:a._open_almanac(date.today()))
    elif tab=="提醒设置":
        band(249,"运行期间的提醒")
        toggle(345,"到时弹窗","alerts")
        toggle(433,"播放提示音","sound")
        action(525,"消息与提醒",d.reminders)
    elif tab=="备份与恢复":
        band(249,"本机数据 · 完整备份包含事项、便利贴与设置")
        p.text(447,349,str(a.db_path) if hasattr(a,"db_path") else str(c.execute("PRAGMA database_list").fetchone()[2]),22,limit=p.w-560)
        for i,(name,cmd) in enumerate([("打开数据目录",a._open_data_folder),("备份完整数据库",a._backup_db),("事项 JSON",a._export_json),("事项 CSV",a._export_csv)]):
            action(434+90*i,name,cmd,["打开","备份","导出","导出"][i])
        band(775,"恢复说明")
        p.text(448,870,"退出程序并另存当前库。在独立目录验证数据库备份后再使用。",22,MUTED)
        p.text(448,910,"JSON 和 CSV 仅导出事项，不能恢复完整数据库。",22,MUTED)
        return
    elif tab=="关于小棠":
        import introduction
        return introduction.about(p)
    p.text(p.w-94,p.h-90,"✓  设置自动保存",22,MUTED,anchor="e")

def categories(p):
    d,c=p.d,p.c
    kinds=registry(c)
    old=getattr(d,"selected_kind",next(iter(kinds)))
    def select(name,saved=False):
        if not saved and getattr(d,"category_dirty",False):
            if not messagebox.askyesno("放弃修改","此分类尚未保存。确认切换并放弃修改？",parent=p.a):return
        d.category_dirty=False
        d.draft=None
        d.selected_kind=name
        d.draw()
    p.button(p.w-304,170,220,"＋ 新建分类",lambda:select(""),True)
    p.rect(406,261,392,630,CREAM,21,RULE)
    for i,name in enumerate(p.window("kinds",list(kinds),7,410,267,378,610)):
        y=283+i*83
        row=kinds[name]
        if name==old:p.rect(416,y,364,77,SAGE)
        p.text(432,y+38,"⋮",26,MUTED)
        p.text(477,y+38,row["icon"],35,row["color"])
        p.text(535,y+38,name,26,b=old==name,limit=213)
        p.hit(416,y,364,77,lambda name=name:select(name),name)
    x=844
    p.rect(x-21,261,p.w-x-48,630,CREAM,21,RULE)
    p.text(x+14,318,"编辑分类" if old else "新建分类",32,GREEN,True)
    meta=kinds.get(old,dict(icon=ICONS[0],color=COLORS[0])).copy()
    original=meta.copy()
    draft=getattr(d,"draft",None)
    if draft and draft[0]==old:meta=draft[2]
    var=tk.StringVar(d,draft[1] if draft and draft[0]==old else old)
    for i,label in enumerate(["分类名称","颜色","图标","预览"]):p.text(x+14,408+i*103,label,24)
    field=ttk.Entry(d,textvariable=var,font=(d.family,-max(15,int(24*p.s))))
    p.control(field,x+170,382,p.w-x-283,53)
    def preview(*args):
        d.draft=(old,var.get(),meta)
        d.category_dirty=(old!=var.get() or meta!=original)
        d.delete("preview")
        ident=p.text(x+182,717,meta["icon"]+"  "+var.get(),28,meta["color"],True,limit=p.w-x-316)
        d.addtag_withtag("preview",ident)
        for k,y,choices in [("color",511,COLORS),("icon",614,ICONS)]:
            i=choices.index(meta[k]) if meta[k] in choices else 0
            d.create_oval(*p.box(x+169+i*74,y-29,58,58),outline=GREEN,width=2,tags="preview")
    def choose(k,opt):
        meta[k]=opt
        preview()
    for i in range(6):
        u=x+198+74*i
        d.create_oval(*p.box(u-22,489,44,44),fill=COLORS[i],outline="")
        p.text(u,614,ICONS[i],32,anchor="center")
        for y,k,opt in [(511,"color",COLORS[i]),(614,"icon",ICONS[i])]:p.hit(u-29,y-26,58,54,lambda k=k,opt=opt:choose(k,opt),opt)
    preview()
    var.trace_add("write",preview)
    def reorder(step):
        if d.category_dirty:
            return p.a.notice("请先保存分类修改")
        names=list(kinds)
        i=names.index(old)
        new=max(0,min(len(names)-1,i+step))
        names.insert(new,names.pop(i))
        core.set_setting(c,"categories",json.dumps({k:kinds[k] for k in names},ensure_ascii=False))
        core.KINDS[:]=names
        d.draw()
    if old:
        for i,step in enumerate((-1,1)):
            p.button(p.w-322+115*i,294,106,["上移","下移"][i],lambda v=step:reorder(v),h=45)
    def commit(remove=False):
        name="" if remove else var.get().strip()
        target="其他"
        if remove:
            from overlays import overlay,frame,label
            w=overlay(p.a,"删除分类",485,206)
            header=frame(w,padx=20,pady=14)
            label(header,"将关联事项移至",22,True,GREEN).pack(side="left")
            wood_ui.action(header,"关闭",w.dismiss,"subtle","close").pack(side="right")
            v=tk.StringVar(w,"未分类")
            options=["未分类"]+[k for k in kinds if k!=old and k!="未分类"]
            wood_ui.Choice(w,textvariable=v,values=options,state="readonly").pack()
            def confirm():
                w.destroy()
                if v.get()=="未分类" and "未分类" not in core.KINDS:
                    change(c,"","未分类",ICONS[-1],COLORS[-1])
                change(c,old,"",**meta,target=v.get())
                d.kind=d.cycle_kind="全部分类"
                for state in p.a.list_state.values():state["filters"].pop("kind",None)
                select(v.get(),saved=True)
                p.a.notice("分类已删除，关联事项已转移")
            f=frame(w,padx=46,pady=19)
            ttk.Button(f,text="取消",command=w.destroy).pack(side="left")
            ttk.Button(f,text="确认删除",style="Primary.TButton",command=confirm).pack(side="right")
            return
        try:
            if not name and not remove:raise ValueError("请输入分类名称")
            change(c,old,name,**meta)
        except ValueError as ex:return messagebox.showwarning("分类",str(ex),parent=p.a)
        d.kind=d.cycle_kind="全部分类"
        for state in p.a.list_state.values():state["filters"].pop("kind",None)
        select(name or "其他",saved=True)
        p.a.notice("已更新分类")
    if old and old not in ("其他","未分类"):p.button(x+15,800,242,"删除分类",lambda:commit(True),color="#ae5142")
    p.button(p.w-377,800,255,"保存修改",commit,True)

def rule(a,t):
    from app import TaskDialog
    dlg=TaskDialog(a,t,period=None if t else "daily")
    a.wait_window(dlg)
    if dlg.result:a.refresh_current()


def cycles(p):
    a,c,d=p.a,p.c,p.d
    p.header("周期任务",a.new_daily,"＋ 新建周期任务")
    p.button(342,170,175,"今日执行",lambda:a.show_daily("今日执行"))
    p.button(539,170,175,"完成记录",lambda:actions.browse(a))
    def choose(key,value):
        setattr(d,key,value)
        d.scrolls["cycles","rules"]=0
        d.draw()
    p.button(736,170,215,"周期清单悬窗",a.open_sticky_window)
    for i,name in enumerate(("全部周期","每天","每周","每月","每年")):
        x=79+i*153
        p.button(x,265,142,name,lambda name=name:choose("period",name),getattr(d,"period","全部周期")==name)
    period=getattr(d,"period","全部周期")
    category=getattr(d,"cycle_kind","全部分类")
    state=getattr(d,"state_filter","全部状态")
    p.combo(p.w-335,264,231,["全部状态","启用","暂停"],state,lambda v:choose("state_filter",v))
    p.combo(p.w-600,264,238,["全部分类",*core.KINDS],category,lambda v:choose("cycle_kind",v))
    p.rect(70,350,p.w-140,65,SAGE)
    cols=[88,p.w*.33,p.w*.53,p.w*.70,p.w*.84]
    for x,name in zip(cols,["任务名称","重复规则","下次执行","状态","操作"]):p.text(x,382,name,26,GREEN,True)
    rows=[t for t in core.list_daily_templates(c) if category in ("全部分类",t["kind"]) and period in ("全部周期",rec.LABELS[t["repeat_rule"]]) and state in ("全部状态","暂停" if t["status"]=="已暂停" else "启用")]
    if not rows:p.text(100,495,"暂无符合条件的周期任务",25,MUTED)
    def pause(t):
        active=t["status"]!="已暂停"
        core.pause_rule(c,t["id"],active)
        a.notice("已暂停，保留历史记录" if active else "已恢复原周期")
        a.refresh_current()
    def more(t):
        a.rule_menu=wood_ui.menu(a,[
            ("执行历史",lambda:actions.browse(a,"执行历史",t["id"])),
            ("复制为单次事项",lambda:actions.copy_task(a,t)),
            ("删除整个系列",lambda:actions.delete(a,t))
        ],d.winfo_pointerx(),d.winfo_pointery(),t["title"][:15])
    for i,t in enumerate(p.window("rules",rows,6,68,418,p.w-135,510)):
        y=459+i*83
        active=t["status"]!="已暂停"
        p.d.create_oval(*p.box(cols[0],y-8,16,16),fill="#78994f" if active else "#b9bab4",outline="")
        p.text(cols[0]+33,y,t["title"],26,b=True,limit=cols[1]-173)
        p.hit(cols[0],y-30,cols[1]-123,60,lambda t=t:rule(a,t),"查看规则")
        p.text(cols[1],y,rec.summary(t).split("，")[0],22,limit=cols[2]-cols[1]-18)
        p.text(cols[2],y,rec.next_date(c,t),23)
        sx=cols[3]-12
        p.switch(sx,y,58,31,active)
        p.text(sx+67,y,"启用" if active else "暂停",22,GREEN if active else MUTED)
        p.hit(sx-4,y-24,140,48,lambda t=t:pause(t),"● 启用" if active else "○ 暂停")
        p.text(cols[4],y,"编辑",23,GREEN)
        p.hit(cols[4]-12,y-26,81,52,lambda t=t:rule(a,t),"编辑")
        p.text(cols[4]+97,y,"•••")
        p.hit(cols[4]+75,y-26,78,52,lambda t=t:more(t),"更多")
        p.line(77,y+41,p.w-85,y+41)
