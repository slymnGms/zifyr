"""Kapanış yazısı: aracın çizgisinden türeyen "Zifyr" harfleri ve belirme efekti. ciz(t, w) siyah üstüne RGB kare verir; t = yazı bölümünün başından saniye.
Harfler ve zamanlama 3d.html içindeki LOGO ile aynıdır; birini değiştiren ötekini de değiştirir."""
from PIL import Image, ImageDraw, ImageChops
EG=.2                                                                       # yüzgeç eğimi
H=[(0,[[(0,10),(8,10),(8,8.2),(2.5,1.6),(8,1.6),(7,0),(0,0),(0,1.8),(5.5,8.4),(1,8.4)]]),
(10.4,[[(0,0),(1.7,0),(1.7,6.2),(.9,7),(0,7)]]),
(14.4,[[(0,0),(0,8.6),(1.4,10),(7.4,10),(6.6,8.4),(1.7,8.4),(1.7,0)],[(2.6,4.2),(5.7,4.2),(6.5,5.8),(2.6,5.8)]]),
(23,[[(0,10),(2,10),(4.35,5.9),(6.7,10),(8.7,10),(5.2,4.1),(5.2,0),(3.5,0),(3.5,4.1)]]),
(33.6,[[(0,0),(0,10),(6.1,10),(7.5,8.6),(7.5,5),(6.1,3.6),(5,3.6),(7.5,0),(5.5,0),(2.9,3.6),(2.6,3.6),(2.6,5.2),(5.3,5.2),(5.8,5.7),(5.8,7.9),(5.3,8.4),(1.7,8.4),(1.7,0)]])]
NOKTA=(10.4,[(0,8.3),(1.7,8.3),(1.7,10),(.8,10),(0,9.2)])                    # i'nin noktası: kırmızı stop ışığı
EN,BOY=43.1,10; PAY=5                                                       # yazının boyu ve kenar payı (birim)
# Bozulma anları: [başlangıç, bitiş, [(alt, üst, kayma), ...], renk ayrılması]
BOZ=[(.30,.36,[(1.2,3.1,2.6),(6.8,8.0,-1.8)],.7),(.44,.50,[(4.0,6.1,-3.2),(8.6,10,1.6)],1.0),(.62,.66,[(2.4,4.4,1.9)],.55),(.98,1.02,[(5.4,7.2,-1.1)],.35)]
SUPUR=(.10,.56); NOKTA_T=.72
def sm(x): x=min(1,max(0,x)); return x*x*(3-2*x)
def ciz(t,w):
    S=3; k=w*S/(EN+2*PAY); W,Y=round(w*S),round((BOY+2*PAY)*k)
    P=lambda x0,p,dx=0: [((PAY+x0+x+(y-5)*EG+dx)*k,(PAY+10-y)*k) for x,y in p]
    def maske(dx=0):
        m=Image.new('L',(W,Y)); d=ImageDraw.Draw(m)
        for x0,ps in H:
            for p in ps: d.polygon(P(x0,p,dx),fill=255)
        return m
    uc=-3+(EN+6)*sm((t-SUPUR[0])/(SUPUR[1]-SUPUR[0])); sup=Image.new('L',(W,Y)); d=ImageDraw.Draw(sup)
    d.polygon(P(0,[(-20,16),(uc,16),(uc,-6),(-20,-6)]),fill=255)
    b=next((b for b in BOZ if b[0]<=t<b[1]),None); ay=b[3] if b else 0
    def kat(dx):
        m=ImageChops.multiply(maske(dx),sup)
        if b:
            o=m.copy()
            for a,u,kx in b[2]:
                y0,y1=round((PAY+10-u)*k),round((PAY+10-a)*k); m.paste(0,(0,y0,W,y1)); m.paste(o.crop((0,y0,W,y1)),(round(kx*k),y0))
        return m
    ak=kat(0); kr=kat(-ay) if ay else ak; g=.9 if .36<=t<.44 else 1             # bozulmadan sonra bir an kısılır
    im=Image.merge('RGB',[ImageChops.lighter(ak,kr) if ay else ak,ak,ak]).point(lambda v:round(v*g))
    d=ImageDraw.Draw(im)
    if SUPUR[0]<t<SUPUR[1]+.06: d.polygon(P(0,[(uc-.22,13),(uc+.22,13),(uc+.22,-3),(uc-.22,-3)]),fill=(255,255,255))   # süpüren ışık çizgisi
    n=0 if t<NOKTA_T else 1 if t<NOKTA_T+.05 else .15 if t<NOKTA_T+.1 else 1
    if n: d.polygon(P(*NOKTA),fill=(round(255*n),round(14*n),round(6*n)))
    return im.resize((round(w),round(Y/S)),Image.LANCZOS)
if __name__=='__main__':
    import sys
    if sys.argv[1]=='kare': ciz(float(sys.argv[2]),int(sys.argv[3])).save(sys.argv[4]); sys.exit()
    T=[.2,.32,.42,.46,.6,.64,.75,1.4]; K=[ciz(t,620) for t in T]; h=K[0].height; s=Image.new('RGB',(1240,h*4))
    for i,q in enumerate(K): s.paste(q,(i%2*620,i//2*h))
    s.save(sys.argv[1])
