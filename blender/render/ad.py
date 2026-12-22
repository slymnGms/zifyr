"""Kapanış yazısı kareleri (siyahta "Zifyr" ve ince çizgi). python3 ad.py <genişlik> <çıktı klasörü>"""
import sys, os
from PIL import Image, ImageDraw, ImageFont
W=int(sys.argv[1]); H=round(W/2.39/2)*2; OUT=sys.argv[2]; S=4; T_AD=.05+117.05*.6
px=W*.0236*S; f=ImageFont.truetype('/System/Library/Fonts/SFNS.ttf',round(px))
try: f.set_variation_by_axes([{b'Width':100,b'Optical Size':28,b'GRAD':400,b'Weight':600}.get(a['name'],a['default']) for a in f.get_variation_axes()])
except OSError: pass
im=Image.new('RGB',(W*S,H*S)); d=ImageDraw.Draw(im); yz='Zifyr'; ar=.2*px; gen=sum(f.getlength(c) for c in yz)+ar*(len(yz)-1); x=(W*S-gen)/2; y=H*S/2-px*.3
for c in yz: d.text((x,y),c,font=f,fill=(233,233,236),anchor='ls'); x+=f.getlength(c)+ar
u=9*px; d.rectangle([(W*S-u)/2,y+px*.95,(W*S+u)/2,y+px*.95+S*W/1280],fill=(140,140,142)); im=im.resize((W,H),Image.LANCZOS)
def sm(x): x=min(1,max(0,x)); return x*x*(3-2*x)
os.makedirs(OUT,exist_ok=True)
import json; i0=json.load(open(os.path.join(os.environ.get('VERI','.'),'p_54.json')))['kare'][0]['i']
for i in range(i0,1728): im.point(lambda v,a=sm((i/24-T_AD-.2)/.5): round(v*a)).save(f'{OUT}/f_{i:04d}.png')
print('ad',i0,1727)
