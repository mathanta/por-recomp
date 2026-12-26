import struct,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lz import lz10
def images(path):
    d=lz10(open(path,'rb').read())
    _,n,tab=struct.unpack('>III',d[:12])
    for i in range(n):
        ih,ph=struct.unpack('>II',d[tab+8*i:tab+8*i+8])
        h,w,fmt,off=struct.unpack('>HHII',d[ih:ih+12])
        pal=None
        if ph:
            cnt,_,_,pf,po=struct.unpack('>HBBII',d[ph:ph+12]); pal=(pf,d[po:po+cnt*2])
        yield i,w,h,fmt,off,pal,d
