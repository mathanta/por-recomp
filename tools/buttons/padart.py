# Button pictures for each controller family: a dark face, told apart by the mark on it.
from PIL import Image, ImageDraw, ImageFont
import os
F=os.environ.get('POR_FONT','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
STYLES=('xbox','ps','nintendo','keyboard')
DARK, EDGE, WHITE = (45,46,54,255), (15,10,10,255), (255,255,255,255)
XBOX={'A':(110,205,80),'B':(240,95,70),'X':(90,160,245),'Y':(250,205,60)}
N=384  # drawn big, then reduced to the size asked for
def disc():
    im=Image.new('RGBA',(N,N),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.ellipse((2,2,N-3,N-3),fill=EDGE); d.ellipse((18,18,N-19,N-19),fill=DARK)
    return im,d
def fit(im,w,h):
    s=min(w,h); out=Image.new('RGBA',(w,h),(0,0,0,0))
    out.alpha_composite(im.resize((s,s),Image.LANCZOS),((w-s)//2,(h-s)//2)); return out
def cap(text):
    """A key."""
    im=Image.new('RGBA',(N,N),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.rounded_rectangle((8,8,N-9,N-9),radius=N//6,fill=EDGE); d.rounded_rectangle((26,22,N-27,N-38),radius=N//8,fill=DARK)
    size=int(N*(0.54 if len(text)==1 else 0.25))
    d.text((N//2,N//2-8),text,font=ImageFont.truetype(F,size),fill=WHITE,anchor='mm')
    return im
def face(style,letter,w,h):
    """letter is the game's own button: A, B, X or Y."""
    if style=='keyboard': return fit(cap({'A':'SPACE','B':'\u232b'}.get(letter,letter)),w,h)
    im,d=disc(); c=N//2; a,t=N*0.2,N//13
    if style!='ps':
        d.text((c,c),letter,font=ImageFont.truetype(F,int(N*0.56)),anchor='mm',
               fill=XBOX[letter]+(255,) if style=='xbox' else WHITE)
    elif letter=='A':
        for s in (1,-1): d.line((c-a,c-a*s,c+a,c+a*s),fill=(130,170,255,255),width=t)
    elif letter=='B': d.ellipse((c-a*1.1,c-a*1.1,c+a*1.1,c+a*1.1),outline=(255,110,110,255),width=t)
    elif letter=='X': d.rectangle((c-a,c-a,c+a,c+a),outline=(240,150,210,255),width=t)
    else:
        p=[(c,c-a*1.3),(c+a*1.2,c+a*0.75),(c-a*1.2,c+a*0.75)]
        d.line(p+p[:2],fill=(80,220,180,255),width=t,joint='curve')
    return fit(im,w,h)
def start(style,w,h):
    if style=='keyboard': return fit(cap('\u21b5'),w,h)
    if style=='ps':  # Options: an upright pill on its own, colored like the face buttons
        im=Image.new('RGBA',(N,N),(0,0,0,0)); d=ImageDraw.Draw(im); c=N//2
        d.rounded_rectangle((c-N*0.22,2,c+N*0.22,N-3),radius=N*0.22,fill=EDGE)
        d.rounded_rectangle((c-N*0.22+18,20,c+N*0.22-18,N-21),radius=N*0.22-18,fill=DARK)
        return fit(im,w,h)
    im,d=disc(); c=N//2
    if style=='nintendo':  # plus
        L,T=N*0.27,N*0.075
        d.rounded_rectangle((c-L,c-T,c+L,c+T),radius=12,fill=WHITE)
        d.rounded_rectangle((c-T,c-L,c+T,c+L),radius=12,fill=WHITE)
    else:  # Menu: three lines
        for k in (-1,0,1): d.rounded_rectangle((c-N*0.24,c+k*N*0.17-N*0.045,c+N*0.24,c+k*N*0.17+N*0.045),radius=16,fill=WHITE)
    return fit(im,w,h)
NAMES={'xbox':{'RB':'RB','LT':'LT','RT':'RT','RS':'RS'},'ps':{'RB':'R1','LT':'L2','RT':'R2','RS':'RS'},
       'nintendo':{'RB':'R','LT':'ZL','RT':'ZR','RS':'RS'},'keyboard':{'RB':'E','LT':'Q','RT':'R','RS':'RS'}}

NINTENDO_DX=-12  # panel units the Nintendo cluster moves left; its shadows go with it
def bumper(label,w,h,box,key=False):
    """A shoulder button in the face buttons' colors. box: the pill within w x h, as fractions."""
    if key:
        out=Image.new('RGBA',(w,h),(0,0,0,0)); out.alpha_composite(cap(label).resize((h,h),Image.LANCZOS),((w-h)//2,0)); return out
    S=4; im=Image.new('RGBA',(w*S,h*S),(0,0,0,0)); d=ImageDraw.Draw(im)
    x0,y0,x1,y1=box[0]*w*S,box[1]*h*S,box[2]*w*S,box[3]*h*S
    d.rounded_rectangle((x0,y0,x1,y1),radius=(y1-y0)*0.45,fill=EDGE)
    e=(y1-y0)*0.07
    d.rounded_rectangle((x0+e,y0+e,x1-e,y1-e),radius=(y1-y0)*0.45-e,fill=DARK)
    d.text(((x0+x1)/2,(y0+y1)/2),label,font=ImageFont.truetype(F,int((y1-y0)*0.66)),fill=WHITE,anchor='mm')
    return im.resize((w,h),Image.LANCZOS)
