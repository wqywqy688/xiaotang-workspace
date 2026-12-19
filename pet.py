"""Local desktop companion. No database access or image persistence."""
from pathlib import Path
import json
import os
import tempfile
from time import perf_counter
from math import ceil
import tkinter as tk
from tkinter import messagebox
from PIL import Image
from pet_ui import Settings
import design
from pet_motion import Rig, Spring, pose, Pose
from pet_motion import Rush, DEFAULT_HZ, MIN_HZ, MAX_HZ, RELEASE_TIME
from pet_surface import Surface, workarea
from pet_catalog import Gallery, NAMES, DEFAULT

SIZES={"小":132,"中":182,"大":242}
PAPER="#fbf4e7"
GREEN="#40582c"
SAGE="#e0e5ce"
INK="#32291e"

def options(prefs):
    opts=dict.fromkeys((*NAMES, "hand"), "")
    opts.update(version=2,normal_depth=100,normal_bounce=100,crazy_depth=100,crazy_bounce=100,
                mode="normal",hz=DEFAULT_HZ,role=DEFAULT,size="中",top=True,xy=None,
              enabled=False)
    try:
        val=json.loads(prefs.read_text("utf8"))
        if not isinstance(val,dict):return opts
        if val.get("mode")=="crazy":opts["mode"]="crazy"
        hz=val.get("hz")
        if type(hz) is int and MIN_HZ<=hz<=MAX_HZ:opts["hz"]=hz
        if val.get("role") in tuple(NAMES):opts["role"]=val["role"]
        for mode in ("normal","crazy"):
            for key,lo,hi in (("depth",70,115),("bounce",50,130)):
                name=mode+"_"+key
                if type(val.get(name)) is int and lo<=val[name]<=hi:opts[name]=val[name]
        for key in (*NAMES,"hand"):
            if isinstance(val.get(key),str) and len(val[key])<=4096:
                opts[key]=val[key]
        for key in ("enabled","top"):
            if type(val.get(key)) is bool:opts[key]=val[key]
        if val.get("size") in tuple(SIZES):opts["size"]=val["size"]
        xy=val.get("xy")
        if isinstance(xy,list) and len(xy)==2 and all(type(n) is int and abs(n)<100000 for n in xy):
            opts["xy"]=tuple(xy)
    except (OSError,ValueError,RecursionError):
        pass
    return opts

class Companion:
    def __init__(self,app):
        self.app=app
        self.path=Path(app.db_path).parent/"companion.local.json"
        self.gallery=Gallery()
        self.cfg=options(self.path)
        self.write_job=None
        self.popup=self.rush=self.idle=None
        self.surface=self.rig=self.dialog=self.job=self.hold=None
        self.drag=None
        self.problem=""
        self.queued=False
        self.closed=False
        self.sizes=tuple(SIZES)
        self.startup=app.after(300,self.start)

    def start(self):
        self.startup=None
        if self.cfg["enabled"] and not self.closed and not self.surface:
            try:self.show(self.cfg)
            except Exception:
                self.problem="桌宠未能显示，请检查两张透明 PNG 后重新开启。"
                self.cfg["enabled"]=False

    def save(self):
        if self.write_job is not None:
            self.app.after_cancel(self.write_job)
            self.write_job=None
        # Local preferences only: exclude photo bytes and paths from SQLite backups.
        temp=None
        try:
            with tempfile.NamedTemporaryFile("w",encoding="utf8",delete=False,
                                             dir=self.path.parent,prefix=".pet-",suffix=".tmp") as f:
                temp=Path(f.name)
                json.dump(self.cfg,f,ensure_ascii=False)
            os.replace(temp,self.path)
        except OSError:
            if temp:temp.unlink(missing_ok=True)
            self.problem="本次设置仅在本次运行有效，未能写入本地偏好。"
            messagebox.showwarning("小棠桌宠",self.problem,parent=self.app)

    def preferences(self,continuous=False):
        if self.dialog and self.dialog.winfo_exists():self.dialog.sync()
        if continuous:
            if self.write_job is not None:self.app.after_cancel(self.write_job)
            self.write_job=self.app.after(240,self.save)
        else:
            self.save()

    def flush(self):
        if self.write_job is not None:self.save()

    def tune(self,rig,cfg):
        mode=cfg["mode"]
        rig.depth=cfg[mode+"_depth"]/100
        rig.bounce=cfg[mode+"_bounce"]/100

    def change(self,continuous=False,**values):
        """Apply a valid update first. A hidden companion stays hidden."""
        cfg=dict(self.cfg,**values)
        if cfg==self.cfg and not ({"hand",cfg["role"]} & values.keys()):return True
        try:
            if self.surface and any(k in values for k in ("role","size","hand",cfg["role"])):
                self.show(cfg)
            elif self.surface:
                if "top" in values:
                    self.surface.top=cfg["top"]
                    self.surface.move(self.surface.xy)
                if "xy" in values:
                    _,_,r,b=workarea()
                    w,h=self.rig.canvas
                    self.surface.move(cfg["xy"] or (r-w-12,b-h-16))
                    cfg["xy"]=self.surface.xy
                if "mode" in values:
                    self.cancel_drag()
                    self.rest()
                    self.rush=Rush(self.rig) if cfg["mode"]=="crazy" else None
                self.tune(self.rig,cfg)
                if self.rush and any(k.endswith(("_bounce","_depth")) for k in values):
                    self.rush.cache.clear()
                if self.job=="normal":self.spring.bounce=self.rig.bounce
        except (OSError,ValueError,Image.DecompressionBombError,tk.TclError):
            self.problem="图片或窗口不可用，请检查素材后重试。"
            if self.dialog:self.dialog.sync()
            return False
        self.cfg=cfg
        self.problem=""
        self.preferences(continuous)
        return True

    def display(self,visible):
        if visible and not self.surface:
            try:self.show(self.cfg)
            except (OSError,ValueError,Image.DecompressionBombError,tk.TclError):
                self.problem="请先选择有效的角色和手掌图片。"
                if self.dialog:self.dialog.sync()
                return False
        if not visible:self.stop()
        self.cfg["enabled"]=bool(self.surface)
        self.problem=""
        self.preferences()
        return True

    def show(self,cfg):
        layers=[self.gallery.layer(k,cfg[k]) for k in (cfg["role"],"hand")]
        size=round(SIZES[cfg["size"]]*min(2.,max(1.,self.app.winfo_fpixels("1i")/96)))
        l,t,r,b=workarea()
        size=min(size,int((b-t)*.53),int((r-l)*.52))
        rig=Rig(*layers,size,cfg["role"])
        self.tune(rig,cfg)
        for angle in range(rig.touch.angle-3,rig.touch.angle+4):rig.palm(angle)
        w,h=rig.canvas
        xy=cfg["xy"] or (r-w-12,b-h-16)
        if self.rig and cfg["xy"]:
            ow,oh=self.rig.canvas
            xy=(xy[0]+(ow-w)//2,xy[1]+oh-h)
        rush=Rush(rig) if cfg["mode"]=="crazy" else None
        idle=rig.frame(pose(0),0).convert("RGBa").tobytes("raw","BGRa")
        surface=self.surface
        if surface:
            self.cancel_drag()
            self.job=None
            self.queued=False
            surface.precision(False)
            surface.events.clear()
            surface.replace(rig.canvas,xy,cfg["top"],idle)
        else:
            surface=Surface(self,rig.canvas,xy,cfg["top"])
            try:surface.blit(idle)
            except Exception:
                surface.close()
                raise
        self.rig,self.surface=rig,surface
        self.idle,self.rush=idle,rush
        cfg["xy"]=surface.xy
        self.problem=""


    def reposition(self):
        if self.surface:self.surface.move(self.surface.xy)

    def cancel_drag(self):
        self.drag=self.hold=None

    def press(self,e):
        if self.popup:self.popup.dismiss()
        self.drag=(e.x_root,e.y_root,*self.surface.xy,False)
        self.hold=perf_counter()+.29 if self.cfg["mode"]=="normal" else None

    def move(self,e):
        if not self.drag:return
        x,y,l,t,moved=self.drag
        dx,dy=e.x_root-x,e.y_root-y
        if not moved and max(abs(dx),abs(dy))<6:return
        if not moved and self.rush:self.rest()
        self.drag=x,y,l,t,True
        self.hold=None
        self.surface.move((l+dx,t+dy))

    def release(self,e):
        if not self.drag:return
        moved=self.drag[-1]
        short=self.hold is not None
        self.cancel_drag()
        if moved:
            self.cfg["xy"]=self.surface.xy
            self.save()
        elif short:self.pat()

    def set_mode(self,mode):
        self.change(mode=mode)

    def rest(self):
        if self.rush:
            self.rush.cache.clear()
            self.rush.pressure=0.
        if self.surface:
            self.surface.precision(False)
            if self.job:self.surface.blit(self.idle)
        self.job=None
        self.queued=False

    def begin(self,kind,now):
        self.surface.precision(kind!="normal" and not self.reduced)
        self.job=kind
        self.start_time=self.last=self.due=now

    def pat(self):
        if not self.surface:return
        if self.job=="normal":
            self.queued=True
            return
        self.reduced=not design.motion_allowed()
        if self.rush:
            self.rush.resume()
            self.begin("manual",perf_counter())
        else:
            self.spring=Spring(self.rig.bounce)
            self.begin("normal",perf_counter())

    def normal_frame(self,now):
        elapsed=now-self.start_time
        final=elapsed>=(.45 if self.reduced else 1.65)
        p=Pose(0,0,0,1) if self.reduced and not final else pose(elapsed)
        val=0 if self.reduced or final else self.spring.step(p.press,now-self.last)
        self.last=now
        self.surface.paint(self.rig.frame(p,val))
        if final:
            self.job=None
            if self.queued or (self.drag and not self.drag[-1]):
                self.queued=False
                self.pat()
        elif self.reduced:
            self.due=self.start_time+.45

    def hover(self,now):
        # While a drag or menu is active, suspend hover input.
        if self.popup or (self.drag and self.drag[-1]):
            if self.job:self.rest()
            return
        inside=self.rush.contains(self.surface.pointer())
        if inside:
            if self.job=="manual":
                self.job="hover"
            elif self.job!="hover":
                self.reduced=not design.motion_allowed()
                self.rush.resume()
                self.begin("hover",now)
        elif self.job=="hover" or (self.job=="manual" and now-self.start_time>=.85):
            if self.reduced:
                self.rest()
                return
            self.rush.release()
            self.begin("release",now)

    def advance(self):
        now=perf_counter()
        try:
            if self.hold is not None and now>=self.hold:
                self.hold=None
                self.pat()
            if self.rush:self.hover(now)
            if not self.job or now<self.due:return
            elapsed=now-self.start_time
            # One monotonic timeline. Drop missed deadlines without queuing obsolete frames.
            frame=int(elapsed*60)
            self.due=self.start_time+(frame+1)/60
            if self.job=="normal":
                self.normal_frame(now)
            elif self.job=="release":
                if elapsed>=RELEASE_TIME:self.rest()
                else:self.surface.paint(self.rush.settle(elapsed))
            elif self.reduced:
                self.surface.paint(self.rush.render(.12))
                self.due=float("inf")
            else:
                self.surface.blit(self.rush.beat(frame/60,self.cfg["hz"]))
        except (OSError,tk.TclError):
            self.stop()
            self.problem="桌宠窗口暂不可用，请重新开启。"
            if self.dialog:self.dialog.sync()

    def delay(self):
        # Idle checks never repaint. While dragging, consume queued motion more often.
        delay=12 if self.drag else (24 if self.rush else 32)
        if self.job:
            delay=min(delay,(self.due-perf_counter())*1000)
        return max(1,ceil(delay))

    def stop(self):
        self.job=self.hold=self.drag=None
        self.queued=False
        if self.surface:self.surface.close()
        self.rig=self.rush=self.idle=self.surface=None


    def hide(self):
        self.display(False)

    def close(self):
        self.closed=True
        self.flush()
        if self.popup:self.popup.dismiss()
        if self.startup is not None:self.app.after_cancel(self.startup)
        self.startup=None
        self.stop()

    def menu(self,e):
        if self.rush:self.rest()
        self.cancel_drag()
        if self.popup:self.popup.dismiss()
        if self.dialog and self.dialog.winfo_exists():
            if self.app.state() in ("iconic","withdrawn"):self.app.deiconify()
            self.dialog.present()
        elif self.app.grab_current():
            self.settings()
        else:
            self.popup=PetMenu(self,e.x_root,e.y_root)

    def settings(self,page="settings"):
        if self.closed:return
        if self.startup is not None:
            self.app.after_cancel(self.startup)
            self.start()
        if self.rush:self.rest()
        if self.popup:self.popup.dismiss()
        if self.app.state() in ("iconic","withdrawn"):
            self.app.deiconify()
            self.app.update_idletasks()
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.present(page)
            return
        modal=self.app.grab_current()
        if modal:
            modal.winfo_toplevel().lift()
            messagebox.showinfo("桌宠设置","请先完成当前窗口里的操作，再打开桌宠设置。",parent=modal)
            return
        self.app.lift()
        self.dialog=Settings(self,page)


class PetMenu(tk.Toplevel):
    """Keep the popup alive until selection. Hand control back to Tk before opening a dialog."""
    def __init__(self,pet,x,y):
        super().__init__(pet.app,bg="#b3b89c",padx=1,pady=1)
        self.pet=pet
        self.withdraw()
        self.title("小棠 · 桌宠菜单")
        self.overrideredirect(True)
        self.attributes("-topmost",True)
        self.items=[]
        def choice(mode,label):
            mark="✓  " if pet.cfg["mode"]==mode else "    "
            return mark+label,lambda:pet.set_mode(mode)
        for title,action in (("摸摸头",pet.pat),("更换桌宠",lambda:pet.settings("gallery")),
                             ("桌宠设置",pet.settings),choice("normal","普通模式"),
                             choice("crazy","疯狂模式"),("隐藏桌宠",pet.hide)):
            if len(self.items) in (3,5):
                tk.Frame(self,height=1,bg="#cdd5b2").pack(fill="x")
            item=tk.Button(self,text=title,command=lambda f=action:self.run(f),anchor="w",
                           font=(design.font_family(self),11),bg=PAPER,fg=INK,relief="flat",
                           activebackground=SAGE,activeforeground=GREEN,bd=0,padx=21,pady=6,
                           cursor="hand2")
            item.pack(fill="x")
            self.items.append(item)
        self.bind("<Escape>",lambda e:self.dismiss())
        self.bind("<FocusOut>",lambda e:self.pet.app.after_idle(self.check_focus))
        self.bind("<Down>",lambda e:self.step(1))
        self.bind("<Up>",lambda e:self.step(-1))
        self.bind("<Return>",lambda e:self.activate())
        self.update_idletasks()
        l,t,r,b=workarea((x,y))
        x=max(l,min(x,r-self.winfo_reqwidth()))
        y=max(t,min(y,b-self.winfo_reqheight()))
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.lift()
        self.items[0].focus_force()

    def check_focus(self):
        if self.winfo_exists() and self.focus_displayof() not in (self,*self.items):
            self.dismiss()

    def step(self,direction):
        current=self.focus_displayof()
        i=self.items.index(current) if current in self.items else 0
        self.items[(i+direction)%len(self.items)].focus_set()
        return "break"

    def activate(self):
        current=self.focus_displayof()
        if current in self.items:current.invoke()
        return "break"

    def dismiss(self):
        if self.pet.popup is self:self.pet.popup=None
        self.destroy()

    def run(self,action):
        self.dismiss()
        self.pet.app.after_idle(action)
