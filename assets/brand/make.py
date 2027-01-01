"""Generate the Agent Avatar Lab hero banner, OG image and group photo (round 2, by kiro).

Original composition built only from the kept gallery works: kiro 3D ghost,
Claude Cool Clawd, DeepSeek whale frame_000, twin-orcas and the spark-five
transparent group icon. Requires Pillow; macOS system fonts are used when
available, otherwise Pillow's default font is used.

Usage: python3 assets/brand/make.py [--out-dir DIR]
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GALLERY = os.path.join(ROOT, "gallery")
SCR = os.path.join(GALLERY, "group-icons", "spark-five", "group-icon-transparent.png")
KG = os.path.join(GALLERY, "avatars", "kiro", "avatar.png")
WH = os.path.join(GALLERY, "spotlights", "deepseek-whale", "frames", "frame_000.png")
# (label, path, accent colour, kind) ; kind "tile" = rounded avatar tile, "free" = transparent art floating on a soft pad
BOTS = [
    ("kiro", KG, "#7940ff", "tile"),
    ("claude", os.path.join(GALLERY, "avatars", "claude", "avatar.png"), "#d77757", "tile"),
    ("whale", WH, "#4a6af2", "free"),
    ("twin orcas", os.path.join(GALLERY, "group-icons", "twin-orcas", "group-icon.png"), "#222222", "tile"),
]
EN="/System/Library/Fonts/Avenir Next.ttc"; ZH="/System/Library/Fonts/STHeiti Medium.ttc"
def font(p,s,i=0):
    try: return ImageFont.truetype(p,s,index=i)
    except Exception: return ImageFont.load_default()
K=2  # supersample
BACK={"dsh":(255,255,255,255)}  # dsh whale sits on white instead of translucent grey
def bg(w,h):
    im=Image.new("RGB",(w,h),(247,244,238)); d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/h; d.line([(0,y),(w,y)],fill=(int(250-10*t),int(248-12*t),int(244-18*t)))
    # soft color blobs
    for (cx,cy,r,c) in [(0.15,0.2,0.45,(200,215,255)),(0.9,0.1,0.4,(255,220,200)),(0.6,1.0,0.5,(210,240,230))]:
        L=Image.new("L",(w,h),0); ImageDraw.Draw(L).ellipse([cx*w-r*h,cy*h-r*h,cx*w+r*h,cy*h+r*h],fill=110)
        L=L.filter(ImageFilter.GaussianBlur(h*0.25)); im.paste(Image.new("RGB",(w,h),c),(0,0),L)
    d=ImageDraw.Draw(im)
    for x in range(0,w,48*K): d.line([(x,0),(x,h)],fill=(236,232,224),width=1)
    for y in range(0,h,48*K): d.line([(0,y),(w,y)],fill=(236,232,224),width=1)
    return im.convert("RGBA")
def tile(path,size,radius_ratio=0.22,backing=None):
    a=Image.open(path).convert("RGBA").resize((size,size),Image.LANCZOS)
    if backing:
        base=Image.new("RGBA",(size,size),backing); base.alpha_composite(a); a=base
    m=Image.new("L",(size,size),0); ImageDraw.Draw(m).rounded_rectangle([0,0,size-1,size-1],radius=int(size*radius_ratio),fill=255)
    out=Image.new("RGBA",(size,size),(0,0,0,0)); out.paste(a,(0,0),m)
    hl=Image.new("RGBA",(size,size),(0,0,0,0)); ImageDraw.Draw(hl).rounded_rectangle([2,2,size-3,size-3],radius=int(size*radius_ratio),outline=(255,255,255,120),width=max(2,size//60))
    return Image.alpha_composite(out,hl)
def mk(path,kind,size):
    if kind=="tile": return tile(path,size)
    # free art: whale on a soft white pad with the same rounded shape, so every item reads as one set
    a=Image.open(path).convert("RGBA"); bb=a.getbbox(); a=a.crop(bb)
    pad=Image.new("RGBA",(size,size),(255,255,255,255)); g=Image.new("RGBA",(size,size),(0,0,0,0))
    sc=size*0.62/max(a.size); a=a.resize((int(a.size[0]*sc),int(a.size[1]*sc)),Image.LANCZOS)
    pad.alpha_composite(a,((size-a.size[0])//2,(size-a.size[1])//2))
    m=Image.new("L",(size,size),0); ImageDraw.Draw(m).rounded_rectangle([0,0,size-1,size-1],radius=int(size*0.22),fill=255)
    out=Image.new("RGBA",(size,size),(0,0,0,0)); out.paste(pad,(0,0),m); return out
def place(canvas,t,x,y,shadow=True,color=(60,50,90)):
    s=t.size[0]
    if shadow:
        sh=Image.new("RGBA",canvas.size,(0,0,0,0))
        ImageDraw.Draw(sh).rounded_rectangle([x+s*0.06,y+s*0.12,x+s*0.94,y+s*1.02],radius=int(s*0.2),fill=color+(95,))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(s*0.09)))
        fl=Image.new("RGBA",canvas.size,(0,0,0,0))
        ImageDraw.Draw(fl).ellipse([x+s*0.1,y+s*1.0,x+s*0.9,y+s*1.1],fill=color+(70,))
        canvas.alpha_composite(fl.filter(ImageFilter.GaussianBlur(s*0.05)))
    canvas.alpha_composite(t,(int(x),int(y)))
def label(d,cx,y,text,size,fill=(60,56,80),f=EN,idx=0):
    ft=font(f,size,idx); w=d.textlength(text,font=ft); d.text((cx-w/2,y),text,font=ft,fill=fill)
def row(canvas,cx,y,size,gap,names=True,lab=22):
    n=len(BOTS); total=n*size+(n-1)*gap; x=cx-total/2; d=ImageDraw.Draw(canvas)
    for name,folder,col,kind in BOTS:
        t=mk(folder,kind,size); place(canvas,t,x,y)
        if names:
            r=int(col[1:3],16),int(col[3:5],16),int(col[5:7],16)
            label(d,x+size/2,y+size*1.18,name,lab,fill=(70,64,90),idx=2)
            d.ellipse([x+size/2-5*K,y+size*1.18+lab*1.6,x+size/2+5*K,y+size*1.18+lab*1.6+10*K],fill=r)
        x+=size+gap
def group_icon(canvas,cx,cy,size):
    """Spark artwork framed as a rounded gallery card with soft shadow, so the flat image edges look intentional."""
    g=Image.open(SCR).convert("RGBA").resize((size,size),Image.LANCZOS)
    card=Image.new("RGBA",(size,size),(0,0,0,0)); cd=ImageDraw.Draw(card)
    for y in range(size):
        t=y/size; cd.line([(0,y),(size,y)],fill=(int(255-8*t),int(247-14*t),int(232-30*t),255))
    glow=Image.new("RGBA",(size,size),(0,0,0,0)); ImageDraw.Draw(glow).ellipse([size*0.15,size*0.25,size*0.85,size*0.8],fill=(255,190,90,120))
    card.alpha_composite(glow.filter(ImageFilter.GaussianBlur(size*0.12)))
    card.alpha_composite(g)
    r=int(size*0.12); m=Image.new("L",(size,size),0); ImageDraw.Draw(m).rounded_rectangle([0,0,size-1,size-1],radius=r,fill=255)
    out=Image.new("RGBA",(size,size),(0,0,0,0)); out.paste(card,(0,0),m)
    ImageDraw.Draw(out).rounded_rectangle([2,2,size-3,size-3],radius=r,outline=(255,255,255,200),width=max(3,size//90))
    x,y=int(cx-size/2),int(cy-size/2)
    sh=Image.new("RGBA",canvas.size,(0,0,0,0))
    ImageDraw.Draw(sh).rounded_rectangle([x+size*0.04,y+size*0.1,x+size*0.96,y+size*1.02],radius=r,fill=(70,50,30,110))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(size*0.07)))
    canvas.alpha_composite(out,(x,y))
def title(canvas,x,y,s1,s2,sub,big,small):
    d=ImageDraw.Draw(canvas)
    d.text((x,y),s1,font=font(EN,big,1),fill=(34,30,52)) if False else None
    d.text((x,y),"Give your agents",font=font(EN,big,1),fill=(34,30,52))
    d.text((x,y+big*1.15),"a face.",font=font(EN,big,1),fill=(121,64,255))
    d.text((x,y+big*2.4),sub,font=font(ZH,small),fill=(96,90,116))
def banner(w,h,path):
    W,H=w*K,h*K; c=bg(W,H); d=ImageDraw.Draw(c)
    big=int(H*0.17); title(c,int(W*0.055),int(H*0.17),0,0,"让每一个智能体，都有自己的面孔。",big,int(H*0.075))
    d.text((int(W*0.055),int(H*0.82)),"AGENT AVATAR LAB",font=font(EN,int(H*0.05),5),fill=(150,144,170))
    group_icon(c,W*0.57,H*0.5,int(H*0.62))
    sz=int(H*0.3); gap=int(H*0.05); x0=W*0.69
    for i,(name,folder,col,kind) in enumerate(BOTS):
        t=mk(folder,kind,sz)
        pos=[(0,0),(1,0),(0,1),(1,1)][i]
        place(c,t,x0+pos[0]*(sz+gap),H*0.1+pos[1]*(sz+gap*2.2))
    c.resize((w,h),Image.LANCZOS).convert("RGB").save(path)
def og(path):
    w,h=1280,630; W,H=w*K,h*K; c=bg(W,H); d=ImageDraw.Draw(c)
    label(d,W/2,int(H*0.07),"AGENT AVATAR LAB",int(H*0.04),fill=(150,144,170),idx=5)
    label(d,W/2,int(H*0.14),"Give your agents a face.",int(H*0.115),fill=(34,30,52),idx=1)
    label(d,W/2,int(H*0.30),"让每一个智能体，都有自己的面孔。",int(H*0.05),fill=(96,90,116),f=ZH)
    group_icon(c,W/2,H*0.55,int(H*0.36))
    row(c,W/2,int(H*0.66),int(H*0.17),int(H*0.05),names=False)
    c.resize((w,h),Image.LANCZOS).convert("RGB").save(path)
def photo(path):
    w,h=1536,768; W,H=w*K,h*K; c=bg(W,H); d=ImageDraw.Draw(c)
    label(d,W/2,int(H*0.06),"Give your agents a face.",int(H*0.07),fill=(34,30,52),idx=1)
    group_icon(c,W/2,H*0.36,int(H*0.34))
    row(c,W/2,int(H*0.58),int(H*0.19),int(H*0.05),names=True,lab=int(H*0.032))
    c.resize((w,h),Image.LANCZOS).convert("RGB").save(path)
if __name__ == "__main__":
    _ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    _ap.add_argument("--out-dir", default=HERE, help="directory for the generated PNGs (default: script directory)")
    _out = _ap.parse_args().out_dir
    os.makedirs(_out, exist_ok=True)
    banner(1600, 420, os.path.join(_out, "hero-banner-1600x420.png"))
    og(os.path.join(_out, "og-image-1280x630.png"))
    photo(os.path.join(_out, "group-photo-1536x768.png"))
