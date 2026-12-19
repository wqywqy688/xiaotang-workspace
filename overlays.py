"""Non-reflowing local search, reminders and almanac."""
import tkinter as tk
from tkinter import ttk
from datetime import date,datetime,timedelta
import json,re
from PIL import ImageTk
import flow,core,design,desk_art as art,notes
import wood_ui as wood, form_widgets as ui, windows_input
from desk_art import CREAM,INK,GREEN,SAGE,MUTED

def frame(w,side="top",**kw):
    f=tk.Frame(w,bg=CREAM)
    f.pack(side=side,fill="x",**kw)
    return f

def label(w,title,size=18,bold=False,color=INK):
    return tk.Label(w,text=title,bg=CREAM,fg=color,font=("Microsoft YaHei UI",-size,"bold" if bold else "normal"))

def overlay(a,title,width,height,right=False):
    w=tk.Toplevel(a,bg=CREAM)
    w.withdraw()
    w.title(title)
    w.transient(a)
    w.overrideredirect(True)
    w.s=ui.theme(w)
    width=min(width,a.winfo_width()-56,a.winfo_screenwidth()-80)
    height=min(height,a.winfo_height()-135,a.winfo_screenheight()-105)
    x=a.winfo_rootx()+(a.winfo_width()-width-24 if right else (a.winfo_width()-width)//2)
    y=a.winfo_rooty()+round(120*a.desk.g.s)
    w.geometry(f"{width}x{height}+{max(0,min(x,a.winfo_screenwidth()-width-20))}+{max(0,min(y,a.winfo_screenheight()-height-76))}")
    w.dismiss=lambda:flow.close(w)
    w.protocol("WM_DELETE_WINDOW",w.dismiss)
    w.bind("<Escape>",lambda e:w.dismiss())
    flow.outside(w,w.dismiss)
    w.bind("<Alt-F4>",lambda e:w.dismiss())
    w.update_idletasks()
    w.deiconify()
    w.lift()
    w.update_idletasks()
    ui.rounded_window(w,22)
    w.grab_set()
    w.focus_force()
    design.fade(w)
    return w

def search(a):
    w=overlay(a,"全局搜索",853,680)
    line=frame(w,padx=25,pady=18)
    word=w.word=tk.StringVar(w)
    head=ui.Field(line,w.s,word,"搜索事项、周期任务和便利贴",large=True)
    head.leading="search"
    head.pack(side="left",expand=True,fill="x")
    entry=head.widget
    windows_input.guard_composition(entry)
    def clear():
        word.set("")
        entry.focus_set()
    wood.action(line,"清除",clear,"subtle").pack(side="left",padx=8,ipadx=6,ipady=6)
    wood.action(line,"关闭",w.dismiss,"subtle","close").pack(side="left",ipadx=5,ipady=6)
    strip=frame(w,padx=26)
    label(w,"↑ ↓  选择          Enter  打开          Esc  关闭",16,color=MUTED).pack(side="bottom",pady=16)
    results=w.results=tk.Text(w,font=(a.desk.family,-20,"bold"),height=1,width=1,wrap="none",bg=CREAM,fg=INK,bd=0,cursor="hand2",spacing1=8,spacing3=5,padx=17,highlightthickness=0,relief="flat",takefocus=0)
    bar=ttk.Scrollbar(w,command=results.yview)
    def scroll(lo,hi):
        bar.set(lo,hi)
        if float(hi)-float(lo)<.999:
            if not bar.winfo_manager():bar.pack(side="right",fill="y",before=results,padx=(0,12))
        elif bar.winfo_manager():bar.pack_forget()
    results.configure(yscrollcommand=scroll)
    results.tag_configure("hover",background="#eef1e5")

    results.tag_configure("sub",foreground=MUTED,font=(a.desk.family,-15))
    results.tag_configure("selected",background=SAGE)
    results.tag_configure("match",background="#f6db87")
    options=["全部","事项","周期任务","便利贴"]
    group=tk.StringVar(w,options[0])
    tabs=w.s.segments(strip,group,options)
    tabs.pack(side="left",fill="x",expand=True,padx=(0,24))
    filters=frame(w,padx=26,pady=11)
    category=w.category=tk.StringVar(w,"全部分类")
    state=w.state_filter=tk.StringVar(w,"全部状态")
    for var,values in [(category,["全部分类",*core.KINDS]),(state,["全部状态","未完成","已完成"])]:
        import center
        palette={k:v["color"] for k,v in center.registry(a.conn).items()} if var==category else {}
        wood.Choice(filters,textvariable=var,palette=palette,state="readonly",values=values,width=12).pack(side="left",padx=(0,10),ipady=5)
    amount=label(filters,"",16,color=MUTED)
    amount.pack(side="right")
    def source():
        tasks=[("事项",t) for t in core.list_tasks(a.conn) if not t["repeat_template_id"]
               or t["status"]=="已完成" or t["exception"] or t["occurrence_date"]==str(date.today())]
        return tasks+[("周期任务",t) for t in core.list_daily_templates(a.conn)]+[("便利贴",t) for t in notes.load(a.conn)]
    results.pack(fill='both',expand=True,padx=15,pady=10)
    data=source()
    found=[]
    def move(delta):
        if not found:return
        w.index=max(0,min(w.index+delta,len(found)-1))
        line=2*w.index+1
        results.tag_remove("selected","1.0","end")
        results.tag_add("selected",f"{line}.0",f"{line+2}.0")
        results.see(f"{line if delta<=0 else line+1}.0")
        return "break"
    def render(*args):
        q=word.get().strip()
        found.clear()
        w.index=0
        results.configure(state="normal")
        results.delete("1.0","end")
        for kind,t in data:
            if category.get() not in ("全部分类",t.get("kind")):continue
            if state.get()!="全部状态" and (kind=="便利贴" or (t.get("status")=="已完成")!=(state.get()=="已完成")):continue
            if group.get() not in ("全部","周期任务" if t.get("repeat_template_id") else kind):continue
            full=" ".join(str(t.get(k) or "") for k in ("title","notes","body","kind","location","source","due_at","repeat_time"))
            if t.get("completion_info") and t["status"]=="已完成":
                full+=" "+" ".join(str(value or "") for value in json.loads(t["completion_info"]).values())
            pos=full.lower().find(q.lower())
            if pos<0:continue
            found.append((kind,t))
            title=t["title"] or t.get("body","")
            if q and q.lower() not in title.lower():title=full[max(0,pos-9):pos+70]
            if q and title.lower().find(q.lower())>38:
                title="…"+title[title.lower().find(q.lower())-8:]
            title=" ".join(title.split())[:60]
            glyph="daily" if kind=="周期任务" or t.get("repeat_template_id") else "memo" if kind=="便利贴" else "calendar" if t.get("due_at") else "todo"
            results.image_create("end",image=w.s.icon(glyph,22),align="center")
            results.insert("end","  "+title+"\n")
            sub=t.get("due_at") or t.get("repeat_time") or t.get("color") or ""
            if t.get("day_only"):sub=sub[:10]
            if t.get("status")=="已完成":sub="已完成  "+(t.get("completed_at") or "")
            if t.get("repeat_template_id"):sub="周期执行  "+sub
            sub=t.get("kind","")+"   "+sub
            results.insert("end","    "+kind+"    "+sub+"\n","sub")
            if q:
                for match in re.finditer(re.escape(q),title,re.I):
                    line=len(found)*2-1
                    results.tag_add("match",f"{line}.{3+match.start()}",f"{line}.{3+match.end()}")
        amount.configure(text=f"找到 {len(found)} 条")
        if not found:results.insert("end","未找到匹配内容，请换个关键词。","sub")
        results.configure(state="disabled")
        move(0)
    def visit(e=None):
        if not found or (e and e.widget==entry and windows_input.confirming(entry)):return "break"
        if e and e.widget is results:
            i=(int(results.index(f"@{e.x},{e.y}").split(".")[0])-1)//2
            if i>=len(found):return
            w.index=i
        k,t=found[w.index]
        index=w.index
        pos=results.yview()[0]
        w.grab_release()
        w.withdraw()
        try:
            if k=="事项":a.edit_task(t["id"])
            elif k=="便利贴":a.wait_window(notes.edit(a.desk,t["id"]))
            else:
                import center
                center.rule(a,t)
        finally:
            if w.winfo_exists():
                w.deiconify()
                w.grab_set()
                data[:]=source()
                render()
                move(next((i for i,(kind,r) in enumerate(found) if kind==k and r["id"]==t["id"]),index))
                results.yview_moveto(pos)
                entry.focus_set()
        return "break"
    w.entry=entry
    def hover(e):
        row=(int(results.index(f"@{e.x},{e.y}").split(".")[0])-1)//2
        results.tag_remove("hover","1.0","end")
        if row<len(found):results.tag_add("hover",f"{row*2+1}.0",f"{row*2+3}.0")
    results.bind("<Motion>",hover)
    results.bind("<Leave>",lambda e:results.tag_remove("hover","1.0","end"))
    results.bind("<Button-1>",visit)
    for key,step in [("Down",1),("Up",-1)]:entry.bind("<"+key+">",lambda e,n=step:move(n))
    entry.bind("<Return>",visit)
    for var in (group,word,category,state):var.trace_add("write",render)
    render()
    entry.focus_set()
    return w

snooze = core.snooze


def reminders(a):
    w=overlay(a,"消息与提醒",568,930,True)
    header=frame(w,pady=12,padx=20)
    title=label(header,"消息与提醒",27,True)
    title.pack(side="left")
    ui.moveable(w,header,title)
    wood.action(header,"",w.dismiss,"subtle","close").pack(side="right",ipadx=8,ipady=7)
    tabs=frame(w,padx=18,pady=8)
    unread=tk.BooleanVar(w)
    c=a.conn
    def prefs():
        w.destroy()
        a.desk.section="提醒设置"
        a.show_view("preferences")
    wood.action(w," 提醒设置",prefs,"subtle","settings").pack(side="bottom",pady=12,ipadx=8,ipady=5)
    area=design.scroll_form(w,CREAM,auto_hide=True)
    def fit(e):
        canvas=area.master
        canvas.configure(scrollregion=(0,0,max(canvas.winfo_width(),area.winfo_reqwidth()+32),
                                       max(canvas.winfo_height(),area.winfo_reqheight()+24)))
    area.bind("<Configure>",fit,add="+")
    def key(t):return "read."+str(t["id"])
    def reload(mark=False):
        for item in area.winfo_children():item.destroy()
        now=core.now_str()
        rows=core.inbox(c,now)
        rows.sort(key=lambda t:(t["remind_at"]>now,abs((datetime.strptime(t["remind_at"],core.TIME_FMT)-datetime.now()).total_seconds())))
        last=None
        count=0
        if mark:
            with c:
                c.executemany("INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)",
                              [(key(t),t["remind_at"]) for t in rows if t["remind_at"]<=now])
            rows=core.inbox(c,now)
        for t in rows:
            stamp=t["remind_at"]
            future=stamp>now
            new=t["unread"]
            if new:count+=1
            if unread.get() and not new:continue
            group=("待提醒  " if future else "")+stamp[:10].replace(str(date.today()),"今天").replace(str(date.today()-timedelta(days=1)),"昨天")
            if last!=group:
                h=label(area,group,17,True,GREEN)
                h.configure(anchor="w",bg=SAGE,padx=14,pady=6)
                h.pack(fill="x",pady=6)
                last=group
            line=frame(area,padx=10)
            label(line,stamp[11:],16,color=MUTED).pack(side="right")
            dot=tk.Canvas(line,bg=CREAM,width=22,height=23,highlightthickness=0)
            dot.pack(side="left",padx=(0,4))
            dot.create_oval(3,7,14,18,fill=GREEN if new else "#d2d4c8",outline="")
            title=label(line,t["title"],19,True)
            title.configure(wraplength=330,justify="left")
            title.pack(side="left")
            detail=core.cycles.plan(t)
            label(area,detail,15,color=MUTED).pack(anchor="w",padx=38)
            bar=frame(area,padx=36,pady=(7,11))
            if not future:ttk.Button(bar,text="10 分钟后提醒",style="Small.TButton",command=lambda k=t["id"]:(snooze(c,k),reload())).pack(side="left")
            def inspect(t=t):
                if t["remind_at"]<=core.now_str():core.set_setting(c,key(t),t["remind_at"])
                a.desk.update_bell()
                pos=area.master.yview()[0]
                w.grab_release()
                w.withdraw()
                try:a.edit_task(t["id"])
                finally:
                    w.deiconify()
                    w.grab_set()
                    reload()
                    area.master.yview_moveto(pos)
            ttk.Button(bar,text="查看事项",command=inspect,style="Small.TButton").pack(side="left",padx=7)
            tk.Frame(area,bg="#e2dfd2",height=1).pack(fill="x",padx=14,pady=(0,8))
        if last is None:label(area,"当前没有符合条件的提醒",18,color=MUTED).pack(pady=48)
        a.desk.update_bell(count)
        badge.configure(text=f"未读  {count}")
        area.master.yview_moveto(0)
    for title,val in [("全部",False),("未读",True)]:
        badge=ttk.Radiobutton(tabs,text=title,variable=unread,value=val,command=reload,style=w.s.prefix+"tab.TRadiobutton",width=8)
        badge.pack(side="left",padx=2,ipady=4)
    wood.action(tabs,"全部标为已读",lambda:reload(True)).pack(side="right",ipadx=10,ipady=4)
    reload()
    def check_messages():
        stamp=core.now_str()
        if stamp!=w.stamp and w.winfo_ismapped():
            w.stamp=stamp
            pos=area.master.yview()[0]
            reload()
            area.master.yview_moveto(pos)
        w.timer=w.after(2000,check_messages)
    w.stamp=core.now_str()
    w.timer=w.after(2000,check_messages)
    w.bind("<Destroy>",lambda e:w.after_cancel(w.timer) if e.widget is w else None,add="+")
    return w

def almanac(w):
    a=w.master
    width=min(1050,a.winfo_width()-60,w.winfo_screenwidth()-70)
    height=min(615,a.winfo_height()-83,w.winfo_screenheight()-108)
    x=min(w.winfo_screenwidth()-width-20,max(0,a.winfo_rootx()+(a.winfo_width()-width)//2))
    y=min(w.winfo_screenheight()-height-78,max(0,a.winfo_rooty()+(a.winfo_height()-height)//2))
    w.geometry(f"{width}x{height}+{x}+{y}")
    w.configure(bg="#dfae78")
    f=tk.Frame(w,bg=CREAM)
    f.pack(fill="both",expand=True,padx=9,pady=10)
    top=frame(f)
    from PIL import Image,ImageDraw
    im=Image.new("RGB",(width-18,54),CREAM)
    draw=ImageDraw.Draw(im)
    for j in range(12):
        u=int((j+.5)*im.width/12)
        draw.ellipse((u-10,19,u+10,39),fill="#805321")
        for off,col in [(7,"#80501e"),(5,"#d59737"),(3,"#ffdb84"),(1,"#fff9dc")]:
            draw.rounded_rectangle((u-off,-4,u+off,33),off,fill=col)
    w.rings=ImageTk.PhotoImage(im,master=w)
    tk.Label(top,image=w.rings,bd=0).pack()
    foot=frame(f,"bottom",padx=28,pady=13)
    ttk.Entry(foot,textvariable=w.date_var,width=13).pack(side="left")
    ttk.Button(foot,text="跳转",command=w._show_from_entry,style="Small.TButton").pack(side="left")
    ttk.Button(foot,text="回到今天",style="Primary.TButton",command=w._today).pack(side="right")
    w.source_label=label(foot,"",13,color=MUTED)
    w.source_label.pack(side="left",padx=8)
    for side,step in [("left",-1),("right",1)]:
        ttk.Button(f,text="‹" if step<0 else "›",width=2,style="Secondary.TButton",command=lambda n=step:w._shift(n)).pack(side=side,padx=9)
    left=tk.Frame(f,bg=CREAM,width=round(width*.36))
    left.pack(side="left",fill="y")
    left.pack_propagate(False)
    ttk.Separator(f,orient="vertical").pack(side="left",fill="y",padx=8)
    w.parts=[]
    for size in (30,148,39,23,20):
        item=label(left,"",round(size*height/615),True,GREEN)
        item.pack(expand=True)
        w.parts.append(item)
    w.text=tk.Text(f,wrap="word",bg=CREAM,fg=INK,bd=0,width=1,height=1,font=(a.desk.family,-21),spacing3=9)
    w.text.pack(fill="both",expand=True,padx=18,pady=10)
    for name,color,size in [("heading",GREEN,32),("yi",GREEN,25),("ji","#b65638",25),("muted",MUTED,17)]:
        w.text.tag_configure(name,foreground=color,font=(a.desk.family,-size,"bold"))
    w.bind("<Escape>",lambda e:flow.close(w))
    flow.outside(w,lambda:flow.close(w))
    design.fade(w)

def show_day(w,day):
    from lunar_python import Solar
    w.date_var.set(str(day))
    lunar=Solar.fromYmd(day.year,day.month,day.day).getLunar()
    data=core.almanac_for(day)
    w.title(f"黄历 · {day:%Y年%m月%d日}")
    season=("❄   冬","❀   春","☀   夏","❖   秋")[day.month%12//3]
    for part,text in zip(w.parts,[day.strftime("%Y年%m月"),day.day,core.chinese_weekday(day),core.lunar_full(day),season]):
        part.configure(text=text)
    t=w.text
    t.configure(state="normal")
    t.delete("1.0","end")
    t.insert("end","▣  今日黄历\n" if day==date.today() else "▣  黄历\n","heading")
    for tag,key in [("yi","宜"),("ji","忌")]:
        t.insert("end",key+"   ",tag)
        t.insert("end","  ".join(data[tag])+"\n")
    t.insert("end","节气    "+(lunar.getJieQi() or lunar.getPrevJieQi().getName())+"   ·   下一节气  "+lunar.getNextJieQi().getName()+"\n","yi")
    t.insert("end",f"值神    {data['tian_shen']}（{data['luck']}）","muted")
    t.configure(state="disabled")
    w.source_label.configure(text="民俗参考  ·  "+data["source"])
