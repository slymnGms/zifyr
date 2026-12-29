"""Sürüş uygulamasının çizim parçaları: ikonlar, START/STOP, küçük araç, sahne, pedallar. uret.py kullanır."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'blender/render'))
from logo import H as HARF, NOKTA as LNOKTA, EG
def logo(h,c,r='#ff3b2f'):
    f=lambda x0,p: 'M'+'L'.join(f'{x0+x+y*EG:.2f} {10-y:.2f}' for x,y in p)+'Z'
    d=''.join(f(x0,p) for x0,ps in HARF for p in ps)
    return f'<svg role="img" aria-label="Zifyr" viewBox="0 0 43.1 10" height="{h}" width="{h*4.31:.1f}" style="display:block"><path fill="{c}" fill-rule="evenodd" d="{d}"></path><path fill="{r}" d="{f(*LNOKTA)}"></path></svg>'
def padat(k,ad): return f'aria-label="{ad}" onPointerDown="{{{{ {k}.down }}}}" onPointerMove="{{{{ {k}.move }}}}" onPointerUp="{{{{ {k}.up }}}}" onPointerCancel="{{{{ {k}.up }}}}" onLostPointerCapture="{{{{ {k}.up }}}}"'
RED='#ff3b2f'; BAR='M0 0L38 27L92 37H250L304 27L342 0'
SIL='M257 18H418L547 88L658 150L664 190L662 400L622 440V728L645 770L661 790L662 1050L600 1102H74L14 1050V790L35 755L53 728V440L12 400V190L17 150L127 88Z'
KOSE={'sol':'M18 148L127 90M20 1062L74 1104','sag':'M547 90L657 148M600 1104L656 1062'}      # farın ve stop bandının uçları
CHEV=['M288 398L337 371L387 398','M281 444L337 414L394 444','M275 490L337 457L400 490','M269 537L337 501L406 537','M263 583L337 544L412 583']
H=lambda s:'{{ '+s+' }}'
def ik(d,w=24,ek=''): return f'<svg aria-hidden="true" width="{w}" height="{w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">{ek}<path d="{d}"></path></svg>'
NOKTA=f'<circle cx="18.5" cy="4.2" r="1.7" fill="{RED}" stroke="none"></circle>'
IK={'kamera':ik('M2.5 9L6.5 6H14M21.5 9V17L18.5 19H5.5L2.5 17V9M12 9.2L15.6 11.3V15.5L12 17.6L8.4 15.5V11.3Z',24,NOKTA),
'gosterge':ik('M2 9L5 13.5L9 15.5H15L19 13.5L22 9M12 15.5V8'),
'park':ik('M8 11H16L18 14V21H6V14ZM7.5 7.5L10 6H14L16.5 7.5M5 4.5L9 2H15L19 4.5'),
'arac':ik('M3 15L5 9L9 7H15L19 9L21 15L19 18H5ZM3 15L8 13.5H16L21 15'),
'isik':ik('M5 19L10 5M10.5 19L15.5 5M16 19L21 5'),
'sarj':ik('M13 2L6 13H11L10 22L18 10H12.5Z'),
'tani':ik('M7 3V21M17 3V21M4.5 5H9.5M14.5 5H19.5M4.5 19H9.5M14.5 19H19.5M7 12H9.5L11 9L13 15L14.5 12H17'),
'geri':ik('M15 4L7 12L15 20'),'goz':ik('M2 12C5 7 8.3 5 12 5S19 7 22 12C19 17 15.7 19 12 19S5 17 2 12ZM15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12'),'bul':ik('M12 21.5L5.5 12.5V7L9 3H15L18.5 7V12.5ZM12 6.5L14.8 9.3L12 12.1L9.2 9.3Z'),
'ortu':ik('M3 19L5 10Q12 4 19 10L21 19Q18 17 16 19Q14 17 12 19Q10 17 8 19Q6 17 3 19Z'),
'sure':ik('M12 4.5L19 8.5V16.5L12 20.5L5 16.5V8.5ZM12 8.5V12.5L15 14.5',16),
'gunes':ik('M12 7.5L16.5 12L12 16.5L7.5 12ZM12 2V4.5M12 19.5V22M2 12H4.5M19.5 12H22M5 5L6.7 6.7M17.3 17.3L19 19M19 5L17.3 6.7M6.7 17.3L5 19'),
'misafir':ik('M9 11.5L5.8 9.7V6.2L9 4.4L12.2 6.2V9.7ZM2.5 20V17L5 14.5H13L15.5 17V20M18.5 8V14M15.5 11H21.5'),
'uyari':ik('M12 3L22 20H2ZM12 10V14M12 17V17.2'),
# Düğmelerde yazı yerine geçen simgeler: far ve kapatma herkesin bildiği işaretlerdir; hepsinin adı aria-label ve title'dadır
'far':ik('M13 5C18 5 21.5 8 21.5 12S18 19 13 19C11 15 11 9 13 5ZM8.5 6.5L3 8.5M8 10.5L2.5 12.5M8 14.5L2.5 16.5M8.5 18.5L3 20.5'),
'turbo':ik('M12 2.5C15.5 5 16.5 10 15.5 15H8.5C7.5 10 8.5 5 12 2.5ZM8.2 10.5L4.5 14.5V18.5L8.5 15M15.8 10.5L19.5 14.5V18.5L15.5 15M10 18L12 22L14 18M12 8V10.5'),
'asistan':ik('M12 2.5L20 5.5V11C20 16 17 19.5 12 21.5C7 19.5 4 16 4 11V5.5ZM8.5 12L11 14.5L15.5 9.5'),
'kapat':ik('M12 3V11.5M7.2 6A8.3 8.3 0 1 0 16.8 6'),
'egim':ik('M8.5 3.5L17.5 6L13.5 20.5L4.5 18ZM19 11.5A9 9 0 0 1 17 18M2.5 12A9 9 0 0 1 4.5 6',20)}
KILIT=f'<svg aria-hidden="true" width="28" height="28" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"><path d="M4 9H16V15L14.5 17H5.5L4 15Z"></path><path d="{H("kilitYay")}"></path></svg>'
def ev(k,ic): return f'<sc-if value="{H(k)}">{ic}</sc-if>'
def seg(L,st,h=44):
    return f'<div role="group" style="{st}; display: grid; grid-template-columns: repeat({len(L)}, minmax(0, 1fr)); gap: 10px">'+''.join(f'<button aria-pressed="{H(k+".on")}" onClick="{H(k+".tap")}" style="height: {h}px; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 7px; font-size: 16px; line-height: 20px; color: {H(k+".c")}"><span>{ad}</span><span style="width: 100%; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>' for k,ad in L)+'</div>'
def anahtar(k,ad): return f'<button role="switch" aria-checked="{H(k+".on")}" aria-label="{ad}" onClick="{H(k+".tap")}" style="width: 56px; height: 44px; display: grid; place-items: center"><svg aria-hidden="true" width="50" height="26" viewBox="0 0 50 26"><path d="M8 1H49L42 25H1Z" fill="{H(k+".tr")}"></path><path d="M10 4H25L19 22H4Z" fill="{H(k+".kn")}" transform="translate({H(k+".x")} 0)" style="transition: transform .18s ease-out"></path></svg></button>'
def motor(b,st,buyuk=False):
    y=27 if buyuk else 16
    alt=f'<span style="font-size: 14px; line-height: 18px; color: #fff">{H("m.alt")}</span>' if buyuk else ''
    return f'<button class="koyu" data-basma="yok" aria-label="{H("m.etiket")}" onPointerDown="{H("m.down")}" onPointerUp="{H("m.up")}" onPointerLeave="{H("m.up")}" onPointerCancel="{H("m.up")}" onClick="{H("m.click")}" style="{st}; width: {b}px; height: {b}px; touch-action: none"><svg aria-hidden="true" width="{b}" height="{b}" viewBox="-100 -100 200 200" style="position: absolute; left: 0; top: 0; overflow: visible"><circle r="98" fill="#0c0e10"></circle><path d="{H("m.sonuk")}" stroke="#3a4049" stroke-width="5"></path><path d="{H("m.yanik")}" stroke="{RED}" stroke-width="5.5" style="filter: drop-shadow(0 0 7px rgb(255 59 47 / .75))"></path><g transform="scale({H("m.bas")})"><path d="M-33 -61H33L66 0L33 61H-33L-66 0Z" fill="#1b1f24"></path><path d="M-33 -61H33L0 0Z" fill="#343a42"></path><path d="M33 -61L66 0H0Z" fill="#282d34"></path><path d="M-33 -61L-66 0H0Z" fill="#23282e"></path><path d="M-54 0L-27 -50H27L54 0L27 50H-27Z" fill="{H("m.ic")}"></path></g></svg><span style="position: relative; display: flex; flex-direction: column; align-items: center; gap: 2px; pointer-events: none"><span style="font-size: {y}px; line-height: 1; font-weight: 600; letter-spacing: .06em; color: #fff">{H("m.yazi")}</span>{alt}</span></button>'
def dortlu(yol,en):
    """Yanan dörtlü: aracın dört köşesi amber yanıp söner (pi/dortlu.py yanik ile aynı hız). Az hareket seçiliyse sürekli yanar."""
    return ev('dort.v',f'<g stroke-width="{en}" stroke-linejoin="round"><path d="{yol}" stroke="#4a3212"></path><path d="{yol}" stroke="#ffa01f" style="animation: dortlu .66667s step-end infinite; filter: drop-shadow(0 0 {en}px rgb(255 160 31 / .9))"></path></g>')
def koseler(yol,en):
    """Dört köşe: dörtlü yanarken hepsi, dönüşte yalnız dönülen yan (pi/isik_ek.py Sinyal, saniyede 1,4 kez). yol: {'sol','sag'}"""
    y=lambda k: ev(f'dort.{k}',f'<g stroke-width="{en}" stroke-linejoin="round"><path d="{yol[k]}" stroke="#4a3212"></path><path d="{yol[k]}" stroke="#ffa01f" style="animation: sinyal .71429s step-end infinite; filter: drop-shadow(0 0 {en}px rgb(255 160 31 / .9))"></path></g>')
    return dortlu(yol['sol']+yol['sag'],en)+y('sol')+y('sag')
def mini(w,st,dugme=False):
    h=round(w*1.62); 
    sen=''.join(f'<path d="{H(f"sn.{i}.d")}" stroke="{H(f"sn.{i}.r")}" stroke-width="{H(f"sn.{i}.w")}" style="transition: stroke .16s ease-out, stroke-width .16s ease-out"></path>' for i in range(12))
    chev=''.join(f'<path d="{d}" stroke="{H(f"cv.{4-i}")}" stroke-width="17" style="transition: stroke .22s ease-out"></path>' for i,d in enumerate(CHEV))
    sv=f'<svg aria-hidden="true" width="{w}" height="{h}" viewBox="-70 -90 815 1320" fill="none" style="position: absolute; left: 0; top: 0; overflow: visible">'+f'<g class="koyu" opacity="{H("go.govde")}"><path d="{SIL}" fill="#24282d" stroke="#4a515a" stroke-width="8"></path><path d="M257 18H418L337 330Z" fill="#383e46"></path><path d="M127 88L257 18L337 330L180 336Z" fill="#2d3238"></path><path d="M547 88L418 18L337 330L494 336Z" fill="#1c2024"></path><path d="M180 698H494V1048H180Z" fill="#1c2024"></path><path d="M18 148L127 90L258 22H417L547 90L657 148" stroke="{H("mn.far")}" stroke-width="22"></path><path d="M73 890L82 1160M601 890L592 1160" stroke="{H("mn.fin")}" stroke-width="22"></path><path d="M20 1062L74 1104H600L656 1062" stroke="{H("mn.stop")}" stroke-width="20"></path>{chev}{koseler(KOSE,34)}</g>{sen}</svg>'
    sv=ev('go.neon','<canvas data-yuva="neonMini" aria-hidden="true" style="position: absolute; left: 0; top: 0; width: 100%; height: 100%; pointer-events: none"></canvas>')+sv      # Neon: aynı yerde, aynı ölçekte
    if not dugme: return f'<div role="img" aria-label="Park sensörleri ve ışıklar" style="{st}; width: {w}px; height: {h}px">{sv}</div>'
    b=lambda k,ad,t,fz: f'<button aria-pressed="{H(k+".on")}" aria-label="{ad} kamera" onClick="{H(k+".tap")}" style="position: absolute; left: -4px; {t}; width: {w+8}px; height: {h//2}px; display: flex; {fz}; justify-content: center; font-size: 13px; font-weight: 600; color: {H(k+".c")}"><span style="padding: 1px 7px; background: {H(k+".b")}">{ad}</span></button>'
    return f'<div role="group" aria-label="Kamera yönü" style="{st}; width: {w}px; height: {h}px">{sv}{b("kOn","Ön","top: 0","align-items: center")}{b("kArka","Arka","bottom: 0","align-items: center")}</div>'
def katman(src,op,fx=''): return f'<div style="position: absolute; inset: 0; mix-blend-mode: screen; opacity: {op}; transition: opacity .22s ease-out"><img src="{src}" alt="" draggable="false" style="display: block; width: 100%; height: 100%; animation: {fx}"></div>'
def seri(src,op): return f'<div style="position: absolute; inset: 0; overflow: hidden; mix-blend-mode: screen; opacity: {op}"><img src="{src}" alt="" draggable="false" style="position: absolute; width: 500%; height: 500%; max-width: none; left: {H("sx")}; top: {H("sy")}"></div>'
# ad, numaranın yeri, kartın kutusu (x, y, en, boy); 400 × 300 çizimde
KUTU=[('Ana kart',92,140,(163,116,45,57)),('Ön kart',92,47,(182,35,36,24)),('Arka kart',308,250,(175,239,41,15)),('Güç kartı',92,184,(163,175,30,14)),('Batarya',308,137,(209,101,26,72)),('Raspberry Pi 5',308,204,(178,190,41,29))]
def sahne(U,st,w):
    h=w*3/4; L=['far','beyaz','kirmizi','stop']
    s=f'<div class="sahne koyu" role="img" aria-label="{H("aracAd")}" style="position: absolute; {st}; width: {w}px; height: {h:.0f}px; transform: {H("sahneT")}; opacity: {H("sahneO")}; mix-blend-mode: screen; transition: {H("sahneG")}"><div style="position: absolute; inset: 0; isolation: isolate; background: #000; -webkit-mask-image: linear-gradient(90deg, transparent, #000 5%, #000 95%, transparent), linear-gradient(transparent, #000 9%, #000 80%, transparent); -webkit-mask-composite: source-in; mask-image: linear-gradient(90deg, transparent, #000 5%, #000 95%, transparent), linear-gradient(transparent, #000 9%, #000 80%, transparent); mask-composite: intersect">'
    s+=seri(U['s_govde'],'1')+''.join(seri(U['s_'+l],H('L.'+l)) for l in L)
    s+=f'<sc-if value="{H("duruk")}"><img src="{H("b.govde")}" alt="" draggable="false" style="position: absolute; inset: 0; width: 100%; height: 100%">'+''.join(katman(H('b.'+l),H('L.'+l),H('fx.'+l)) for l in L)+f'<svg aria-hidden="true" viewBox="0 0 400 300" fill="none" style="position: absolute; inset: 0; width: 100%; height: 100%">{koseler({"sol":H("dort.dSol"),"sag":H("dort.dSag")},4)}</svg></sc-if>'
    s+=f'<sc-if value="{H("ustte")}"><img src="{U["iskelet"]}" alt="" draggable="false" style="position: absolute; inset: 0; width: 100%; height: 100%; clip-path: {H("rontgen")}; transition: clip-path .7s cubic-bezier(.3,.7,.3,1)"></sc-if>'
    s+=f'<sc-if value="{H("ortuVar")}"><div style="position: absolute; inset: 0; overflow: hidden"><img src="{U["s_ortu"]}" alt="" draggable="false" style="position: absolute; width: 400%; height: 400%; max-width: none; left: {H("ox")}; top: {H("oy")}"></div><sc-if value="{H("ortuDuruk")}"><img src="{U["ortu"]}" alt="" draggable="false" style="position: absolute; inset: 0; width: 100%; height: 100%"></sc-if></sc-if></div>'
    ark=''.join(f'<path d="{H(f"pk.{i}.d")}" stroke="{H(f"pk.{i}.r")}" stroke-width="{H(f"pk.{i}.w")}" style="transition: stroke .16s ease-out, stroke-width .16s ease-out" opacity="{H(f"pk.{i}.o")}"></path>' for i in range(36))
    s+=f'<sc-if value="{H("e.park")}"><svg aria-hidden="true" viewBox="0 0 400 300" fill="none" style="position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible">{ark}</svg></sc-if>'
    s+=f'<sc-if value="{H("yolVar")}"><svg aria-hidden="true" viewBox="0 0 400 300" fill="none" style="position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible"><g stroke="#6a727d" stroke-width="4" stroke-dasharray="34 26" stroke-dashoffset="{H("yolO")}"><path d="M70 70L-24 300"></path><path d="M330 70L424 300"></path></g></svg></sc-if>'
    # Numaralar kartın üstünü örtmesin diye yanda; ince çizgi kartın çerçevesine gider, çerçevenin rengi kartın durumudur. KUTU: blender/v3/tools/tani_birlestir.py
    nk=''.join(f'<button aria-label="{ad}" onClick="{H(f"t{i}.tap")}" style="position: absolute; left: {x/4:.2f}%; top: {y/3:.2f}%; width: 44px; height: 44px; margin: -22px 0 0 -22px; display: grid; place-items: center; transform: scale({H("ters")})"><span style="width: 24px; height: 24px; display: grid; place-items: center; transform: skewX(-12deg); background: {H(f"t{i}.nb")}; color: #fff; font-size: 14px; font-weight: 600">{i+1}</span></button>' for i,(ad,x,y,_) in enumerate(KUTU))
    cer=''.join(f'<g stroke="{H(f"t{i}.cr")}" style="transition: stroke .22s ease-out"><path d="M{a+4} {b}H{a+g}V{b+u-4}L{a+g-4} {b+u}H{a}V{b+4}Z"></path><path d="M{x+(14 if x<200 else -14)} {y}H{a if x<200 else a+g}" opacity=".7"></path></g>' for i,(_,x,y,(a,b,g,u)) in enumerate(KUTU))
    s+=f'<sc-if value="{H("e.tani")}"><svg aria-hidden="true" viewBox="0 0 400 300" fill="none" stroke-width="1.1" stroke-linejoin="round" style="position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible">{cer}</svg><div style="position: absolute; inset: 0">{nk}</div></sc-if></div>'
    return s
def pedal(k,ad,w,h,st,dik):
    if dik: ic=f'<sc-if value="{H("td.v")}"><path d="M{w/2-7} -2l7 -7l7 7M{w/2-7} -10l7 -7l7 7" fill="none" stroke="{H("td.c")}" stroke-width="2.6"></path></sc-if><path d="M{w/2} 10V{h-10}" stroke="#2a2f36" stroke-width="4"></path><path d="{H("gazYol")}" stroke="{H("gazR")}" stroke-width="4"></path><path d="M{w/2-9} {h/2}H{w/2+9}" stroke="#5b636f" stroke-width="2"></path><path d="M-42 6L-28 0H28L42 6" transform="translate({w/2} {H("gazY")})" fill="none" stroke="{H("gazR")}" stroke-width="7" style="filter: drop-shadow(0 0 8px {H("gazP")})"></path>'
    else: ic=f'<path d="M4 {h/2}H{w-4}" stroke="#2a2f36" stroke-width="4"></path><path d="{H("dirYol")}" stroke="#fff" stroke-width="4"></path><path d="M{w/2} {h/2-9}V{h/2+9}" stroke="#5b636f" stroke-width="2"></path><path d="M6 -36L0 -22V22L6 36" transform="translate({H("dirX")} {h/2})" fill="none" stroke="#fff" stroke-width="7" style="filter: drop-shadow(0 0 8px rgb(210 225 255 / .6))"></path>'
    return f'<button data-basma="yok" {padat(k,ad)} style="position: absolute; {st}; width: {w}px; height: {h}px; touch-action: none; opacity: {H("pedO")}"><svg aria-hidden="true" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display: block; overflow: visible">{ic}</svg></button>'
def cubuk(w,dolu,renk,par,st=''): return f'<svg aria-hidden="true" width="{w}" height="{w*46/342:.0f}" viewBox="0 -4 342 46" style="display: block; overflow: visible; {st}"><path d="{BAR}" fill="none" stroke="#2a2f36" stroke-width="4"></path><path d="{BAR}" fill="none" stroke="{renk}" stroke-width="4" pathLength="100" stroke-dasharray="{dolu}" style="filter: drop-shadow(0 0 7px {par})"></path></svg>'
CSS='''.gir{animation:gir .26s cubic-bezier(.2,.8,.2,1)}
.iris{animation:iris .42s cubic-bezier(.2,.8,.2,1)}
@keyframes gir{from{opacity:0;transform:translateY(10px)}}
@keyframes iris{from{clip-path:polygon(50% 38%,58% 44%,58% 56%,50% 62%,42% 56%,42% 44%)}to{clip-path:polygon(50% -90%,190% -20%,190% 120%,50% 190%,-90% 120%,-90% -20%)}}
@keyframes dortlu{50%,100%{opacity:0}}
@keyframes sinyal{57%,100%{opacity:0}}
@keyframes nefes{50%{opacity:.15}}
@keyframes akis{0%,60%,100%{opacity:1}30%{opacity:.08}}
@keyframes hat{from{stroke-dasharray:0 50 0 100}}
.tema-gecis *{transition:none!important}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}'''
