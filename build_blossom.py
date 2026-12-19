"""Generate the small text-free ornament for the portable header, outside of the app."""
from math import atan2, sin, cos, pi, sqrt
from pathlib import Path
from random import Random
from PIL import Image, ImageDraw, ImageFilter

S = 3


def draw():
    rand = Random(511)
    art = Image.new("RGBA", (265*S, 183*S))

    def layer(x, y, length, width, angle, leaf=False, bud=False, bend=0):
        w, h = length*S, width*S
        surface = Image.new("RGBA", (w+6, 4*h))
        pixel = surface.load()
        for i in range(1, w):
            t = i / w
            mid = 2*h + h*bend*sin(t*pi)
            size = sin(t*pi)**(.66 if leaf else .48)
            size *= (1.22-.6*t if leaf else .65+.68*t)
            if leaf:
                size += .038*sin(49*pi*t)
            for j in range(int(mid-size*h)+1, int(mid+size*h)):
                z = (j-mid) / h
                side = z / max(size, .001)
                a = abs(side)
                if leaf:
                    ridge = (t*10 - abs(z)*.94 - a**2*.44) % 1
                    shine = 18*sin(8*t+side*3) + 13*sin(ridge*2*pi)
                    shade = 35*(1-z) + shine + 24*abs(z) + rand.gauss(0, 7)
                    if a > .94:
                        color = (186, 142, 52)
                    else:
                        if abs(z) < .034*(1-t) or min(ridge,1-ridge) < .024*(1-a):
                            shade += 64
                        color = (59+shade, 69+shade, 8+shade*.57)
                else:
                    crease = sin(side*34 + 3*sin(4*t)) + .55*cos(55*side+t)
                    shine = 17*sin(2*t+z*4)+6*crease+rand.gauss(0, 3)
                    amb = 30*t + 8*sin(6*t) + 11*a
                    shade = min(1, t*2.8)
                    if bud:
                        shade *= .46
                        shine += 36*cos(side*pi)
                    color = (221+amb+shine*.5, 43+103*shade+amb+shine, 86+89*shade+amb+shine)
                    if a > .975:
                        color = (254, 209, 218)
                pixel[i,j] = tuple(max(0,min(255,int(v))) for v in color) + (255,)
        r = surface.rotate(-angle*180/pi, Image.Resampling.BICUBIC, expand=True)
        left = round(x*S+w/2*cos(angle)-r.width/2)
        top = round(y*S+w/2*sin(angle)-r.height/2)
        shadow = Image.new("RGBA", r.size, (64, 21, 5))
        shadow.putalpha(r.getchannel("A").filter(ImageFilter.GaussianBlur(8)).point(lambda x:x//3))
        art.alpha_composite(shadow,(left-4,top+8))
        art.alpha_composite(r,(left,top))

    layer(133,77,128,28,3.04,True,bend=.87)
    layer(125,78,108,24,-.82,True,bend=-.36)
    layer(143,77,147,29,.69,True,bend=-.55)
    layer(111,73,48,9,2.73,bud=True)
    for angle, size, w in ((.32,55,21),(2.68,57,22),(-1.91,64,27),(-.58,62,25),(1.23,58,23)):
        layer(134,76,size,w,angle,bend=.11)
    brush = ImageDraw.Draw(art)
    for i in range(33):
        a = rand.uniform(0, 2*pi)
        x, y = 134*S, 76*S
        d = rand.uniform(4,14)*S
        u,v = x+cos(a)*d,y+sin(a)*d
        brush.line((x,y,u,v),"#ed9c27",3)
        brush.ellipse((u-4,v-5,u+4,v+5),rand.choice(("#ffe484","#ffcf24","#fff3ad")))
    return art.resize((530,366), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    draw().save(Path(__file__).with_name("assets") / "agenda_blossom.png")
