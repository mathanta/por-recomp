# Xbox-style pictures for the control guide's X, Y and Z, named for the texture loader.
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','assets'))
from tpl import images
from xx import xxh64
from PIL import Image, ImageDraw, ImageFont
import padart, os
STYLE=sys.argv[1]; OUT=os.path.join(os.environ['POR_OUT'],STYLE,''); os.makedirs(OUT,exist_ok=True)
F=padart.F
S=8
def text(d,cx,cy,t,size,fill,edge):
    d.text((cx,cy),t,font=ImageFont.truetype(F,size),fill=fill,anchor='mm',stroke_width=S//2+2,stroke_fill=edge)
def ball(w,h,letter,dark,light):
    W,H=w*S*2,h*S*2; im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
    r=min(W,H)//2-S; cx,cy=W//2,H//2
    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(15,10,10,255))
    for i in range(24):
        k=i/23; q=r*(0.9-0.55*k); o=r*0.18*k
        d.ellipse((cx-q-o,cy-q-o,cx+q-o,cy+q-o),fill=tuple(int(a+(b-a)*k) for a,b in zip(dark,light))+(255,))
    text(d,cx,cy,letter,int(r*1.15),(255,255,255),(20,15,15))
    return im.resize((w*S,h*S),Image.LANCZOS)
def bumper(w,h,label):
    W,H=w*S*2,h*S*2; im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
    box=(S*2,H*0.16,W-S*2,H*0.84)
    d.rounded_rectangle(box,radius=H*0.3,fill=(175,178,188,255),outline=(20,20,26,255),width=S*2)
    text(d,W//2,H//2,label,int(H*0.46),(255,255,255),(20,20,26))
    return im.resize((w*S,h*S),Image.LANCZOS)
art={4:lambda w,h:padart.face(STYLE,'X',w*S,h*S),5:lambda w,h:padart.face(STYLE,'Y',w*S,h*S),
     6:lambda w,h:padart.bumper(padart.NAMES[STYLE]['RB'],w*S,h*S,(0.04,0.16,0.96,0.84),STYLE=='keyboard')}
for i,w,h,fmt,off,pal,d in images(os.path.join(os.environ['POR_GAME'],'files','window','ctrlinfo.cms')):
    if i not in art: continue
    raw=d[off:off+((w+7)//8*8)*((h+3)//4*4)]
    name=f'tex1_{w}x{h}_{xxh64(raw):016x}_$_9.png'
    art[i](w,h).save(OUT+name); print(i,name)

# The guide laid out like an Xbox pad (translator.cpp moves the pieces): all four
# face buttons the same size, a smaller highlight ring, and the panel behind them
# repainted so its shadows match. Panel coordinates.
from disc import textures, decode
import numpy as np
from PIL import ImageFilter
CENTRE={'A':(96,88),'B':(120,66),'X':(72,66),'Y':(96,44)}
if STYLE=='nintendo': CENTRE={k:(x+padart.NINTENDO_DX,y) for k,(x,y) in CENTRE.items()}
for rel,i,name,raw,w,h,fmt,pal in textures(os.path.join(os.environ['POR_GAME'],'files')):
    if rel!='window/ctrlinfo.cms' or (i>3 and i!=7): continue
    if i==0:
        a=decode(raw,w,h,fmt,pal)[...,0].astype(np.float32)
        base=a.copy(); inner=a[8:104,3:150]
        flat=np.median(inner,axis=0)  # each column without its button shadows
        base[8:104,3:150]=flat[None,:]
        lift=float(np.percentile(inner,97)-np.median(inner))
        m=Image.new('L',(w*4,h*4),0); d=ImageDraw.Draw(m)
        for cx,cy in list(CENTRE.values())+[(16,96)]:
            r=12 if (cx,cy)!=(16,96) else 9
            d.ellipse(((cx-r)*4,(cy-r)*4,(cx+r)*4,(cy+r)*4),fill=255)
        d.rounded_rectangle((97*4,3*4,147*4,27*4),radius=40,fill=255)
        m=np.asarray(m.filter(ImageFilter.GaussianBlur(5)).resize((w*4,h*4)),np.float32)/255
        big=np.asarray(Image.fromarray(base.astype(np.uint8)).resize((w*4,h*4),Image.NEAREST),np.float32)
        out=(big+m*lift).clip(0,255).astype(np.uint8)
        Image.fromarray(np.dstack([out]*4),'RGBA').save(OUT+name+'.png')
    elif i==1:
        im=Image.new('RGBA',(w*S,h*S),(255,255,255,0)); d=ImageDraw.Draw(im); c,r=w*S//2,15*S
        im.save(OUT+name+'.png')
    elif i==2:
        im=Image.new('RGBA',(w*S,h*S),(0,0,0,0))  # A's canvas is bigger than the button: room for a ring
        im.alpha_composite(padart.face(STYLE,'A',24*S,24*S),((w-24)*S//2,(h-24)*S//2)); im.save(OUT+name+'.png')
        print('A canvas',w,h,name)
    elif i==7:  # Start: menu lines, options lines or plus
        padart.start(STYLE,w*S,h*S).save(OUT+name+'.png')
    else:
        padart.face(STYLE,'B',w*S,h*S).save(OUT+name+'.png')
    print(i,name)
