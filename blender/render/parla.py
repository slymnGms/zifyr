"""LED parıltısı: parlak yerleri iki ölçekte bulandırıp ekler. parla.py <png>...  (HEDEF=<klasör> verilirse kaynak kareye dokunmaz)"""
import os,sys,numpy as np
from PIL import Image,ImageFilter
for f in sys.argv[1:]:
    a=np.asarray(Image.open(f).convert('RGB')).astype(np.float32)/255; w=a.shape[1]; h=np.clip((a.max(2)-.82)/.18,0,1)[...,None]*a
    H=Image.fromarray((h*255).astype(np.uint8)); b=sum(k*np.asarray(H.filter(ImageFilter.GaussianBlur(w*r))).astype(np.float32)/255 for r,k in((.004,.35),(.018,.4),(.05,.3)))
    Image.fromarray((np.clip(1-(1-a)*(1-np.clip(b,0,1)),0,1)*255).astype(np.uint8)).save(os.path.join(os.environ.get('HEDEF') or os.path.dirname(f),os.path.basename(f)),compress_level=1)
