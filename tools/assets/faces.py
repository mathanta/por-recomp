# Upscales the portraits with their eye and mouth frames as whole faces, so the pieces meet without seams.
# usage: faces.py <game folder> <play folder> <work folder>
import os,sys,glob,collections,itertools,hashlib,shutil
import numpy as np
from PIL import Image
from scipy import ndimage
from tpl import images
from xx import xxh64
import upscale
work=sys.argv[3]
OUT=os.path.join(sys.argv[2],'textures','faces','')
def colour(v,fmt):
    if fmt==0: a,i=v>>8,v&255; return (i,i,i,a)
    if fmt==1: return ((v>>11)*255//31,((v>>5)&63)*255//63,(v&31)*255//31,255)
    if v&0x8000: return (((v>>10)&31)*255//31,((v>>5)&31)*255//31,(v&31)*255//31,255)
    return (((v>>8)&15)*17,((v>>4)&15)*17,(v&15)*17,((v>>12)&7)*255//7)
def decode(d,off,w,h,pal):
    lut=np.zeros((256,4),np.uint8)
    for i in range(len(pal[1])//2): lut[i]=colour(int.from_bytes(pal[1][2*i:2*i+2],'big'),pal[0])
    bw,bh=(w+7)//8*8,(h+3)//4*4; raw=d[off:off+bw*bh]
    idx=np.frombuffer(raw,np.uint8).reshape(bh//4,bw//8,4,8).transpose(0,2,1,3).reshape(bh,bw)
    return lut[idx[:h,:w]],raw

LIMIT=int(os.environ.get('LIMIT',250))  # seam error; a piece that fits nowhere belongs to no slot

def scores(base,px,gain=False):
    """Seam error for every spot whose pixels are all blank in the portrait."""
    h,w=px.shape[:2]; H,W=base.shape[:2]
    op=base[...,3]>0; I=np.zeros((H+1,W+1),int); I[1:,1:]=op.cumsum(0).cumsum(1)
    free=(I[h:,w:]-I[:-h,w:]-I[h:,:-w]+I[:-h,:-w])==0
    out=np.full(free.shape,1e9)
    pad=np.pad(base.astype(np.int16),((1,1),(1,1),(0,0)))
    ys,xs=np.nonzero(free); ax=np.arange(w); ay=np.arange(h)
    total=np.zeros(len(ys)); n=np.zeros(len(ys),int)
    for edge,ry,cx in ((px[0],ys[:,None],xs[:,None]+1+ax),(px[-1],ys[:,None]+h+1,xs[:,None]+1+ax),
                       (px[:,0],ys[:,None]+1+ay,xs[:,None]),(px[:,-1],ys[:,None]+1+ay,xs[:,None]+w+1)):
        nb=pad[ry,cx]; m=(nb[...,3]>0)&(edge[None,:,3]>0)
        total+=(np.abs(nb[...,:3]-edge[None,:,:3].astype(np.int16)).sum(-1)*m).sum(1); n+=m.sum(1)
    good=n>=(w+h)//2
    out[ys[good],xs[good]]=total[good]/n[good]
    if gain:  # how much edge matches, and how well: a few lucky pixels must not win
        g=np.zeros(free.shape); g[ys[good],xs[good]]=n[good]*(LIMIT-total[good]/n[good]); return out,g
    return out

def main(files):
    queue,done=os.path.join(work,'faces-in'),os.path.join(work,'faces-out')
    os.makedirs(queue,exist_ok=True); os.makedirs(OUT,exist_ok=True)
    def up(rgb):  # first pass: note what needs upscaling; second pass: hand it back
        key=hashlib.sha1(rgb.tobytes()+str(rgb.shape).encode()).hexdigest()+'.png'
        if not collecting: return np.array(Image.open(os.path.join(done,key)).convert('RGB'))
        Image.fromarray(rgb,'RGB').save(os.path.join(queue,key))
        return np.repeat(np.repeat(rgb,4,0),4,1)
    def render(img):
        rgb=np.where(img[...,3:]>0,img[...,:3],0)
        a=up(np.repeat(img[...,3:],3,2)).mean(-1).astype(np.uint8)
        return np.dstack([up(rgb),a])
    for collecting in (True,False):
     stats=collections.Counter()
     if not collecting: upscale.folder(queue,done)
     for path in files:
        try:
            ims=[(w,h,off,pal,d) for i,w,h,f,off,pal,d in images(path) if f==9 and pal]
            big=[m for m in ims if m[0]>=128 and m[1]>=96]
            if not big: stats['no portrait']+=1; continue
            for ow,oh,ooff,opal,od in big[1:]:  # further portraits in the same file have no frames to join
                other,oraw=decode(od,ooff,ow,oh,opal)
                Image.fromarray(render(other),'RGBA').save(OUT+f"tex1_{ow}x{oh}_{xxh64(oraw):016x}_$_9.png")
            w,h,off,pal,d=big[0]; base,raw=decode(d,off,w,h,pal); bname=f"tex1_{w}x{h}_{xxh64(raw):016x}_$_9.png"
            lab,_=ndimage.label(base[...,3]==0)
            holes=[s for s in ndimage.find_objects(lab) if s[0].start>0 and s[1].start>0 and s[0].stop<h and s[1].stop<w
                   and s[0].stop-s[0].start>=16 and s[1].stop-s[1].start>=16]
            # A face file always holds six mouth frames, then three blink frames for each eye.
            # Side-on faces carry a spare eye that fits no slot (LIMIT leaves it out).
            # The masked thieves have no mouth frames, only two eyes.
            small=[]
            for pw,ph,poff,ppal,pd in ims[1:13]:
                if pw>48 or ph>48: continue
                px,praw=decode(pd,poff,pw,ph,ppal)
                small.append((f"tex1_{pw}x{ph}_{xxh64(praw):016x}_$_9.png",px))
            parts=[]; sets=[]; cands=[]
            for ch in ((small[:6],small[6:9],small[9:12]) if 'THIEF' not in path else (small[:3],small[3:6])):
                if not ch or len({px.shape for _,px in ch})>1: continue
                R=[scores(base,px,True) for _,px in ch]; S=sum(r[0] for r in R)/len(ch); G=sum(r[1] for r in R)/len(ch); top=[]
                for at in np.argsort(-G,axis=None)[:1500]:
                    y,x=(int(v) for v in np.unravel_index(at,S.shape))
                    if G[y,x]<=0 or len(top)==25: break
                    if S[y,x]>=LIMIT: continue
                    if all(abs(t[1]-x)>2 or abs(t[2]-y)>2 for t in top): top.append((float(S[y,x]),x,y,ch,float(G[y,x])))
                if top: cands.append(top)
                else: stats['unplaced']+=len(ch)
            def apart(a,b): return a[1]>=b[1]+b[3][0][1].shape[1] or b[1]>=a[1]+a[3][0][1].shape[1] or a[2]>=b[2]+b[3][0][1].shape[0] or b[2]>=a[2]+a[3][0][1].shape[0]
            best=[c for c in itertools.product(*[t+[None] for t in cands])]
            best=[[v for v in c if v] for c in best]
            best=[c for c in best if all(apart(a,b) for a,b in itertools.combinations(c,2))]
            best=max(best,key=lambda c:sum(v[4] for v in c),default=[])
            stats['unplaced']+=sum(len(t[0][3]) for t in cands)-sum(len(v[3]) for v in best)
            for err,x,y,ch,_ in best:
                parts+=[(n,px,x,y) for n,px in ch]; sets.append((ch,x,y,err))
            if not parts: stats['no holes']+=1; continue
            full=base.copy(); first={}
            for p in parts: first.setdefault((p[2],p[3],p[1].shape),p)
            for _,px,x,y in first.values(): full[y:y+px.shape[0],x:x+px.shape[1]]=px
            big_hd=render(full)
            out=big_hd.copy()
            blank=np.zeros((h,w),bool)
            for _,px,x,y in parts: blank[y:y+px.shape[0],x:x+px.shape[1]]=True
            slot=np.zeros((h*4,w*4),bool)  # 3 px smaller than the piece, or a hairline of background shows between them
            for _,px,x,y in parts: slot[y*4+3:(y+px.shape[0])*4-3,x*4+3:(x+px.shape[1])*4-3]=True
            out[...,3][slot&np.repeat(np.repeat(blank&(base[...,3]==0),4,0),4,1)]=0  # keep slots open: the game draws the current eyes and mouth
            for name,px,x,y in parts:
                c=full.copy(); ph,pw=px.shape[:2]; c[y:y+ph,x:x+pw]=px
                x0,y0=max(x-16,0),max(y-16,0); r=render(c[y0:y+ph+16,x0:x+pw+16])
                Image.fromarray(r[(y-y0)*4:(y-y0+ph)*4,(x-x0)*4:(x-x0+pw)*4],'RGBA').save(OUT+name)
            Image.fromarray(out,'RGBA').save(OUT+bname)
            stats['faces']+=1; stats['parts']+=len(parts)
        except Exception as e:
            stats['fail']+=1; print(path,repr(e)[:150])
    print(dict(stats))
main(sorted(glob.glob(os.path.join(sys.argv[1],'files','Face','*.cms'))))
shutil.rmtree(os.path.join(work,'faces-in')); shutil.rmtree(os.path.join(work,'faces-out'))
