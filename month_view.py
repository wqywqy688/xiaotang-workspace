"""Retained month canvas. One shared allocation for the grid and the day panel."""
import calendar
from datetime import date
from tkinter import font

import core
import desk_art as art


def allocation(width, height, scale, dpi, fraction):
    """Return non-overlapping card bounds in client pixels, also during transitions."""
    inset = max(7, round(31 * scale))
    x, y, right, bottom = inset, max(46, round(136 * scale)), width - inset, height - inset
    w, h = right - x, bottom - y
    gap = max(7, round(16 * scale))
    density = max(1, dpi / 96)
    # Respect both the logical width and the seven columns' pixel font minima.
    minimum = max(320, round(276*density))
    side = (w-gap)/density >= 860 and w-gap >= 7*96+44+minimum
    if side:
        extent = max(round(w * .315), minimum)
        split = right - round((extent + gap) * fraction)
        grid = (x, y, split, bottom)
        panel = (min(right, split + gap), y, right, bottom)
        target = (right - extent, y, right, bottom)
    else:
        # Reserve a readable grid even for six-week months. The agenda scrolls.
        extent = min(round(h * .41), max(116, h - round(348 * scale) - 108))
        split = bottom - round((extent + gap) * fraction)
        grid = (x, y, right, split)
        panel = (x, min(bottom, split + gap), right, bottom)
        target = (x, bottom - extent, right, bottom)
    return grid, panel, target, side


def month_data(conn, year, month):
    """Assign non-conflicting lanes once, independently of window dimensions."""
    import center
    days = calendar.Calendar().monthdatescalendar(year, month)
    by_day = {day: [] for week in days for day in week}
    lanes = {}
    ends = []
    for t in core.list_month_spans(conn, year, month):
        if t["span_start"]==t["span_end"]:
            by_day[date.fromisoformat(t["span_start"])].append(t)
            continue
        lane = next((i for i, end in enumerate(ends) if end < t["span_start"]), len(ends))
        if lane == len(ends):
            ends.append("")
        ends[lane] = t["span_end"]
        for day in by_day:
            if day.month == month and t["span_start"] <= str(day) <= t["span_end"]:
                lanes.setdefault(day, {})[lane] = t
    for t in core.list_month_tasks(conn, year, month):
        day = date.fromisoformat(t["due_at"][:10])
        if t["span_start"]:
            continue
        by_day[day].append(t)
    for rows in by_day.values():
        rows.sort(key=lambda t:(t["start_time"] or (t["due_at"] or "")[11:16],t["id"]))
    lunar = core.get_setting(conn, "lunar.grid", "1") == "1"
    labels = {day: core.lunar_short(day) for day in by_day if lunar and day.month == month}
    return days, by_day, lanes, labels, center.registry(conn)


class MonthPage:
    def __init__(self, desk, data=None):
        self.d = desk
        self.a = desk.app
        self.s = desk.g.s
        self.dpi = desk.winfo_fpixels("1i")
        self.today = date.today()
        self.selected = self.a.cal_selected
        self.handles = {}
        self.cells = {}
        self.cell_items = {}
        self.ids = {}
        self.style = {}
        self.positions = {}
        self.labels = {}
        self.bounds = None
        self.reload(data)

    def reload(self,data=None):
        self.year, self.month = self.a.cal_year, self.a.cal_month
        self.selected = self.a.cal_selected
        self.today = date.today()
        self.data = data or month_data(self.a.conn, self.year, self.month)
        self.weeks, self.timed, self.spans, self.lunar, self.kinds = self.data
        self.open_day={day:(lambda value=day:self.day(value)) for week in self.weeks for day in week}
        self.bands=[]
        for row,week in enumerate(self.weeks):
            for col,day in enumerate(week):
                for lane,t in self.spans.get(day,{}).items():
                    if col and self.spans.get(week[col-1],{}).get(lane) is t:continue
                    last=col+1
                    while last<7 and self.spans.get(week[last],{}).get(lane) is t:last+=1
                    shade=t["span_color"] or core.DEFAULT_SPAN_COLOR
                    if shade==core.DEFAULT_SPAN_COLOR:shade=self.kinds[t["kind"]]["color"]
                    from app import text_color_on
                    ink="#344f18" if shade=="#d9e3bc" else text_color_on(shade)
                    self.bands.append((row,col,last,day,lane,t["title"],shade,ink))
        self.labels.clear()
        self.cells.clear()
        self.cell_items.clear()
        self.bounds = None
        self.a.drawer.clear_slide()
        self.layout(self.a.drawer.fraction)

    def day(self, day):
        self.a.open_day(day)

    def scroll(self, event):
        # Some Windows versions send the wheel to the focused canvas.
        panel = self.a.drawer
        if panel.visible:
            x,y,r,b = self.bounds[1]
            if x<=event.x<=r and y<=event.y<=b:
                return panel.list.wheel(event)

    def select_day(self, day):
        old, self.selected = self.selected, day
        for value in (old, day):
            key = self.cell_items.get(value)
            if key:
                color = self.cell_color(value)
                self.d.itemconfigure(key, fill=color)
                self.style[("cell", value)]["fill"] = color
        self.highlight_selection()

    def highlight_selection(self):
        if self.selected not in self.cells:
            return
        x,y,u,v = self.cells[self.selected]
        self.item("chosen","rectangle",(x+1,y+1,u-1,v-1),fill="",
                  outline="" if self.selected==self.today else "#739548",width=2)
        self.d.tag_raise(self.ids["chosen"])

    def cell_color(self, day):
        if day == self.selected:
            return "#e3edd0"
        if day in self.spans:
            return "#f1f2e2"
        return art.CREAM

    def item(self, key, kind, points, **options):
        """Reuse Tk items so a resize moves content without clearing the canvas."""
        self.used.add(key)
        if key not in self.ids:
            self.ids[key] = getattr(self.d, "create_" + kind)(*points, **options)
        else:
            previous=self.positions[key]
            if previous!=points:
                if kind=="text":
                    self.d.tk.call(self.d._w,"move",self.ids[key],points[0]-previous[0],points[1]-previous[1])
                else:
                    self.d.tk.call(self.d._w,"coords",self.ids[key],*points)
            if self.style[key] != options:
                self.d.itemconfigure(self.ids[key], **options)
        self.positions[key]=points
        self.style[key] = options
        return self.ids[key]

    def rounded(self, key, box, r, color, border=""):
        x,y,u,v = box
        r = min(r, (u-x)/2, (v-y)/2)
        self.item(key, "polygon", (x+r,y,u-r,y,u,y,u,y+r,u,v-r,u,v,u-r,v,
                  x+r,v,x,v,x,v-r,x,y+r,x,y), smooth=True, splinesteps=16,
                  fill=color, outline=border)

    def card(self, name, box):
        x,y,u,v = box
        r = max(9, 27*self.s)
        self.rounded((name,"shadow"), (x-1,y+3,u,v+5), r, "#c9a17f")
        self.rounded(name, box, r, art.CREAM, "#fffdf8")

    def text(self, key, x, y, value, px, color=art.INK, bold=False, anchor="w", limit=None):
        spec = (self.d.family, -round(px), "bold" if bold else "normal")
        if spec not in self.d.fonts:
            self.d.fonts[spec] = font.Font(root=self.d, family=spec[0], size=spec[1], weight=spec[2])
        f = self.d.fonts[spec]
        if limit is not None:
            # Measure a bounded prefix once. Pixel limits vary on every animation tick.
            token = key, spec, value
            if token not in self.labels:
                flat = " ".join(value.split())
                self.labels[token] = (flat, f.measure(flat[:120]), {})
            flat, full, widths = self.labels[token]
            value = flat
            if full > limit or len(flat)>120:
                low,high = 0,min(120,len(flat))
                while low < high:
                    n = (low+high+1)//2
                    if n not in widths:
                        widths[n] = f.measure(flat[:n]+"…")
                    if widths[n] <= limit:
                        low = n
                    else:
                        high = n-1
                value = flat[:low]+"…" if limit >= px else ""
        return self.item(key,"text",(x,y),text=value,fill=color,font=f,anchor=anchor)

    def layout(self, fraction):
        d = self.d
        grid, panel, target, side = allocation(d.g.w,d.g.h,self.s,self.dpi,fraction)
        if self.bounds == (grid,panel):
            return
        self.bounds = grid,panel
        self.side = side
        self.used = set()
        del d.regions[len(d.nav_regions):]
        self.card("month",grid)
        if panel[2]-panel[0]>2 and panel[3]-panel[1]>2:
            self.card("detail",panel)
        self.paint_grid(grid)
        self.highlight_selection()
        for key in self.ids.keys()-self.used:
            d.delete(self.ids.pop(key))
            self.style.pop(key)
            self.positions.pop(key)
        # Multi-day bands are drawn above all of the cells they cross.
        if self.bands:
            d.tag_raise("month_span")
            d.tag_raise("month_span_label")
        self.a.drawer.place_in(panel,target,side,self.s)

    def paint_grid(self, grid):
        d = self.d
        x,y,u,v = grid
        s = self.s
        pad = min(max(7,round(26*s)), (u-x)*.035)
        left,right = x+pad,u-pad
        cw = (right-left)/7
        h = v-y
        head = min(max(36,114*s), h*.195)
        band = min(max(19,58*s), h*.102)
        top = y+head+band
        ch = (v-min(pad*1.25,h*.043)-top)/len(self.weeks)
        self.header(left,right,y,head)
        self.rounded("week",(left,top-band,right,top),min(band*.3,14*s),art.SAGE)
        self.item("week_base","rectangle",(left,top-band*.5,right,top),fill=art.SAGE,outline="")
        for j, label in enumerate("一二三四五六日"):
            self.text(("week",j),left+(j+.5)*cw,top-band/2,"周"+label,
                      max(10,min(band*.5,28*s)), "#324c1a",True,"center")
        date_px = max(10, min(max(13,28*s), ch*.40, cw*.28))
        date_h = min(ch, date_px*(1.37 if ch<55 else 1.56))
        line = max(14,min(round(25*s),int(ch-date_h-1)))
        cap = max(0,int((ch-date_h-1)/line))
        for i, week in enumerate(self.weeks):
            cy = top+i*ch
            for j,day in enumerate(week):
                cx = left+j*cw
                box = cx,cy,cx+cw,cy+ch
                self.cells[day] = box
                self.cell_items[day] = self.item(("cell",day),"rectangle",box,
                                          outline=art.RULE,fill=self.cell_color(day))
                d.button(box,self.open_day[day],"日期")
                tx,ty = cx+min(cw*.35,date_px*1.02),cy+date_h*.52
                today = day==self.today
                if today:
                    r = min(date_h*.47,cw*.29)
                    self.item(("today",day),"oval",(tx-r,ty-r,tx+r,ty+r),fill=art.GREEN,outline="")
                ink = "white" if today else art.INK if day.month==self.month else "#99968f"
                self.text(("date",day),tx,ty,day.day,date_px,ink,today,"center")
                lanes=self.spans.get(day,{})
                # Overflow already occupies the lunar label position at this density.
                occupied=max(lanes,default=-1)+1
                overflow=occupied>=cap and (self.timed[day] or occupied>cap)
                if not overflow and day in self.lunar and cw>=max(94,112*s):
                    self.text(("lunar",day),cx+cw-max(5,9*s),ty,self.lunar[day],
                              max(10,15*s),art.MUTED,False,"e",cw-date_px*2.2-10)
                self.events(day,j,cx,cy+date_h,cw,line,cap,ty)
        self.paint_spans(left,top,cw,ch,date_h,line,cap)

    def header(self,left,right,y,height):
        width = right-left
        cy = y+height/2
        unit = min(height/114,max(.37,self.s),width/810)
        px = max(13,round(43*unit))
        nav_w = max(21,60*unit)
        title_w = max(px*5.95,278*unit)
        first = left+nav_w/2
        last = left+nav_w*1.5+title_w
        self.text("month_title",(first+last)/2,cy,f"{self.year}年{self.month}月",
                  px,art.INK,True,"center")
        for dx,mid in ((-1,first),(1,last)):
            r = max(5,14*unit)
            self.item(("arrow",dx),"line",(mid-dx*r*.52,cy-r,mid+dx*r*.52,cy,mid-dx*r*.52,cy+r),
                      width=max(2,4*unit),fill=art.INK,capstyle="round",joinstyle="round")
            self.d.button((mid-nav_w/2,y+3,mid+nav_w/2,y+height-3),
                          lambda delta=dx:self.a._shift_month(delta),"切月")
        bh = min(height*.65,max(23,54*unit))
        add_w = max(74,199*unit)
        now_x = last+nav_w*.8
        now_w = min(max(43,112*unit),right-add_w-now_x-4)
        for name,l,w,label,fn in (("today_button",now_x,now_w,"今天",self.a._go_today),
                                  ("create",right-add_w,add_w,"＋ 新建事项",self.a.new_task)):
            add = name=="create"
            box = l,cy-bh/2,l+w,cy+bh/2
            if add:
                self.rounded("add_shadow",(l,cy-bh/2+3,l+w,cy+bh/2+3),bh/2,"#dbd6c4")
            self.rounded(name,box,bh/2,art.GREEN if add else art.CREAM,art.GREEN)
            self.text((name,"label"),l+w/2,cy,label,max(11,24*unit),
                      "white" if add else art.GREEN,not add,"center")
            self.d.button(box,fn,label)


    def events(self,day,j,x,y,width,line,cap,ty):
        spans = self.spans.get(day,{})
        timed = self.timed[day]
        count = len(spans)+len(timed)
        if not count:
            return
        start = max(spans, default=-1)+1
        free = max(0,cap-start)
        overflow = sum(lane>=cap for lane in spans)
        if len(timed)+overflow > free and free:
            free -= 1
        shown = min(free,len(timed))
        px = max(10,round(line*.71))
        for i, task in enumerate(timed[:shown]):
            mid = y+(start+i+.5)*line
            done = task["status"]=="已完成"
            clock=task["start_time"] or ("" if task["day_only"] else (task["due_at"] or "")[11:16])
            stamp = "✓ " if done else clock+" " if clock else ""
            if len(timed)==1 and not spans:
                stamp = "✓ " if done else ""
            color = task["span_color"]
            if not color or color==core.DEFAULT_SPAN_COLOR:color=self.kinds[task["kind"]]["color"]
            r = max(2,line*.175)
            cx = x+line*.5
            key = ("event",day,i)
            self.item((key,"dot"),"oval",(cx-r,mid-r,cx+r,mid+r),fill=color,outline="")
            self.text(key,x+line*.96,mid,stamp+task["title"],px,
                      art.MUTED if done else art.INK,limit=width-line*1.2)
        more = overflow+len(timed)-shown
        if more:
            if start+shown < cap:
                self.text(("more",day),x+line*.5,y+(start+shown+.5)*line,
                          f"+{more} 项",px,art.GREEN,True,limit=width-line*.65)
            else:
                lunar = ("lunar",day)
                if lunar in self.used:
                    self.used.discard(lunar)
                if width>=72:
                    self.text(("more",day),x+width-5,ty,f"+{more}",max(10,px*.86),
                              art.GREEN,True,"e",width*.42)
                else:
                    self.item(("small_more",day),"oval",(x+width-8,ty-2,x+width-4,ty+2),
                              fill=art.GREEN,outline="")

    def paint_spans(self,left,top,cw,ch,date_h,line,cap):
        for i,j,end,day,lane,title,shade,ink in self.bands:
            if lane>=cap:continue
            key=("span",day,lane)
            x1,x2=left+j*cw+4,left+end*cw-4
            cy=top+i*ch+date_h+(lane+.5)*line
            created=key not in self.ids
            self.rounded(key,(x1,cy-line*.46,x2,cy+line*.46),line*.45,shade)
            caption=self.text(("band",day,lane),x1+line*.55,cy,title,
                              max(10,line*.71),ink,True,limit=x2-x1-line)
            if created:
                self.d.addtag_withtag("month_span",self.ids[key])
                self.d.addtag_withtag("month_span_label",caption)
