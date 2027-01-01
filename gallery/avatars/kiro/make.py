"""Original 3D toy-style ghost for kiro: shaded from a blurred silhouette height field, bobbing animation. Outputs avatar-512.png and ghost.gif."""
import numpy as np, math
from PIL import Image, ImageDraw, ImageFilter
S=1024
def ghost_mask(t=0.0):
    im=Image.new("L",(S,S),0); d=ImageDraw.Draw(im)
    cx=S/2; w=300; top=190; bot=770
    d.ellipse([cx-w,top,cx+w,top+2*w],fill=255)
    d.rectangle([cx-w,top+w,cx+w,bot],fill=255)
    n=4; r=w/n
    for i in range(n):  # wavy hem, waves travel with t
        x=cx-w+r+i*2*r; off=14*math.sin(t*2*math.pi+i*1.3)
        d.ellipse([x-r,bot-r+off,x+r,bot+r+off],fill=255)
    # little arms
    for sgn in (-1,1):
        ax=cx+sgn*(w+20); ay=560+10*math.sin(t*2*math.pi+sgn); d.polygon([(cx+sgn*(w-40),ay-50),(ax+sgn*34,ay+70),(ax-sgn*20,ay+95),(cx+sgn*(w-40),ay+40)],fill=255); d.ellipse([ax+sgn*34-34,ay+70-34,ax+sgn*34+34,ay+70+34],fill=255)
    return im
def shade(mask):
    m=np.asarray(mask.filter(ImageFilter.GaussianBlur(3)),float)/255
    h=np.asarray(mask.filter(ImageFilter.GaussianBlur(30)),float)/255
    h=np.sqrt(np.clip(h,0,1))*260
    gy,gx=np.gradient(h); nz=np.ones_like(h)*14
    n=np.stack([-gx,-gy,nz],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
    L=np.array([-0.45,-0.6,0.66]); L/=np.linalg.norm(L)
    lam=np.clip(n@L,0,1)
    V=np.array([0,0,1.0]); H=L+V; H/=np.linalg.norm(H); spec=np.clip(n@H,0,1)**60
    rim=np.clip(1-n[...,2],0,1)**2
    base_a=np.array([196,170,255.]); base_b=np.array([112,64,255.])
    k=(1-lam)[...,None]
    col=base_a*(1-k)+base_b*k + spec[...,None]*150 + rim[...,None]*np.array([90,160,255.])*0.5
    return np.clip(col,0,255),m
def face(img,t):
    d=ImageDraw.Draw(img); cx=S/2
    blink=0.12 if (t%1.0)>0.92 else 1.0
    for sgn in (-1,1):
        ex=cx+sgn*100; ey=430
        hh=78*blink
        d.ellipse([ex-52,ey-hh,ex+52,ey+hh],fill=(30,18,70,255))
        if blink==1.0:
            d.ellipse([ex-24+8,ey-52,ex+4+8,ey-24],fill=(255,255,255,255)); d.ellipse([ex+14,ey+12,ex+30,ey+28],fill=(255,255,255,200))
        d.ellipse([ex-58+sgn*18,ey+90,ex+58+sgn*18,ey+140],fill=(255,110,170,150))
    d.arc([cx-46,470,cx+46,542],20,160,fill=(30,18,70,255),width=12)
def frame(t):
    mask=ghost_mask(t); col,m=shade(mask)
    rgba=np.dstack([col,m*255]).astype("uint8"); g=Image.fromarray(rgba,"RGBA"); face(g,t)
    bob=26*math.sin(t*2*math.pi)
    bg=Image.new("RGBA",(S,S),(222,236,255,255)); d=ImageDraw.Draw(bg)
    for y in range(S):
        a=y/S; d.line([(0,y),(S,y)],fill=(int(226-14*a),int(238-10*a),int(255-4*a),255))
    sh=Image.new("RGBA",(S,S),(0,0,0,0)); sc=1-0.08*math.sin(t*2*math.pi)
    ImageDraw.Draw(sh).ellipse([S/2-230*sc,850,S/2+230*sc,910],fill=(70,50,140,120)); bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    gsh=Image.new("RGBA",(S,S),(0,0,0,0)); gsh.paste(g,(0,int(-bob+10)),g); bg.alpha_composite(gsh)
    mk=Image.new("L",(S,S),0); ImageDraw.Draw(mk).rounded_rectangle([0,0,S-1,S-1],radius=230,fill=255)
    out=Image.new("RGBA",(S,S),(0,0,0,0)); out.paste(bg,(0,0),mk); return out
N=36
frames=[frame(i/N).resize((512,512),Image.LANCZOS) for i in range(N)]
frames[0].save("avatar-512.png")
# GIF: shared 255-color palette + transparent rounded corners
contact = Image.new("RGB", (512 * 6, 512), (255, 255, 255))
for i, idx in enumerate(range(0, N, max(1, N // 6))):
    contact.paste(frames[idx].convert("RGB"), (i * 512, 0))
pal_img = contact.convert("P", palette=Image.ADAPTIVE, colors=255)
palette = pal_img.getpalette()
palette = (palette + [0, 0, 0] * 256)[:255 * 3] + [0, 0, 0]
def to_gif_frame(f):
    p = f.convert("RGB").quantize(palette=pal_img, dither=Image.NONE)
    arr = np.array(p).copy()
    arr[np.array(f.getchannel("A")) < 128] = 255
    out = Image.fromarray(arr, "P")
    out.putpalette(palette)
    out.info["transparency"] = 255
    return out
bgc = [to_gif_frame(f) for f in frames]
bgc[0].save("ghost.gif", save_all=True, append_images=bgc[1:], duration=50, loop=0, transparency=255, disposal=2, optimize=False)
frames[0].resize((64,64),Image.LANCZOS).save("avatar-64.png")
