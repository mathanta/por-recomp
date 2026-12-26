# Every TPL image on the disc (LZ10 or plain .cms/.tpl), decoded, with its loader name.
import sys, os, glob, struct
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lz import lz10
from xx import xxh64
import numpy as np
ROOT=os.path.join(os.environ['POR_GAME'],'files')  # the folder your disc was extracted to
TILE={0:(8,8,4),1:(8,4,8),2:(8,4,8),3:(4,4,16),4:(4,4,16),5:(4,4,16),6:(4,4,32),8:(8,8,4),9:(8,4,8),14:(8,8,4)}
def exp(v,bits): return v*255//((1<<bits)-1)
def rgb565(v): return np.stack([exp(v>>11,5),exp((v>>5)&63,6),exp(v&31,5),np.full(v.shape,255)],-1)
def rgb5a3(v):
    o=v&0x8000
    return np.stack([np.where(o,exp((v>>10)&31,5),exp((v>>8)&15,4)),np.where(o,exp((v>>5)&31,5),exp((v>>4)&15,4)),
                     np.where(o,exp(v&31,5),exp(v&15,4)),np.where(o,255,exp((v>>12)&7,3))],-1)
def blocks(a,W,H,bw,bh):  # a: (tiles, bh, bw, ...)
    a=a.reshape((H//bh,W//bw,bh,bw)+a.shape[3:])
    return a.swapaxes(1,2).reshape((H,W)+a.shape[4:])
def decode(raw,w,h,fmt,pal):
    bw,bh,bpp=TILE[fmt]; W,H=(w+bw-1)//bw*bw,(h+bh-1)//bh*bh; n=(W//bw)*(H//bh)
    b=np.frombuffer(raw,np.uint8)
    if fmt in (0,8):
        v=np.stack([b>>4,b&15],-1).reshape(n,bh,bw).astype(np.int32)
    elif fmt in (1,2,9): v=b.reshape(n,bh,bw).astype(np.int32)
    elif fmt in (3,4,5): v=np.frombuffer(raw,'>u2').reshape(n,bh,bw).astype(np.int32)
    if fmt==0: c=np.repeat((v*17)[...,None],4,-1)
    elif fmt==1: c=np.repeat(v[...,None],4,-1)
    elif fmt==2: c=np.stack([(v&15)*17]*3+[(v>>4)*17],-1)
    elif fmt==3: c=np.stack([v&255]*3+[v>>8],-1)
    elif fmt==4: c=rgb565(v)
    elif fmt==5: c=rgb5a3(v)
    elif fmt==6:
        t=b.reshape(n,64); c=np.stack([t[:,1:32:2],t[:,32::2],t[:,33::2],t[:,0:32:2]],-1).reshape(n,4,4,4)
    elif fmt in (8,9):
        p=np.frombuffer(pal[1],'>u2').astype(np.int32)
        lut=rgb565(p) if pal[0]==1 else rgb5a3(p) if pal[0]==2 else np.stack([p&255]*3+[p>>8],-1)
        lut=np.concatenate([lut,np.zeros((256,4),lut.dtype)])
        c=lut[v]
    elif fmt==14:
        s=b.reshape(n*4,8); c0=(s[:,0].astype(int)<<8)|s[:,1]; c1=(s[:,2].astype(int)<<8)|s[:,3]
        a,d=rgb565(c0),rgb565(c1); gt=(c0>c1)[:,None]
        p2=np.where(gt,(2*a+d)//3,(a+d)//2); p3=np.where(gt,(a+2*d)//3,(a+d)//2); p3[~gt[:,0],3]=0
        lut=np.stack([a,d,p2,p3],1)
        ix=np.stack([(s[:,4:]>>sh)&3 for sh in (6,4,2,0)],-1)  # (n*4,4,4)
        px=lut[np.arange(n*4)[:,None,None],ix].reshape(n,2,2,4,4,4)
        c=px.swapaxes(2,3).reshape(n,8,8,4)
    return blocks(c,W,H,bw,bh)[:h,:w].astype(np.uint8)
def textures():
    for path in glob.glob(ROOT+'/**/*.cms',recursive=True)+glob.glob(ROOT+'/**/*.tpl',recursive=True):
        rel=path[len(ROOT)+1:]
        try:
            d=open(path,'rb').read()
            if d[:1]==b'\x10': d=lz10(d)
            magic,n,tab=struct.unpack('>III',d[:12])
            if magic!=0x0020AF30: continue
            for i in range(n):
                ih,ph=struct.unpack('>II',d[tab+8*i:tab+8*i+8])
                h,w,fmt,off=struct.unpack('>HHII',d[ih:ih+12])
                if fmt not in TILE or not 0<w<=1024 or not 0<h<=1024: continue
                pal=None
                if ph:
                    cnt,_,_,pf,po=struct.unpack('>HBBII',d[ph:ph+12]); pal=(pf,d[po:po+cnt*2])
                if fmt in (8,9) and not pal: continue
                bw,bh,bpp=TILE[fmt]; size=((w+bw-1)//bw)*((h+bh-1)//bh)*bw*bh*bpp//8
                raw=d[off:off+size]
                if len(raw)<size: continue
                tail='$_' if fmt in (8,9) else ''
                yield rel,i,f'tex1_{w}x{h}_{xxh64(raw):016x}_{tail}{fmt}',raw,w,h,fmt,pal
        except Exception as e:
            print('skip',rel,repr(e)[:80],file=sys.stderr)
