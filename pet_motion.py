"""Offline two-layer pet rig. No Tk, paths, clock or user settings in the animation."""
from pathlib import Path
from dataclasses import dataclass
from math import exp, sin, cos, pi, acos
from PIL import Image, ImageOps, ImageFilter

def load_layer(path):
    """Keep the alpha edges but discard transparent margins and stray low-alpha dust."""
    path=Path(path)
    if (not path.is_absolute() or path.drive.startswith("\\\\") or
            path.suffix.lower()!=".png" or not path.is_file() or path.stat().st_size>32*1024*1024):
        raise ValueError("请选择本机 PNG 文件，最大 32 MiB")
    with Image.open(path, formats=("PNG",)) as src:
        if src.format != "PNG" or max(src.size)>8192 or src.width * src.height > 16_000_000 or src.is_animated:
            raise ValueError("请选择不超过 1600 万像素的透明 PNG")
        im = ImageOps.exif_transpose(src).convert("RGBA")
    alpha = im.getchannel("A")
    box = alpha.point(lambda x: 255 if x >= 64 else 0).getbbox()
    if not box or alpha.getextrema()[0] > 10 or alpha.getextrema()[1] < 180 or min(im.size) < 16:
        raise ValueError("请使用带有透明背景的有效 PNG")
    x, y, r, b = box
    if min(r-x, b-y) < 10 or max((r-x)/(b-y),(b-y)/(r-x)) > 5:
        raise ValueError("有效画面过窄，请重新裁剪素材")
    return im.crop((max(0,x-2),max(0,y-2),min(r+2,im.width),min(b+2,im.height)))

def ease(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)

@dataclass(frozen=True)
class Pose:
    # Pressure and displacement have independent phases.
    press: float
    slide: float
    roll: float
    opacity: float

def pose(t):
    fade = ease(t/.115)*ease((1.34-t)/.14)
    travel = ease((t-.03)/1.19)
    phase = travel*2*pi
    beat = .5-.5*cos(phase*2)
    return Pose((.22+.78*beat)*fade, sin(phase)*fade,
                -cos(phase)*fade,fade)

class Spring:
    """Exact damped step for a constant target during dt, stable after a UI stall."""
    def __init__(self, bounce=1.):
        self.bounce=bounce
        self.x = self.v = 0.

    def step(self, target, dt):
        a,w = 10./self.bounce,22.
        y = self.x-target
        b = (self.v+a*y)/w
        k = exp(-a*dt)
        c,s = cos(w*dt),sin(w*dt)
        self.x = target + k*(y*c+b*s)
        self.v = k*(self.v*c-(a*b+w*y)*s)
        return self.x

def profile(im, top):
    a = im.getchannel('A').filter(ImageFilter.MedianFilter(3)).point(lambda v:255 if v>=128 else 0)
    edge=[]
    for i in range(im.width):
        b=a.crop((i,0,i+1,im.height)).getbbox()
        edge.append((b[1] if top else b[3]) if b else None)
    return edge

def fit(im,w,h):
    return ImageOps.contain(im,(w,h),Image.Resampling.LANCZOS)

@dataclass(frozen=True)
class Touch:
    width: float
    angle: int
    reach: float
    depth: float
    pressure: float
    slide: float
    sink: float
    seam: float
    sway: float


# Generic user-supplied layers. Anchor the real crown and preserve the feet.
CONTACT = Touch(.65, -30, .56, .128, .022, .065, .055, .68, .008)


class Rig:
    def __init__(self, child, hand, size, role="slot1"):
        self.role=role
        self.depth=self.bounce=1.
        self.touch=CONTACT
        self.size=size
        self.child=fit(child,size,size)
        w,h=self.child.size
        self.outline=profile(self.child,True)
        # Take the centre of the actual crown rather than the picture centre.
        crown=[i for i,y in enumerate(self.outline) if y is not None and y<=max(2,h*.025)]
        self.anchor=round(sum(crown)/len(crown)) if crown else w//2
        self.hand=fit(hand,round(w*self.touch.width),round(h*.50))
        self.rotations={}
        self.base=(round(size*.20)+(size-w)//2,round(size*.49)+size-h)
        self.canvas=(round(size*1.4),round(size*1.52))
        self.last_contact=None

    def palm(self, angle):
        if angle not in self.rotations:
            im=self.hand.rotate(angle,Image.Resampling.BICUBIC,expand=True)
            self.rotations[angle]=im,profile(im,False)
        return self.rotations[angle]

    def frame(self, p, displacement):
        w,h=self.child.size
        # A small resilient settlement. Keep the face and expression rigid.
        touch=self.touch
        sink=round(displacement*h*touch.sink*self.depth)
        bx,by=self.base
        bx+=round(p.slide*w*touch.sway)
        by+=sink
        image=Image.new("RGBA",self.canvas)
        if sink:
            seam=min(round(h*touch.seam),h-4-max(0,sink))
            image.alpha_composite(self.child,(bx,by),(0,0,w,seam))
            hem=max(seam+max(0,sink)+1,round(h*.61)) if touch.seam<.5 else h-3
            torso=self.child.crop((0,seam,w,hem)).resize((w,hem-seam-sink),Image.Resampling.BILINEAR)
            image.alpha_composite(torso,(bx,by+seam))
            image.alpha_composite(self.child,(bx,by+hem-sink),(0,hem,w,h))
        else:
            image.alpha_composite(self.child,(bx,by))
        self.last_contact=None
        if p.opacity<=0:
            return image
        overlap=max(2,round(h*(touch.depth+touch.pressure*p.press)))
        return self.contact(image,bx,by,self.outline,self.anchor+p.slide*w*touch.slide,
                            round(touch.angle+3*p.roll),overlap,p.opacity)

    def contact(self,image,bx,by,outline,anchor,angle,overlap,opacity):
        """Place this same hand against the supplied body's upper silhouette."""
        self.angle=angle
        hand,bottom=self.palm(angle)
        w=len(outline)
        hx=round(anchor-hand.width*self.touch.reach)
        hx=max(1-bx,min(hx,self.canvas[0]-hand.width-bx-1))
        gaps=[(outline[hx+i]-v,i) for i,v in enumerate(bottom)
              if v is not None and 0<=hx+i<w and outline[hx+i] is not None]
        if not gaps:
            return image
        limit,where=min(gaps)
        hy=limit+overlap
        self.last_contact=(bx+hx+where,by+outline[hx+where],overlap)
        self.hand_origin=(bx+hx,by+hy)
        self.child_origin=(bx,by)
        if opacity<1:
            hand=hand.copy()
            hand.putalpha(hand.getchannel("A").point(lambda v:round(v*opacity)))
        image.alpha_composite(hand,(bx+hx,by+hy))
        return image


# Crazy mode has its own timing and response curve. Normal contact is immutable.
DEFAULT_HZ = 10
MIN_HZ, MAX_HZ = 4, 15
RELEASE_TIME = .19
STEPS = 12


class Rush:
    """One fixed input mask. Cache one half wave, reused in both directions."""
    def __init__(self, rig):
        self.rig = rig
        self.mask = rig.child.getchannel("A").point(lambda a: 255 if a>=64 else 0)
        self.floor = rig.base[1]+self.mask.getbbox()[3]
        # Alpha 1 keeps the resting silhouette clickable on a layered HWND, even
        # when the moving crown has dropped below the stationary mouse.
        self.hit_layer = Image.new("RGBA",rig.canvas)
        self.hit_layer.paste((0,0,0,1),(*rig.base,rig.base[0]+self.mask.width,
                                       rig.base[1]+self.mask.height),self.mask)
        self.cache = {}
        self.pressure = 0.
        self.offset = 0.

    def contains(self, point):
        if point is None:return False
        x,y = (v-origin for v,origin in zip(point,self.rig.base))
        return 0<=x<self.mask.width and 0<=y<self.mask.height and bool(self.mask.getpixel((x,y)))

    def resume(self):
        # Re-enter a descending stroke at the visible compression, even mid-release.
        if self.pressure<=0:
            self.offset=0.
        else:
            self.offset=acos(1-2*min(1.,(self.pressure+.06)/1.06))/(2*pi)

    def render(self, amount, opacity=1.):
        rig = self.rig
        w,h = rig.child.size
        amount *= rig.depth
        width = round(w*(1+.16*amount))
        height = round(h*(1-.30*amount))
        # Keep both margins equal before placing the body, even at odd sizes.
        width=w+2*round((width-w)/2)
        bx = rig.base[0]+(w-width)//2
        # Taper the horizontal stretch to zero at the ankles. Leave both feet intact.
        feet=round(h*.16)
        dx=(width-w)//2
        cut=h-feet
        quad=(0,0,-dx,cut,w+dx,cut,w,0)
        upper=rig.child.crop((0,0,w,cut)).transform((width,height-feet),
                Image.Transform.QUAD,quad,Image.Resampling.BILINEAR)
        body=Image.new("RGBA",(width,height))
        body.paste(upper,(0,0))
        body.paste(rig.child.crop((0,cut,w,h)),(dx,height-feet))
        # A filtered transparent margin may round by one pixel. Anchor the real edge.
        bottom = body.getchannel("A").point(lambda a:255 if a>=64 else 0).getbbox()
        by = self.floor-(bottom[3] if bottom else height)
        image = self.hit_layer.copy()
        image.alpha_composite(body,(bx,by))
        # Transform the precomputed solid edge with the body, independent of the hit mask.
        edge = []
        for i in range(width):
            value = rig.outline[int((i+.5)*w/width)]
            edge.append(None if value is None else round(value*height/h))
        anchor = (rig.anchor+.5)*width/w-.5 + width*.018*amount
        depth = max(2,round(height*(rig.touch.depth+.022*amount)))
        angle = rig.touch.angle-round(3*amount)
        return rig.contact(image,bx,by,edge,anchor,angle,depth,opacity)

    def beat(self, elapsed, hz):
        phase = (elapsed*hz+self.offset)%1
        index = round(min(phase,1-phase)*2*STEPS)
        self.pressure = .53*(1-cos(pi*index/STEPS))-.06
        if index not in self.cache:
            image = self.render(self.pressure)
            self.cache[index] = image.convert("RGBa").tobytes("raw","BGRa")
        return self.cache[index]

    def release(self):
        self.initial = self.pressure
        self.cache.clear()

    def settle(self, elapsed):
        # A single damped overshoot, fading the hand once on the way out.
        t = elapsed/RELEASE_TIME
        self.pressure = self.initial*exp(-5*t/self.rig.bounce)*cos(2*pi*t)*(1-ease(t))
        return self.render(self.pressure,1-ease(t))
