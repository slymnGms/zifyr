"""Zifyr olmayan araçların ekranı: akış yerleşimi. Kapalı özelliğin parçası şablondan çıkar, kalanlar kendiliğinden kapanır.
uret.py kullanır; hangi bölümün görüneceğini static/surus-ozellik.js gorunum() ve surus.js degerler() (g, oz, sd, iz) söyler.
Zifyr'in kendi ekranı uret.py'dedir ve buradan etkilenmez."""
from parca import H, IK, KILIT, RED, anahtar, cubuk, ev, ik, motor, seg
from gosterge_parca import hiz_yazi, yaris_sayi
from konfor_parca import ISIK_DAHA, _daha, _deklansor, _sabit, far_oto

GRI = 'color: #a0a7b1'
PAH = 'clip-path: polygon(12px 0, 100% 0, calc(100% - 12px) 100%, 0 100%)'
ALBUM = ik('M4 6.5L6 4.5H20V15.5L18 17.5M4 6.5V19.5H18V6.5ZM4 16.5L8.5 12.5L12 15.5L14.5 13.5L18 16.5')
AYAR = ik('M4 7H13M17 7H20M4 17H7M11 17H20M15 4.5V9.5M9 14.5V19.5')
OK = '<svg aria-hidden="true" width="8" height="14" viewBox="0 0 8 14" fill="none" stroke="#7d8590" stroke-width="1.7" style="flex: none"><path d="M1 1L7 7L1 13"></path></svg>'
bas = lambda ad, sag='': f'<div style="flex: none; min-height: 44px; display: flex; align-items: center; justify-content: space-between; gap: 12px"><h1 style="margin: 0; min-width: 0; font-size: 28px; line-height: 34px; font-weight: 600; text-wrap: balance">{ad}</h1>{sag}</div>'      # noqa: E731
NOT = ev('g.notV', f'<p style="flex: none; margin: 0; font-size: 14px; line-height: 20px; text-wrap: balance; {GRI}">{H("g.not")}</p>')
satir = lambda ad, sag: f'<div style="min-height: 56px; display: flex; align-items: center; gap: 12px; border-top: 1px solid #22262c"><span style="flex: 1; font-size: 17px; line-height: 22px">{ad}</span>{sag}</div>'      # noqa: E731

def sahneKam(st):
    """Aracın yerine kendi kamerası: dokununca kamera ekranı. Kamera yoksa araç adı."""
    im = 'position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover'
    return (ev('g.kamera', f'<button class="koyu" onClick="{H("gKamera")}" style="{st}; position: relative; display: block; overflow: hidden; background: #14171b; text-align: left; clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px)">' + ev('kartYayin', f'<img src="{H("kartYayin")}" alt="" draggable="false" style="{im}"><span style="position: absolute; inset: 0; background: linear-gradient(transparent 60%, rgb(10 11 13 / .85))"></span>') + ev('kartYok', '<span style="position: absolute; left: 0; right: 0; top: 50%; margin-top: -10px; text-align: center; font-size: 15px; line-height: 20px; color: #b4bac3">Görüntü yok</span>') + f'<span style="position: absolute; left: 16px; bottom: 14px; display: flex; align-items: center; gap: 10px; font-size: 17px; line-height: 24px; font-weight: 600">{IK["kamera"]}Kamera</span></button>')
            + ev('g.kamerasiz', f'<div style="{st}; display: grid; place-items: center; background: #14171b; font-size: 28px; line-height: 34px; font-weight: 600" translate="no">{H("g.ad")}</div>'))

def icerik(U):
    """U: uret.py'nin ortak parçaları (tani ve ayar içeriği, düğmeler)."""
    o = {'tani': U['tani'], 'ayar': U['ayar']}
    dik = 'flex: 1; min-height: 0; display: flex; flex-direction: column'
    satirB = 'flex: none; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr)'
    pil = ev('oz.pil', f'<div style="flex: none"><div style="display: flex; align-items: baseline; gap: 12px"><b style="font-size: 44px; line-height: 44px; font-weight: 400">{H("pct")}</b><span style="font-size: 16px; {GRI}">{H("voltSure")}</span></div>{cubuk(342, H("pilDolu"), H("pil.c"), "rgb(205 222 255 / .5)", "margin-top: 8px")}</div>')
    o['ana'] = (f'<div class="gir kay" style="{dik}; gap: 14px">' + bas(f'<span translate="no">{H("g.ad")}</span>', f'<span style="flex: none; font-size: 16px; color: #d5d9df">{H("hazir")}</span>') + NOT + pil + U['kontrolAna']
        + f'<div style="{satirB}">{U["ana"]("kq", "Kilit", KILIT)}{ev("oz.far", U["ana"]("far", "Far", IK["far"]))}{ev("oz.nobet", U["ana"]("nob", H("nob.ad"), U["nob"]))}{ev("g.bul", U["ana"]("bul", "Aracı bul", IK["bul"], False))}{U["kapat"]}</div>'
        + ev('oz.karakter', f'<div style="flex: none"><button onClick="{H("kr.git")}" style="width: 100%; height: 44px; display: flex; align-items: center; gap: 10px; text-align: left; font-size: 16px; line-height: 20px"><span style="font-weight: 600">Sürüş karakteri</span><span style="flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: right; font-size: 14px; {GRI}">{H("kr.sag")}</span>{OK}</button>{U["karakterSec"]("")}</div>')
        + ev('g.park', f'<button onClick="{H("gPark")}" style="flex: none; min-height: 56px; display: flex; align-items: center; gap: 12px; text-align: left; border-top: 1px solid #22262c">{IK["park"]}<span style="flex: 1; font-size: 17px">Park</span><span style="font-size: 16px; font-weight: 600">{H("onde")}</span>{OK}</button>') + '</div>')
    o['isik'] = (f'<div class="gir kay" style="{dik}; gap: 14px">' + bas('Işıklar', ev('oz.isik_efektleri', f'<span style="display: flex; align-items: center; gap: 12px">{ISIK_DAHA}{anahtar("isik", "Bütün ışıklar")}</span>'))
        + ev('oz.isik_efektleri', seg([('f0', 'Oto'), ('f1', 'Sabit'), ('f2', 'Nefes'), ('f3', 'Akış')], 'flex: none'))
        + '<div style="flex: none">' + ev('oz.far', satir('Far', far_oto() + anahtar('far', 'Far'))) + ev('oz.isik_efektleri', satir('Beyaz çizgiler', anahtar('zb', 'Beyaz çizgiler')) + satir('Kırmızı çizgiler', anahtar('zk', 'Kırmızı çizgiler'))) + '</div>'
        + ev('oz.isik_efektleri', f'<label style="flex: none; display: block; font-size: 16px; line-height: 22px"><span style="display: flex; justify-content: space-between">Parlaklık<b style="font-weight: 600">%{H("parlak")}</b></span><input type="range" min="0" max="100" value="{H("parlak")}" onInput="{H("parlakDeg")}" style="width: 100%; height: 44px; margin: 0; accent-color: {RED}"></label>') + '</div>')
    huc = lambda n: ev(f'hv.{n}.v', f'<div style="flex: 1 1 30%; height: 58px; padding: 9px 14px; box-sizing: border-box; background: #14171b; transform: skewX(-10deg)"><span style="display: block; transform: skewX(10deg); font-size: 14px; line-height: 18px; {GRI}">Hücre {n + 1}<b style="display: block; font-size: 18px; line-height: 22px; font-weight: 600; color: #eef1f5">{H(f"hv.{n}.de")}</b></span></div>')      # noqa: E731
    dg = f'flex: 1; height: 52px; font-size: 16px; font-weight: 600; {PAH}'
    o['sarj'] = (f'<div class="gir kay" style="{dik}; gap: 16px">' + bas(H('g.sarjAd'), f'<span style="font-size: 16px; {GRI}">{H("volt")}</span>')
        + f'<div style="flex: none; display: flex; align-items: center; gap: 14px"><b style="font-size: 76px; line-height: 70px; font-weight: 300; letter-spacing: -.02em">{H("pct")}</b><span style="font-size: 15px; line-height: 20px; color: #c9ced6; white-space: pre-line">{H("sd.pilAlt")}</span></div>'
        + f'<div style="flex: none; animation: {H("sarjFx")}">{cubuk(342, H("pilDolu"), RED, "rgb(255 59 47 / .7)")}</div><div style="flex: none; display: flex; flex-wrap: wrap; gap: 8px; margin: 0 6px">{"".join(map(huc, range(6)))}</div>'
        + ev('oz.sarj', ev('sarjVar', f'<div style="flex: none; display: flex; align-items: center; gap: 24px"><span style="font-size: 15px; {GRI}">Sınır</span>{seg([("l0", H("sin.0")), ("l1", H("sin.1")), ("l2", H("sin.2"))], "flex: 1")}</div>')
            + '<div style="flex: none; display: flex; gap: 8px">' + ev('haberVar', f'<button aria-pressed="{H("haber.on")}" onClick="{H("haber.tap")}" style="{dg}; background: #20242a; color: #fff">{H("haber.ad")}</button>') + ev('sarjDug', f'<button onClick="{H("sarjTap")}" style="{dg}; background: {H("sarjZ")}; color: {H("sarjC")}">{H("sarjBtn")}</button>') + '</div>') + '</div>')
    o['ortulu'] = (f'<div class="gir" style="flex: 1; min-height: 0; display: flex; flex-direction: column; align-items: center; justify-content: safe center; gap: {H("sd.bos")}"><div style="text-align: center"><h1 style="margin: 0; font-size: 28px; line-height: 34px; font-weight: 600; text-wrap: balance" translate="no">{H("g.ad")}</h1>'
        + ev('oz.pil', f'<div style="display: flex; justify-content: center; align-items: baseline; gap: 12px; margin-top: 6px; font-size: 16px; {GRI}"><b style="font-size: 26px; font-weight: 600; color: #eef1f5">{H("pct")}</b><span>{H("volt")}</span></div>') + '</div>'
        + motor(196, 'position: relative; flex: none; display: grid; place-items: center', True) + ev('ipucu', f'<p style="margin: 0; text-align: center; text-wrap: balance; font-size: 14px; line-height: 20px; {GRI}">{H("ipucu")}</p>') + U['kontrol'] + '</div>')
    return o

def gezinme():
    n = lambda k, ad, ic: f'<button aria-current="{H(k+".on")}" onClick="{H(k+".tap")}" style="flex: 1; min-width: 0; height: 60px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 5px; color: {H(k+".c")}">{ic}<span style="font-size: 13px; line-height: 16px">{ad}</span><span style="width: 22px; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>'      # noqa: E731
    u = H('navU'); isik = ev('g.isik', n('nI', 'Işıklar', IK['isik'])); sarj = ev('g.sarj', n('nS', H('g.sarjAd'), IK['sarj'])); tani = n('nT', 'Tanılama', IK['tani'])
    def cubukN(yol, ic): return f'<nav aria-label="Ana gezinme" style="position: absolute; left: 0; width: 390px; bottom: 0; height: 92px"><svg aria-hidden="true" width="390" height="92" viewBox="0 0 390 92" style="position: absolute; left: 0; top: 0; overflow: visible"><path d="M-{u} 4H0{yol}L390 4H{H("navS")}V160H-{u}Z" fill="#14171b"></path><path d="M-{u} 4H0{yol}L390 4H{H("navS")}" fill="none" stroke="#343a43" stroke-width="1.5"></path></svg>{ic}</nav>'
    sur = f'<button data-basma="sekil" onClick="{H("gSurus")}" style="position: relative; flex: none; width: 84px; height: 60px; margin-top: -10px; display: grid; place-items: center; color: var(--ust); font-size: 18px; font-weight: 600"><svg aria-hidden="true" width="76" height="60" viewBox="0 0 76 60" style="position: absolute; left: 4px; top: 0"><path d="M18 0H58L76 30L58 60H18L0 30Z" fill="#c4231a"></path><path d="M18 0H58L38 30Z" fill="#dc3427"></path></svg><span style="position: relative">Sür</span></button>'
    k = 'position: absolute; left: 6px; right: 6px; top: 20px; display: flex'
    return (ev('sd.surer', cubukN('L40 12L138 18L160 2H230L252 18L350 12', f'<div style="{k}"><div style="flex: 1; display: flex">{n("nA", "Araç", IK["arac"])}{isik}</div>{sur}<div style="flex: 1; display: flex">{sarj}{tani}</div></div>'))
            + ev('sd.izler', cubukN('L40 12H350', f'<div style="{k}">{ev("g.kamera", n("nK", "Görüntü", IK["kamera"]))}{isik}{sarj}{tani}{n("nY", "Ayarlar", AYAR)}</div>')))

def _album(st): return ev('iz.foto', f'<button aria-haspopup="dialog" aria-label="Fotoğraflar" title="Fotoğraflar" onClick="{H("fotolar")}" style="{st}; width: 44px; height: 44px; display: grid; place-items: center; color: #d5d9df">{ALBUM}</button>')
def _kamSec(st): return ev('sd.kamSec', f'<div role="group" aria-label="Kamera yönü" style="{st}; display: flex; gap: 6px">' + ''.join(f'<button aria-pressed="{H(k + ".on")}" aria-label="{ad} kamera" onClick="{H(k + ".tap")}" style="height: 44px; min-width: 64px; padding: 0 10px; font-size: 15px; font-weight: 600; background: {H(k + ".b")}; color: var(--ust); {PAH}">{ad}</button>' for k, ad in (('kOn', 'Ön'), ('kArka', 'Arka'))) + '</div>')

def yayli(st, w):
    """Park görünümü: aracın kendi resmi yok, sade bir gövde ve çevresinde yaylar."""
    ark = ''.join(f'<path d="{H(f"pk.{i}.d")}" stroke="{H(f"pk.{i}.r")}" stroke-width="{H(f"pk.{i}.w")}" opacity="{H(f"pk.{i}.o")}"></path>' for i in range(36))
    return f'<svg role="img" aria-label="Aracın çevresindeki engeller" viewBox="0 0 400 300" fill="none" style="position: absolute; {st}; width: {w}px; height: {w * 3 // 4}px; overflow: visible; transform: {H("sahneT")}"><path d="M166 48H234L246 66V238L234 256H166L154 238V66Z" fill="#14171b" stroke="#59616c" stroke-width="3" stroke-linejoin="round"></path><path d="M172 92L180 76H220L228 92" stroke="#59616c" stroke-width="3" stroke-linejoin="round"></path>{ark}</svg>'

def _hiz(boy): return ev('oz.hiz_olcumu', f'<span style="display: flex; align-items: baseline; gap: 8px; font-size: 14px; color: #c9ced6"><b style="font-size: {boy}px; line-height: {boy + 4}px; font-weight: 300; letter-spacing: -.02em; color: #fff">{H("hiz")}</b>km/sa</span>')

def _buyuk(yer):
    """Kamerasız aracın sürüş görünümü: hız; hız ölçülmüyorsa vites."""
    ic = ev('oz.hiz_olcumu', f'<span style="{hiz_yazi("font-size: 88px; line-height: 80px; letter-spacing: -.02em")}">{H("hiz")}</span><span style="font-size: 14px; line-height: 20px; {GRI}">km/sa</span>' + yaris_sayi("margin-top: 10px; min-width: 180px")) + ev('g.hizsiz', f'<span role="img" aria-label="Vites {H("vites")}" style="font-size: 120px; line-height: 120px; font-weight: 300">{H("vites")}</span>')
    return f'<div class="gir" style="position: absolute; left: 0; right: 0; {yer}; display: flex; flex-direction: column; align-items: center; justify-content: center">{ic}</div>'

def dikey_deste(U):
    """Sürüş görünümü, dikey: görüntünün altı ile pedalların üstü arası tek sütun."""
    sira = ev('sd.sira', f'<div style="display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; min-height: 60px"><span style="display: flex; flex-wrap: wrap; align-items: center; column-gap: 16px">{ev("e.kamera", _hiz(44))}{ev("sd.vites", U["vites"])}</span><span>{ev("e.kamera", _deklansor("position: relative"))}</span><span style="display: flex; justify-content: flex-end; align-items: center; gap: 8px">{_sabit("position: relative")}{_daha("position: relative")}</span></div>')
    tus = ev('sd.tuslar', f'<div style="display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr)">{U["dugmeler"](60)}</div>')
    yakin = ev('e.park', f'<div style="display: flex; align-items: baseline; gap: 10px; font-size: 52px; line-height: 52px">{U["yakin"]}<span style="flex: 1; font-size: 17px; line-height: 20px; color: #d5d9df">{H("yakinYer")}</span>{_hiz(26)}</div>')
    return ev('sd.surus', _buyuk(f'top: 52px; bottom: 424px')) + ev('sd.deste', f'<div class="gir" style="position: absolute; left: 24px; right: 24px; top: {H("sd.ust")}px; bottom: 236px; display: flex; flex-direction: column; justify-content: space-evenly">{yakin}{sira}{ev("e.kamera", _kamSec("justify-content: center"))}{NOT.replace("margin: 0", "margin: 0; text-align: center")}{ev("sd.modlar", U["modlar"](""))}{tus}</div>')

def yatay_deste(U):
    # vites: kamera üstünde gri neredeyse beyaz olur (renk.py .kmr); seçili olmayanlar soluk kalsın ki seçili ayırt edilsin
    vites = ev("sd.vites", '<div style="--orta5: var(--pasif)">' + U["vites"] + '</div>')
    d = f'<div style="position: absolute; left: calc(50% - 104px); width: 208px; bottom: 12px; display: flex; flex-direction: column; align-items: center; gap: 10px">{ev("sd.hizY", _hiz(52))}{vites}{NOT.replace("margin: 0", "margin: 0; text-align: center")}{ev("sd.modlar", U["modlar"]("width: 100%", 48, 20))}</div>'
    tus = ev('sd.tuslar', f'<div style="position: absolute; {H("dz.deste")}; width: 140px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr))">{U["dugmeler"](52)}</div>')
    yakin = ev('e.park', f'<div style="position: absolute; right: 46px; top: 84px; width: 170px; text-align: right; font-size: 58px; line-height: 56px">{U["yakin"]}<span style="display: block; font-size: 16px; line-height: 22px; color: #d5d9df">{H("yakinYer")}</span><span style="display: flex; justify-content: flex-end; margin-top: 8px">{_hiz(26)}</span></div>')
    daha = ev('e.kamera', U['taban'](_daha('position: absolute; right: 236px; top: 108px'), 'width: 100%') + _kamSec('position: absolute; right: 44px; top: 64px'))
    return ev('sd.surus', _buyuk('top: 60px; height: 150px')) + ev('sd.deste', f'<div class="{H("dK")}">{U["taban"](tus, "width: 100%")}{d}{yakin}{daha}</div>')

def izle(yatay, U):
    """Sürülmeyen araç: canlı görüntü. Tek ana eylem deklanşör."""
    if not yatay:
        return ev('iz.v', f'<header class="koyu" style="position: absolute; left: 24px; right: 24px; top: 8px; height: 44px; display: flex; align-items: center; justify-content: space-between; gap: 12px"><h1 style="margin: 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 17px; line-height: 22px; font-weight: 600" translate="no">{H("g.ad")}</h1><span style="flex: none; display: flex; flex-direction: column; align-items: flex-end; font-size: 14px; line-height: 18px; color: #b4bac3">{H("durum")}{U["gecikme"]}</span></header>'
            f'<div style="position: absolute; left: 24px; right: 24px; bottom: 112px; height: 72px">{_album("position: absolute; left: 28px; top: 14px")}{_deklansor("position: absolute; left: 141px; top: 6px")}{U["sakla"]("right: 28px; top: 14px")}</div>'
            + _kamSec('position: absolute; left: 24px; right: 24px; bottom: 196px; justify-content: center'))
    s = U['segI']
    return ev('iz.v', f'<div class="koyu kmr"><header style="position: absolute; left: 32px; right: 32px; top: 8px; height: 44px; display: flex; align-items: center"><h1 style="flex: 1 1 0; margin: 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 17px; line-height: 22px; font-weight: 600" translate="no">{H("g.ad")}</h1><nav aria-label="Ana gezinme" style="display: flex; gap: 2px">{s("nK", "Görüntü", IK["kamera"])}{ev("g.isik", s("nI", "Işıklar", IK["isik"]))}{ev("g.sarj", s("nS", H("g.sarjAd"), IK["sarj"]))}{s("nT", "Tanılama", IK["tani"])}{s("nY", "Ayarlar", AYAR)}</nav><span style="flex: 1 1 0; display: flex; justify-content: flex-end; align-items: center; gap: 14px; font-size: 14px; color: #c9ced6">{H("durum")}{U["gecikme"]}</span></header>'
        f'<div style="position: absolute; right: 32px; top: 50%; margin-top: -78px; width: 60px; height: 200px">{_album("position: absolute; left: 8px; top: 0")}{_deklansor("position: absolute; left: 0; top: 64px")}{U["sakla"]("left: 8px; top: 144px")}</div>'
        + _kamSec('position: absolute; left: 32px; bottom: 20px') + '</div>')
