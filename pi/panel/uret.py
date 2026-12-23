#!/usr/bin/env python3
"""Sürüş uygulamasının sayfalarını üretir: python3 pi/panel/uret.py

Tek uygulama, iki sayfa: pi/static/index.html (araçtaki gerçek panel, WebSocket) ve surus.html (tarayıcıda deneme, test alanı).
Ekranların çizimi burada, davranışı pi/static/surus.js içinde. Üretilen iki sayfa elle düzenlenmez.
Ölçü: dikey 390 × 844, yatay 844 × 390 birim. surus.js görünen alana göre ölçekler; "taban" sınıfı alt kenara,
"ust" sınıfı üst kenara bağlıdır, araç sahnesi arada kalan yere göre küçülür. Böylece adres çubuğu açıkken de her şey sığar."""
from parca import *
KOK_DIZIN = Path(__file__).resolve().parents[2]
GRI = 'color: #a0a7b1'
PAH = 'clip-path: polygon(12px 0, 100% 0, calc(100% - 12px) 100%, 0 100%)'
gorun = lambda k, ic: f'<sc-if value="{H(k)}">{ic}</sc-if>'
taban = lambda ic, ek='': f'<div class="kat" style="transform: translateY({H("K")}px); {ek}">{ic}</div>'
ustkat = lambda ic: f'<div class="kat" style="transform-origin: 195px 52px; transform: {H("ustT")}">{ic}</div>'

def segI(k, ad, ic): return f'<button aria-label="{ad}" aria-pressed="{H(k+".on")}" onClick="{H(k+".tap")}" style="width: 52px; height: 44px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; color: {H(k+".c")}">{IK[ic]}<span style="width: 24px; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>'
SEG = f'<div role="group" aria-label="Sürüş görünümü" style="display: flex; gap: 2px">{segI("sG","Gösterge","gosterge")}{segI("sK","Kamera","kamera")}{segI("sP","Park","park")}</div>'
GERI = f'<button aria-label="Araç sayfasına dön" onClick="{H("gAna")}" style="width: 44px; height: 44px; display: grid; place-items: center">{IK["geri"]}</button>'
VITES = f'<div role="img" aria-label="Vites {H("vites")}" style="display: flex; gap: 24px; font-size: 16px; line-height: 20px; font-weight: 600"><span style="color: {H("vR")}">R</span><span style="color: {H("vN")}">N</span><span style="color: {H("vD")}">D</span></div>'
MODLAR = [('m0', H('mod.0')), ('m1', H('mod.1')), ('m2', H('mod.2'))]

def kamera(kutu, pip, demo):
    """Kamera alanı. Deneme sayfasında canlı test alanı (tek tuval, küçük ekran da onun içinde çizilir); araçta MJPEG görüntüsü."""
    ck = f'<svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" fill="none" style="position: absolute; inset: 0; width: 100%; height: 100%; opacity: {H("izG")}"><path d="{H("izY")}" stroke="{H("izR")}" stroke-width="4" vector-effect="non-scaling-stroke"></path><path d="{H("izO")}" stroke="#fff" stroke-width="3" opacity=".8" vector-effect="non-scaling-stroke"></path><path d="{H("izU")}" stroke="#fff" stroke-width="2.5" opacity=".45" vector-effect="non-scaling-stroke"></path></svg>'
    im = 'position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover'
    ic = '<div data-yuva="alan" style="position: absolute; inset: 0"></div>' if demo else gorun('yayin', f'<img src="{H("yayin")}" alt="{H("kamAd")}" draggable="false" onError="{H("yayinHata")}" style="{im}">')
    bek = gorun('kamBekle', f'<div role="status" style="position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; background: #0a0b0d; font-size: 15px; line-height: 20px; color: #c9ced6"><span>{H("kamYazi")}</span>' + gorun('kamOran', f'<svg aria-hidden="true" width="150" height="20" viewBox="0 -4 342 46" style="overflow: visible"><path d="{BAR}" fill="none" stroke="#2a2f36" stroke-width="7"></path><path d="{BAR}" fill="none" stroke="#fff" stroke-width="7" pathLength="100" stroke-dasharray="{H("kamOran")} 100"></path></svg>') + gorun('kamTekrar', f'<button onClick="{H("kamTekrar")}" style="height: 44px; padding: 0 26px; background: #20242a; color: #fff; font-size: 15px; font-weight: 600; {PAH}">Yeniden dene</button>') + '</div>')
    kar = 'linear-gradient(rgb(6 7 8 / .8), transparent 26%, transparent 60%, rgb(6 7 8 / .96))'
    pi = gorun('pipVar', f'<button aria-label="{H("pipAd")}" onClick="{H("pipTap")}" style="position: absolute; {pip}; overflow: hidden; box-shadow: 0 0 0 1.5px rgb(255 255 255 / .34), 0 8px 24px rgb(4 6 10 / .6)">' + ('<span data-yuva="pip" style="position: absolute; inset: 0"></span>' if demo else f'<img src="{H("yayin2")}" alt="" draggable="false" style="{im}">') + '</button>')
    return f'<div class="iris" style="position: absolute; {kutu}; overflow: hidden; background: #0a0b0d">{ic}<div style="position: absolute; inset: 0; background: {kar}; pointer-events: none"></div>{gorun("izVar", ck)}{bek}{pi}</div>'

def dugmeler(ara=10, h=64): return ''.join(tus(k, ad, h, ara) for k, ad in (('far','Far'),('isik','Işıklar'),('turbo','Turbo'),('asistan','Asistan')))
def anaDugme(k, ad, ic, basili=True): return f'<button {f"""aria-pressed="{H(k+".on")}" """ if basili else ""}onClick="{H(k+".tap" if basili else k)}" style="height: 68px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; color: {H(k+".c") if basili else "#d5d9df"}">{ic}<span style="font-size: 14px; line-height: 16px">{ad}</span></button>'
def baslik(ad, sag=''): return f'<div style="position: absolute; left: 24px; right: 20px; top: 352px; height: 44px; display: flex; align-items: center; justify-content: space-between"><h1 style="margin: 0; font-size: 28px; line-height: 34px; font-weight: 600">{ad}</h1>{sag}</div>'
def satir(ad, alt, sag): return f'<div style="height: 62px; display: flex; align-items: center; gap: 12px; border-top: 1px solid #22262c"><span style="flex: 1; font-size: 17px; line-height: 22px">{ad}<span style="display: block; font-size: 14px; line-height: 18px; {GRI}">{alt}</span></span>{sag}</div>'
YAKIN = f'<b style="font-weight: 400; color: {H("yakinC")}">{H("yakin")}</b>'

def icerik(demo, T):
    """Araç, Işıklar, Şarj, Tanılama ve örtülü ekranın içeriği: dikeyde alta bağlı, yatayda sağ sütunda aynen kullanılır."""
    kart = 'position: relative; height: 172px; overflow: hidden; background: #14171b; text-align: left; clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px)'
    onizleme = f'<img src="{T}gorsel/cam_on.webp" alt="" draggable="false" style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: .85">'
    onizleme = onizleme if demo else gorun('kartYayin', f'<img src="{H("kartYayin")}" alt="" draggable="false" style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: .85">') + gorun('kartYok', f'<span style="position: absolute; left: 14px; top: 18px; font-size: 14px; line-height: 18px; color: #b4bac3">Kamera takılı değil</span>')
    o = {}
    o['ortulu'] = f'<div class="gir" style="position: absolute; left: 24px; right: 24px; top: 480px; display: flex; justify-content: center; align-items: baseline; gap: 12px; font-size: 16px; {GRI}"><b style="font-size: 26px; font-weight: 600; color: #eef1f5">{H("pct")}</b><span>{H("volt")}</span><span>{H("garaj")}</span></div>' + motor(196, 'position: absolute; left: 97px; top: 560px; display: grid; place-items: center', True) + gorun('ipucu', f'<p style="position: absolute; left: 24px; right: 24px; top: 778px; margin: 0; text-align: center; text-wrap: balance; font-size: 14px; line-height: 20px; {GRI}">{H("ipucu")}</p>')
    o['ana'] = f'<div class="gir"><div style="position: absolute; left: 24px; right: 24px; top: 372px; display: flex; align-items: baseline; gap: 12px"><b style="font-size: 44px; line-height: 44px; font-weight: 400">{H("pct")}</b><span style="font-size: 16px; {GRI}">{H("volt")}</span><span style="margin-left: auto; font-size: 16px; color: #d5d9df">{H("hazir")}</span></div>{cubuk(342, H("pilDolu"), "#fff", "rgb(205 222 255 / .5)", "position: absolute; left: 24px; top: 426px")}<div style="position: absolute; left: 14px; right: 14px; top: 480px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr))">{anaDugme("kq","Kilit",KILIT)}{anaDugme("far","Far",IK["isik"])}{anaDugme("bul","Aracı bul",IK["bul"],False)}{anaDugme("ortBas","Kapat",IK["ortu"],False)}</div><div style="position: absolute; left: 20px; right: 20px; top: 562px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px"><button onClick="{H("gKamera")}" style="{kart}">{onizleme}<span style="position: absolute; inset: 0; background: linear-gradient(transparent 35%, rgb(10 11 13 / .92))"></span><span style="position: absolute; left: 14px; right: 14px; bottom: 12px; display: flex; align-items: center; gap: 10px; font-size: 17px; font-weight: 600">{IK["kamera"]}{"Test alanı" if demo else "Kamera"}</span></button><button onClick="{H("gPark")}" style="{kart}">{mini(56,"position: absolute; right: 18px; top: 26px")}<span style="position: absolute; left: 14px; top: 18px; font-size: 14px; line-height: 18px; color: #b4bac3">Önde<b style="display: block; font-size: 24px; line-height: 28px; font-weight: 600; color: #fff">{H("onde")}</b></span><span style="position: absolute; left: 14px; bottom: 12px; display: flex; align-items: center; gap: 10px; font-size: 17px; font-weight: 600">{IK["park"]}Park</span></button></div></div>'
    o['isik'] = f'<div class="gir">{baslik("Işıklar",anahtar("isik","Bütün ışıklar"))}{seg([("f0","Oto"),("f1","Sabit"),("f2","Nefes"),("f3","Akış")],"position: absolute; left: 24px; right: 24px; top: 402px")}<div style="position: absolute; left: 24px; right: 20px; top: 462px">{satir("Far","Kapalıyken %35 gündüz farı",anahtar("far","Far"))}{satir("Beyaz çizgiler","Kaput okları ve yan solungaçlar",anahtar("zb","Beyaz çizgiler"))}{satir("Kırmızı çizgiler","Yüzgeçler ve marşpiyel",anahtar("zk","Kırmızı çizgiler"))}</div><label style="position: absolute; left: 24px; right: 24px; top: 660px; display: block; font-size: 16px; line-height: 22px"><span style="display: flex; justify-content: space-between">Parlaklık<b style="font-weight: 600">%{H("parlak")}</b></span><input type="range" min="0" max="100" value="{H("parlak")}" onInput="{H("parlakDeg")}" style="width: 100%; height: 44px; margin: 0; accent-color: {RED}"></label></div>'
    huc = lambda n: f'<div style="flex: 1; height: 58px; padding: 9px 14px; box-sizing: border-box; background: #14171b; transform: skewX(-10deg)"><span style="display: block; transform: skewX(10deg); font-size: 14px; line-height: 18px; {GRI}">Hücre {n+1}<b style="display: block; font-size: 18px; line-height: 22px; font-weight: 600; color: #eef1f5">{H(f"huc.{n}")}</b></span></div>'
    o['sarj'] = f'<div class="gir">{baslik("Şarj",f"""<span style="font-size: 16px; {GRI}">{H("volt")}</span>""")}<div style="position: absolute; left: 24px; right: 24px; top: 404px; display: flex; align-items: center; gap: 14px"><b style="font-size: 76px; line-height: 70px; font-weight: 300; letter-spacing: -.02em">{H("pct")}</b><span style="font-size: 15px; line-height: 20px; color: #c9ced6; white-space: pre-line">{H("sarjAlt")}</span></div><div style="animation: {H("sarjFx")}">{cubuk(342,H("pilDolu"),RED,"rgb(255 59 47 / .7)","position: absolute; left: 24px; top: 482px")}</div><div style="position: absolute; left: 30px; right: 30px; top: 544px; display: flex; gap: 8px">{huc(0)}{huc(1)}{huc(2)}</div>' + gorun('sarjVar', f'<span style="position: absolute; left: 24px; top: 626px; font-size: 15px; line-height: 44px; {GRI}">Sınır</span>{seg([("l0",H("sin.0")),("l1",H("sin.1")),("l2",H("sin.2"))],"position: absolute; left: 88px; right: 24px; top: 626px")}') + gorun('sarjDug', f'<button onClick="{H("sarjTap")}" style="position: absolute; left: 24px; right: 24px; top: 686px; height: 52px; background: {H("sarjZ")}; color: #fff; font-size: 17px; font-weight: 600; {PAH}">{H("sarjBtn")}</button>') + '</div>'
    # Tanılama: üç sekme (kartlar, sensörler, arızalar) ve karta dokununca o karttaki cihazlar. Metinler surus-tani.js'ten gelir.
    kay = lambda k, ic: gorun(k, f'<div class="kay" style="position: absolute; left: 12px; right: 12px; top: 436px; height: 312px"><div style="padding: 0 12px">{ic}</div></div>')
    iki = lambda p, ad: f'<span style="flex: 1; min-width: 0; font-size: 16px; line-height: 20px">{ad}' + gorun(p + '.alt', f'<span style="display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; line-height: 18px; color: {H(p + ".ac")}">{H(p + ".alt")}</span>') + f'</span><span style="flex: none; font-size: 16px; font-weight: 600; color: {H(p + ".dc")}">{H(p + ".de")}</span>'
    sr = 'display: flex; align-items: center; gap: 12px; width: 100%; box-sizing: border-box; text-align: left; border-top: 1px solid #22262c'
    pr = lambda i: f'<button onClick="{H(f"t{i}.tap")}" style="{sr}; height: 46px"><span style="width: 24px; height: 24px; flex: none; display: grid; place-items: center; transform: skewX(-12deg); background: {H(f"t{i}.nr")}; font-size: 14px; font-weight: 600">{i+1}</span>{iki(f"t{i}", H(f"t{i}.ad"))}<svg aria-hidden="true" width="8" height="14" viewBox="0 0 8 14" fill="none" stroke="#7d8590" stroke-width="1.7" style="flex: none"><path d="M1 1L7 7L1 13"></path></svg></button>'
    ds = lambda p: gorun(p, f'<div style="{sr}; min-height: 46px; padding: 4px 0">{iki(p, H(p + ".ad"))}</div>')
    ph = lambda ad, i: f'<h2 style="margin: 0; font-size: 14px; line-height: 18px; font-weight: 400; {GRI}">{ad}</h2><div style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin: 6px 0 14px">' + ''.join(f'<div style="font-size: 13px; line-height: 17px; {GRI}">{H(f"ps.{n}.ad")}<b style="display: block; font-size: 16px; line-height: 20px; font-weight: 600; color: {H(f"ps.{n}.c")}">{H(f"ps.{n}.de")}</b></div>' for n in range(i, i + 4)) + '</div>'
    kd = lambda i: gorun(f'kz.{i}', f'<div style="{sr}; align-items: flex-start; padding: 9px 0"><code style="flex: none; width: 50px; font: 14px/20px ui-monospace, Menlo, monospace; color: {H(f"kz.{i}.ac")}">{H(f"kz.{i}.kod")}</code><span style="flex: 1; min-width: 0; font-size: 16px; line-height: 20px">{H(f"kz.{i}.yazi")}<span style="display: block; font-size: 14px; line-height: 18px; color: {H(f"kz.{i}.ac")}">{H(f"kz.{i}.alt")}</span></span></div>')
    dgm = lambda k, ad: f'<button onClick="{H(k)}" style="width: 100%; height: 48px; margin: 4px 0 10px; background: #20242a; color: #fff; font-size: 16px; font-weight: 600; {PAH}">{ad}</button>'
    ayr = '' if demo else '<a href="ayrintili" style="display: flex; align-items: center; height: 46px; border-top: 1px solid #22262c; font-size: 16px; color: #d5d9df; text-underline-offset: .2em">Ayrıntılı panel</a>'
    sk = lambda k, ad: f'<button aria-pressed="{H(k+".on")}" onClick="{H(k+".tap")}" style="height: 44px; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 6px; font-size: 15px; line-height: 20px; color: {H(k+".c")}"><span>{ad}</span><span style="width: 100%; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>'
    ust = 'position: absolute; left: 24px; right: 24px; top: 386px; height: 44px; display: flex; align-items: center'
    h1 = 'margin: 0; font-size: 26px; line-height: 34px; font-weight: 600'
    o['tani'] = (f'<div style="position: absolute; left: -400px; right: -400px; top: 384px; height: 900px; background: {H("taniZ")}"></div><div class="gir">'
        + gorun('tn.liste', f'<div style="{ust}; justify-content: space-between"><h1 style="{h1}">Tanılama</h1><div role="group" aria-label="Tanılama bölümü" style="display: flex; gap: 14px">{sk("b0","Kartlar")}{sk("b1","Sensörler")}{sk("b2",H("b2.ad"))}</div></div>')
        + gorun('tn.detay', f'<div style="{ust}"><button aria-label="Kart listesine dön" onClick="{H("tn.geri")}" style="width: 44px; height: 44px; margin-left: -12px; display: grid; place-items: center">{IK["geri"]}</button><h1 style="flex: 1; {h1}">{H("dt.ad")}</h1><span style="font-size: 16px; font-weight: 600; color: {H("dt.dc")}">{H("dt.de")}</span></div>')
        + kay('tn.kart', ''.join(map(pr, range(6))) + f'<div style="{sr}; height: 36px; font-size: 14px; {GRI}"><span style="flex: none; color: #eef1f5">CAN hattı</span><span style="flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: {H("tn.can.ac")}">{H("tn.can.alt")}</span><span style="flex: none; color: {H("tn.can.dc")}">{H("tn.can.de")}</span></div>')
        + kay('tn.detay', ''.join(ds(f'dt.s.{i}') for i in range(16)))
        + kay('tn.sens', '<div style="height: 6px"></div>' + ph('Ön park', 0) + ph('Yan park', 4) + ph('Arka park', 8) + ''.join(ds(f'cz.{i}') for i in range(5)))
        + kay('tn.ariza', gorun('tn.kilit', f'<p role="status" style="margin: 0; padding: 8px 0 10px; font-size: 16px; line-height: 20px; color: #ff8a80">Sürüş kilitli<span style="display: block; font-size: 14px; line-height: 18px; {GRI}">{H("tn.kilit")}</span></p>') + gorun('tn.acil', dgm('tn.acilTap', 'Acil durdurmayı kaldır'))
            + gorun('tn.yok', f'<p style="margin: 0; padding: 14px 0 18px; font-size: 16px; line-height: 20px">Etkin arıza yok<span style="display: block; font-size: 14px; line-height: 18px; {GRI}">Bir kart ya da sensör susarsa kodu burada çıkar.</span></p>')
            + ''.join(map(kd, range(16))) + gorun('tn.fazla', f'<p style="margin: 0; padding: 8px 0; font-size: 14px; {GRI}">{H("tn.fazla")}</p>') + gorun('tn.sil', dgm('tn.silTap', 'Geçmiş kodları sil'))
            + satir('Servis modu', 'Gaz kilitlenir, direksiyon denenebilir', anahtar('sv', 'Servis modu')) + ayr) + '</div>')
    return o

def gezinme():
    n = lambda k, ad, ic: f'<button aria-current="{H(k+".on")}" onClick="{H(k+".tap")}" style="height: 60px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 5px; color: {H(k+".c")}">{IK[ic]}<span style="font-size: 13px; line-height: 16px">{ad}</span><span style="width: 22px; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>'
    ucu = H('navU')
    return f'<nav aria-label="Ana gezinme" style="position: absolute; left: 0; width: 390px; bottom: 0; height: 92px"><svg aria-hidden="true" width="390" height="92" viewBox="0 0 390 92" style="position: absolute; left: 0; top: 0; overflow: visible"><path d="M-{ucu} 4H0L40 12L138 18L160 2H230L252 18L350 12L390 4H{H("navS")}V160H-{ucu}Z" fill="#14171b"></path><path d="M-{ucu} 4H0L40 12L138 18L160 2H230L252 18L350 12L390 4H{H("navS")}" fill="none" stroke="#343a43" stroke-width="1.5"></path></svg><div style="position: absolute; left: 6px; right: 6px; top: 20px; display: grid; grid-template-columns: 1fr 1fr 84px 1fr 1fr">{n("nA","Araç","arac")}{n("nI","Işıklar","isik")}<button onClick="{H("gSurus")}" style="position: relative; height: 60px; margin-top: -10px; display: grid; place-items: center; color: #fff; font-size: 18px; font-weight: 600"><svg aria-hidden="true" width="76" height="60" viewBox="0 0 76 60" style="position: absolute; left: 4px; top: 0"><path d="M18 0H58L76 30L58 60H18L0 30Z" fill="#c4231a"></path><path d="M18 0H58L38 30Z" fill="#dc3427"></path></svg><span style="position: relative">Sür</span></button>{n("nS","Şarj","sarj")}{n("nT","Tanılama","tani")}</div></nav>'

def acilis():
    return gorun('e.acilis', f'<div class="orta"><div style="display: flex; flex-direction: column; align-items: center; gap: 34px">{logo(52,"#eef1f5")}<svg role="img" aria-label="Yükleniyor" width="224" height="28" viewBox="0 -4 342 46" style="display: block; overflow: visible"><path d="{BAR}" fill="none" stroke="#2a2f36" stroke-width="5"></path><path d="{BAR}" fill="none" stroke="#fff" stroke-width="5" pathLength="100" stroke-dasharray="0 14 72 100" style="animation: hat 1.8s cubic-bezier(.2,.8,.2,1); filter: drop-shadow(0 0 9px rgb(205 222 255 / .8))"></path></svg><span style="font-size: 16px; {GRI}">{H("acYazi")}</span></div></div>') + \
        gorun('e.kopuk', f'<div class="orta"><div role="alert" style="width: 326px; display: flex; flex-direction: column; align-items: center; text-align: center; gap: 20px">{logo(34,"#eef1f5")}<svg aria-hidden="true" width="224" height="32" viewBox="0 -4 342 46" style="overflow: visible"><path d="M0 0L38 27L92 37H142M200 37H250L304 27L342 0" fill="none" stroke="#2f353d" stroke-width="5"></path><path d="M160 47L170 27M174 47L184 27" stroke="{RED}" stroke-width="5"></path></svg><h1 style="margin: 0; font-size: 26px; line-height: 32px; font-weight: 600">Zifyr’e ulaşılamıyor</h1><p style="margin: 0; font-size: 16px; line-height: 24px; text-wrap: pretty; color: #b4bac3">Araç açık mı ve telefon aynı Wi-Fi ağında mı, kontrol et. Bağlantı gelince kendiliğinden devam eder.</p><button onClick="{H("yeniden")}" style="height: 52px; padding: 0 34px; background: #c4231a; color: #fff; font-size: 17px; font-weight: 600; {PAH}">Yeniden dene</button></div></div>')

def cikis(demo): return f'<a href="3d.html" aria-label="3D modele dön" style="position: absolute; left: 8px; top: 8px; width: 44px; height: 44px; display: grid; place-items: center; color: #d5d9df">{IK["geri"]}</a>' if demo else ''
OLAY = f'<div role="status" style="position: absolute; left: 0; right: 0; top: 56px; z-index: 5; display: flex; justify-content: center; pointer-events: none">' + gorun('olay', f'<span class="gir" style="padding: 6px 18px; background: #20242a; font-size: 14px; line-height: 20px; font-weight: 600; clip-path: polygon(8px 0, 100% 0, calc(100% - 8px) 100%, 0 100%)">{H("olay")}</span>') + '</div>'

def dikey(demo, T, U, o):
    kol = 'position: absolute; top: 0; bottom: 0; width: 390px; left: ' + H('yan') + 'px'
    g = f'<div class="ek" style="{H("ekT")}"><div style="{kol}">'
    g += f'<div class="kat" style="transform-origin: 195px 52px; transform: {H("katT")}; transition: {H("katG")}; mix-blend-mode: screen">' + sahne(U, 'left: 0; top: 52px', 390) + '</div>'
    g += gorun('e.kamera', kamera(f'left: -{H("yan")}px; right: -{H("yan")}px; top: 0; height: {H("kamH")}px', f'left: calc({H("yan")}px + 16px); top: 92px; width: 128px; height: 88px', demo))
    g += acilis()
    g += gorun('e.ortulu', f'<div class="gir" style="position: absolute; left: 0; right: 0; top: 26px; display: flex; justify-content: center; pointer-events: none">{logo(30,"#eef1f5")}</div>{cikis(demo)}' + taban(o['ortulu']))
    for k in ('ana', 'isik', 'sarj', 'tani'): g += gorun('e.' + k, taban(o[k]))
    g += gorun('sayfa', f'<header style="position: absolute; left: 24px; right: 24px; top: 8px; height: 44px; display: flex; align-items: center; justify-content: space-between">{logo(16,"#eef1f5")}<span style="font-size: 14px; color: #b4bac3">{H("durum")}</span></header>')
    g += gorun('deste', f'<header style="position: absolute; left: 8px; right: 20px; top: 8px; height: 44px; display: flex; align-items: center; justify-content: space-between">{GERI}{SEG}<span style="width: 44px; text-align: right; font-size: 15px; font-weight: 600">{H("pctUst")}</span></header>')
    g += gorun('e.surus', ustkat(f'<div class="gir"><div style="position: absolute; left: 0; right: 0; top: 300px; text-align: center; font-size: 88px; line-height: 80px; font-weight: 300; letter-spacing: -.02em">{H("hiz")}</div><div style="position: absolute; left: 24px; top: 318px; font-size: 14px; line-height: 20px; {GRI}"><b style="display: block; font-size: 21px; line-height: 26px; font-weight: 600; color: #eef1f5">{H("pct")}</b>{H("volt")}</div>{mini(58,"position: absolute; right: 26px; top: 288px")}{cubuk(342,H("dolu"),H("cizgi"),H("cizgiP"),"position: absolute; left: 24px; top: 394px")}<div style="position: absolute; left: 24px; right: 24px; top: 440px; display: flex; justify-content: center">{VITES}</div><span style="position: absolute; left: 0; right: 0; top: 390px; text-align: center; font-size: 14px; line-height: 20px; {GRI}">km/sa</span></div>'))
    g += gorun('e.kamera', taban(f'<div style="position: absolute; left: 24px; top: 354px"><span style="display: block; font-size: 56px; line-height: 60px; font-weight: 300; letter-spacing: -.02em">{H("hiz")}</span><span style="display: flex; align-items: center; gap: 18px; margin-top: 6px; font-size: 14px; color: #c9ced6">km/sa {VITES}</span></div>{mini(92,"position: absolute; right: 26px; top: 300px",True)}'))
    g += gorun('e.park', taban(f'<div class="gir" style="position: absolute; left: 24px; right: 24px; top: 412px; display: flex; align-items: baseline; justify-content: space-between"><span style="display: flex; align-items: baseline; gap: 10px; font-size: 52px; line-height: 52px">{YAKIN}<span style="font-size: 17px; line-height: 20px; color: #d5d9df">{H("yakinYer")}</span></span><span style="display: flex; align-items: baseline; gap: 8px; font-size: 14px; {GRI}"><b style="font-size: 26px; font-weight: 400; color: #eef1f5">{H("hiz")}</b>km/sa</span></div>'))
    g += gorun('deste', taban(seg(MODLAR, 'position: absolute; left: 24px; right: 24px; top: 478px') + f'<div style="position: absolute; left: 18px; right: 18px; top: 532px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr))">{dugmeler()}</div>' + pedal('gaz','Gaz: yukarı ileri, aşağı geri',118,196,'left: 16px; top: 624px',True) + pedal('dir','Direksiyon: sola, sağa',122,128,'right: 16px; top: 658px',False) + motor(92,'position: absolute; left: 147px; top: 676px; display: grid; place-items: center')))
    g += gorun('sayfa', gezinme()) + OLAY
    return g + '</div></div>'

def yatay(demo, T, U, o):
    g = f'<div class="ek" style="{H("ekT")}">'
    g += gorun('e.kamera', kamera('inset: 0', 'left: 44px; top: 64px; width: 168px; height: 104px', demo))
    g += gorun('sahneVar', f'<div class="kat" style="left: {H("shX")}px; width: 400px; transform-origin: 200px 34px; transform: {H("katT")}; transition: {H("katG")}; mix-blend-mode: screen">' + sahne(U, 'left: 0; top: 34px', 400) + '</div>')
    g += acilis()
    # örtülü ekran ve sayfalar: solda araç (ve gezinme), sağda aynı içerik
    sag = lambda ust, ic: f'<div class="kat" style="left: {H("sagX")}px; width: 390px; transform-origin: 0 0; transform: translateY({H("sagY")}px) scale({H("sagS")})"><div style="position: absolute; left: 0; top: -{ust}px; width: 390px; height: 844px">{ic}</div></div>'
    g += gorun('e.ortulu', f'<div style="position: absolute; left: {H("sagX")}px; width: {H("sagW")}px; top: 12px; display: flex; justify-content: center">{logo(26,"#eef1f5")}</div>{cikis(demo)}' + sag(430, o['ortulu']))
    for k, u in (('ana', 366), ('isik', 350), ('sarj', 352), ('tani', 382)): g += gorun('e.' + k, sag(u, o[k]))
    g += gorun('sayfa', f'<header style="position: absolute; left: {H("solX")}px; width: 390px; top: 8px; height: 44px; display: flex; align-items: center; justify-content: space-between">{logo(16,"#eef1f5")}<span style="font-size: 14px; color: #b4bac3">{H("durum")}</span></header><div style="position: absolute; left: {H("solX")}px; width: 390px; top: 0; bottom: 0">{gezinme()}</div>')
    d = f'<header style="position: absolute; left: 32px; right: 44px; top: 8px; height: 44px; display: flex; align-items: center"><span style="width: 220px">{GERI}</span><span style="flex: 1; display: flex; justify-content: center">{SEG}</span><span style="width: 220px; display: flex; align-items: center; justify-content: flex-end; gap: 14px; font-size: 15px; color: #c9ced6"><span>{H("durum")}</span><b style="font-weight: 600; color: #fff">{H("pct")}</b></span></header>'
    d += taban(f'<div style="position: absolute; left: 172px; top: 272px; width: 140px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr))">{dugmeler(5,52)}</div>' + pedal('gaz','Gaz: yukarı ileri, aşağı geri',112,176,'left: 44px; top: 196px',True), 'width: 100%') + taban(pedal('dir','Direksiyon: sola, sağa',150,120,'right: 40px; top: 246px',False) + motor(92,'position: absolute; right: 212px; top: 280px; display: grid; place-items: center'), 'width: 100%')
    d += taban(gorun('altHiz', f'<div style="position: absolute; left: 0; width: 200px; top: 246px; text-align: center; font-size: 60px; line-height: 56px; font-weight: 300; letter-spacing: -.02em">{H("hiz")}</div>{cubuk(200,H("dolu"),H("cizgi"),H("cizgiP"),"position: absolute; left: 0; top: 307px")}') + seg(MODLAR, 'position: absolute; left: -4px; width: 208px; top: 340px'), f'left: calc(50% - 100px); width: 200px')
    g += gorun('deste', d)
    g += gorun('e.surus', f'<div class="gir">{mini(58,"position: absolute; right: 86px; top: 66px")}</div>') + gorun('e.kamera', mini(80,"position: absolute; right: 58px; top: 56px",True))
    g += gorun('e.park', f'<div class="gir"><div style="position: absolute; right: 46px; top: 84px; width: 170px; text-align: right; font-size: 58px; line-height: 56px">{YAKIN}<span style="display: block; font-size: 16px; line-height: 22px; color: #d5d9df">{H("yakinYer")}</span></div><div style="position: absolute; left: 44px; top: 84px; font-size: 14px; {GRI}"><b style="display: block; font-size: 58px; line-height: 56px; font-weight: 300; color: #eef1f5">{H("hiz")}</b>km/sa</div></div>')
    return g + OLAY + '</div>'

SAYFA_CSS = '''html,body{margin:0;height:100%;background:#060708;overscroll-behavior:none}
body{position:fixed;inset:0;overflow:hidden;color:#eef1f5;font-family:'Saira','Avenir Next Condensed','Roboto Condensed','Arial Narrow',sans-serif;font-variant-numeric:tabular-nums;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none;touch-action:none}
#uyg{position:absolute;top:env(safe-area-inset-top);right:env(safe-area-inset-right);bottom:env(safe-area-inset-bottom);left:env(safe-area-inset-left)}
.ek{position:absolute;left:0;top:0;transform-origin:0 0}
.kat{position:absolute;left:0;top:0;width:390px;height:0;pointer-events:none}
.orta{position:absolute;inset:0;display:grid;place-items:center}
button{font:inherit;color:inherit;background:none;border:0;padding:0;margin:0;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
button,a,input,.kay{pointer-events:auto}
.kay{overflow:hidden auto;overscroll-behavior:contain;touch-action:pan-y;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}
button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid #fff;outline-offset:2px}
@media (min-width:1000px){.iris{animation-duration:.5s}}
'''

def sayfa(demo):
    T = 'pi/static/' if demo else 's/'
    U = {p.stem: f'{T}gorsel/{p.name}' for p in (KOK_DIZIN / 'pi/static/gorsel').glob('*.webp')}
    o = icerik(demo, T)
    ayar = {'demo': demo, 'taban': T, **({'model': 'assets/model/'} if demo else {})}
    import json
    harita = '''<script type="importmap">
{ "imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"
} }
</script>
''' if demo else ''
    if demo: ayar['draco'] = 'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/'
    ac = 'Zifyr’i tarayıcıda sür: START’ı basılı tut, kamerayı aç, test alanında serbestçe dolaş.' if demo else 'Zifyr sürüş paneli'
    return f'''<!doctype html>
<!-- pi/panel/uret.py üretir; elle düzenleme bir sonraki üretimde silinir -->
<html lang="tr">
<head>
<meta charset="utf-8">
<title>{'Zifyr’i sür' if demo else 'Zifyr'}</title>
<meta name="description" content="{ac}">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=overlays-content">
<meta name="theme-color" content="#060708">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Zifyr">
<link rel="manifest" href="{'surus.webmanifest' if demo else T + 'panel.webmanifest'}">
<link rel="icon" href="{T}gorsel/simge-192.png">
<link rel="apple-touch-icon" href="{T}gorsel/simge-192.png">
<style>
{SAYFA_CSS}{CSS}
</style>
{harita}<script>window.ZIFYR = {json.dumps(ayar, ensure_ascii=False)};</script>
</head>
<body>
<main id="uyg"><noscript>Sürüş paneli için tarayıcıda JavaScript açık olmalı.</noscript></main>
<template id="dikey">{dikey(demo, T, U, o)}</template>
<template id="yatay">{yatay(demo, T, U, o)}</template>
<script type="module" src="{T}surus.js"></script>
</body>
</html>
'''

def simge():
    from PIL import Image, ImageDraw
    for b in (192, 512):
        S = 4; n = b * S; im = Image.new('RGB', (n, n), (6, 7, 8)); d = ImageDraw.Draw(im); k = n * .052
        yer = lambda p: [(n / 2 + (x - 4 + (y - 5) * EG) * k, n / 2 - (y - 5) * k) for x, y in p]
        for p in HARF[0][1]: d.polygon(yer(p), fill=(238, 241, 245))
        d.polygon(yer([(6.6, -2.6), (9.6, -2.6), (9.6, -1.5), (6.6, -1.5)]), fill=(255, 59, 47))
        im.resize((b, b), Image.LANCZOS).save(KOK_DIZIN / f'pi/static/gorsel/simge-{b}.png', optimize=True)

def bildirim(ad, bas, T):
    import json
    return json.dumps({'name': ad, 'short_name': 'Zifyr', 'lang': 'tr', 'start_url': bas, 'display': 'fullscreen', 'display_override': ['fullscreen', 'standalone'], 'orientation': 'any', 'background_color': '#060708', 'theme_color': '#060708',
                       'icons': [{'src': f'{T}gorsel/simge-{b}.png', 'sizes': f'{b}x{b}', 'type': 'image/png'} for b in (192, 512)]}, ensure_ascii=False, indent=1) + '\n'

if __name__ == '__main__':
    simge()
    (KOK_DIZIN / 'surus.html').write_text(sayfa(True)); (KOK_DIZIN / 'pi/static/index.html').write_text(sayfa(False))
    (KOK_DIZIN / 'surus.webmanifest').write_text(bildirim('Zifyr’i sür', 'surus.html', 'pi/static/')); (KOK_DIZIN / 'pi/static/panel.webmanifest').write_text(bildirim('Zifyr paneli', '/', ''))
    print('üretildi: surus.html, pi/static/index.html')
