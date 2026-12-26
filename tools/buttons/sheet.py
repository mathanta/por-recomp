# The game's icon sheet (32x9 cells, HD copies from the texture pack, one per palette):
# GameCube buttons repainted as Xbox ones. The copies are the frames of the game's
# flash, the same art washed toward white, so each gets its own amount of wash.
import sys, glob, os
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import padart
import numpy as np
F='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
C, ROW = 96, 96   # HD cell, and the y of the buttons' row
def canvas(w): return Image.new('RGBA',(w*2,C*2),(0,0,0,0))
def done(im): return im.resize((im.width//2,C),Image.LANCZOS)
def text(d,x,y,t,size): d.text((x,y),t,font=ImageFont.truetype(F,size),fill=(255,255,255,255),anchor='mm',stroke_width=7,stroke_fill=(20,20,26,255))
def bumper(label):
    im=canvas(C*2); d=ImageDraw.Draw(im)
    d.rounded_rectangle((16,30,368,162),radius=56,fill=(175,178,188,255),outline=(20,20,26,255),width=8)
    text(d,192,96,label,92); return done(im)
STYLE=sys.argv[3]; NAME=padart.NAMES[STYLE]
def rs():
    im,d=padart.disc(); text(d,padart.N//2,padart.N//2,'RS',170); return im.resize((C,C),Image.LANCZOS)
def inset(art,size):  # round icons keep a margin inside their cell
    out=Image.new('RGBA',(C,C),(0,0,0,0)); out.alpha_composite(art.resize((size,size),Image.LANCZOS),((C-size)//2,(C-size)//2)); return out
# column, picture
ART=[(7,inset(padart.face(STYLE,'A',C,C),88)),(8,inset(padart.face(STYLE,'B',C,C),88)),(9,inset(rs(),88)),
     (10,inset(padart.face(STYLE,'Y',C,C),88)),(11,inset(padart.face(STYLE,'X',C,C),88)),(13,padart.bumper(NAME['LT'],C*2,C,(0.04,0.16,0.96,0.84),STYLE=='keyboard')),(15,padart.bumper(NAME['RT'],C*2,C,(0.04,0.16,0.96,0.84),STYLE=='keyboard')),
     (18,inset(padart.start(STYLE,C,C),82)),(19,padart.bumper(NAME['RB'],C*2,C,(0.04,0.16,0.96,0.84),STYLE=='keyboard'))]
src,out=sys.argv[1],sys.argv[2]; os.makedirs(out,exist_ok=True)
files=sorted(glob.glob(src+'/*.dds'))
load=lambda f: Image.open(f).convert('RGBA')
def a_cell(im): return np.asarray(im.crop((7*C,ROW,8*C,ROW+C)),np.float32)
cells=[a_cell(load(f)) for f in files]
base=min(cells,key=lambda c:c[...,:3][c[...,3]>128].mean())
for f,c in zip(files,cells):
    m=(base[...,3]>128)&(c[...,3]>128); b=base[...,:3][m]; v=c[...,:3][m]
    wash=float(np.clip(((v-b)*(255-b)).sum()/((255-b)**2).sum(),0,1))
    im=load(f)
    for col,art in ART:
        a=np.asarray(art,np.float32).copy(); a[...,:3]+=(255-a[...,:3])*wash
        cell=Image.new('RGBA',art.size,(0,0,0,0)); cell.alpha_composite(Image.fromarray(a.astype(np.uint8),'RGBA'))
        im.paste(cell,(col*C,ROW))
    im.save(out+'/'+os.path.basename(f)[:-4]+'.png',compress_level=4)
print(len(files),'sheets')
