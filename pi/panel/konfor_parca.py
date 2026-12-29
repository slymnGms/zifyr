"""Sürüş konforunun sürüş ekranındaki parçaları: hız sabitleme düğmesi, deklanşör, ölçüm şeridi, eğerek direksiyon yazısı.
uret.py kullanır. Davranış ve "Daha fazla" sayfası: static/surus-konfor.js. Değerler degerler().kf altındadır."""
from parca import H, IK, RED, ev, ik, padat

GOSTERGE = ik('M3.5 17A9 9 0 1 1 20.5 17M12 14L16 8.5M9 20H15', 26)
DAHA = ik('M4 7H13M17 7H20M4 17H7M11 17H20M15 4.5V9.5M9 14.5V19.5', 26)

def _sabit(st):
    k = 'kf.sabit'
    return ev(k + '.v', f'<button aria-pressed="{H(k+".on")}" aria-label="{H(k+".etiket")}" onClick="{H(k+".tap")}" style="{st}; min-width: 44px; height: 44px; padding: 0 8px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: center; gap: 4px; color: {H(k+".c")}"><span style="display: flex; align-items: center; gap: 6px; height: 26px; font-size: 18px; line-height: 26px; font-weight: 600; white-space: nowrap">{GOSTERGE}{H(k+".deger")}</span><span style="width: 100%; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>')

KORNA = ik('M3.5 9V15M3.5 12H10C14 12 17 9.5 20.5 6V18C17 14.5 14 12 10 12M8 12V16.5H12.5V12.5', 26)

def _korna(st): return ev('kf.korna', f'<button data-korna="" aria-label="Korna, basılı tut" title="Korna" style="{st}; width: 44px; height: 44px; display: grid; place-items: center; color: #c9ced6; touch-action: none">{KORNA}</button>')

def _sinyal(st):
    """Gerçek sürüş kipinde sinyal düğmeleri: ok hem göstergedir hem düğme. Basmayı static/surus-gercek.js dinler."""
    def ok(y, yon, ad, d):
        amber = f'<path d="{d}" fill="#ffa01f" style="animation: %s step-end infinite"></path>'
        return (f'<button data-sinyal-yon="{yon}" aria-pressed="{H("gs." + y)}" aria-label="{ad}" title="{ad}" style="width: 44px; height: 44px; display: grid; place-items: center; touch-action: none"><svg aria-hidden="true" width="34" height="34" viewBox="0 0 24 24"><path d="{d}" fill="#8b7247"></path>'
                + ev('dort.' + y, amber % 'sinyal .71429s') + ev('dort.v', amber % 'dortlu .66667s') + '</svg></button>')
    return ev('gs.v', f'<div role="group" aria-label="Sinyal" style="{st}; display: flex; justify-content: space-between">{ok("sol", -1, "Sola sinyal", "M11 4L3 12L11 20V15H21V9H11Z")}{ok("sag", 1, "Sağa sinyal", "M13 4L21 12L13 20V15H3V9H13Z")}</div>')

def _daha(st): return f'<button aria-haspopup="dialog" aria-label="Daha fazla" title="Daha fazla" onClick="{H("kf.daha")}" style="{st}; width: 44px; height: 44px; display: grid; place-items: center; color: #c9ced6">{DAHA}</button>'

ISIK_DAHA = _daha('flex: none').replace('kf.daha', 'isikDaha').replace('Daha fazla', 'Işıklar, daha fazla')

def _deklansor(st):
    k = 'kf.foto'
    return ev(k + '.v', f'<button aria-label="{H(k+".etiket")}" aria-disabled="{H(k+".mesgul")}" onClick="{H(k+".tap")}" style="{st}; width: 60px; height: 60px; display: grid; place-items: center"><svg aria-hidden="true" width="56" height="56" viewBox="0 0 56 56" fill="none"><path d="M16 3H40L53 28L40 53H16L3 28Z" fill="rgb(5 6 8 / .55)" stroke="#fff" stroke-width="2.5"></path><path d="M19.5 10H36.5L46 28L36.5 46H19.5L10 28Z" fill="#fff" opacity="{H(k+".o")}" style="transition: opacity .15s ease-out"></path></svg></button>')

def _serit(st):
    k = 'kf.olcum'
    return ev(k + '.v', f'<div class="gir" role="status" style="{st}; min-height: 56px; box-sizing: border-box; padding: 6px 8px 6px 16px; display: flex; align-items: center; gap: 12px; background: #14171b; box-shadow: 0 0 0 1px rgb(255 255 255 / .1); pointer-events: auto"><span style="flex: 1; min-width: 0; font-size: 16px; line-height: 20px; font-weight: 600">{H(k+".yazi")}<span style="display: block; font-size: 14px; line-height: 18px; font-weight: 400; color: #a0a7b1">{H(k+".alt")}</span></span>' + ev(k + '.dugme', f'<button onClick="{H(k+".tap")}" style="height: 44px; padding: 0 12px; font-size: 15px; font-weight: 600">{H(k+".dugme")}</button>') + '</div>')

def _egim(st): return ev('kf.egim', f'<span style="{st}; display: flex; justify-content: center; color: #ff7468" role="img" aria-label="Eğerek direksiyon açık">{IK["egim"]}</span>')

def cift():
    """Tek el düzeni: gaz (dikey) ve direksiyon (yatay) tek kumandada. Yeri ve ölçüsü static/surus-duzen.js'ten gelir."""
    b = H('dz.en')
    return f'<button data-basma="yok" {padat("pdC", "Gaz ve direksiyon: yukarı ileri, aşağı geri, yana direksiyon")} style="position: absolute; {H("dz.cift")}; width: {b}px; height: {b}px; touch-action: none; opacity: {H("pedO")}"><svg aria-hidden="true" viewBox="0 0 {b} {b}" style="display: block; width: 100%; height: 100%; overflow: visible" fill="none"><g transform="scale({H("dz.olcek")})"><path d="M28 3H158L183 28V158L158 183H28L3 158V28Z" stroke="#3a4049" stroke-width="2.5"></path><path d="M93 14V172M14 93H172" stroke="#2a2f36" stroke-width="4"></path></g><path d="{H("dz.yol")}" stroke="{H("gazR")}" stroke-width="4"></path><path d="M-13 -23H13L26 0L13 23H-13L-26 0Z" transform="translate({H("dz.kx")} {H("dz.ky")})" fill="#14171b" stroke="{H("gazR")}" stroke-width="6" style="filter: drop-shadow(0 0 8px {H("gazP")})"></path></svg></button>'

KOL = ik('M7 7H17C20 7 21.5 16.5 19.5 18C18 19 16 15.5 15 15.5H9C8 15.5 6 19 4.5 18C2.5 16.5 4 7 7 7ZM8.5 9.5V12.5M7 11H10M15 11H15.1M17 9.8H17.1', 28)

def kol_rehberi():
    """Oyun kolu bağlıyken gaz ve direksiyonun yerinde: temel tuşlar ve hepsini açan düğme (static/surus-kumanda.js → rehberDeger, listeAc)."""
    def satir(i):
        k = f'ko.r{i}'
        return ev(k + '.v', f'<span style="display: flex; align-items: center; gap: 9px; height: 30px; font-size: 15px; line-height: 20px; white-space: nowrap; color: #d5d9df"><b style="min-width: 28px; box-sizing: border-box; padding: 0 5px; font-size: 14px; line-height: 21px; font-weight: 600; text-align: center; color: #fff; box-shadow: inset 0 0 0 1px #59616c">{H(k + ".t")}</b>{H(k + ".a")}</span>')
    return ev('ko.v', f'<div style="position: absolute; {H("ko.s")}; display: flex; flex-direction: column; justify-content: center; pointer-events: none; opacity: {H("ko.o")}; transition: opacity .2s ease-out">{"".join(map(satir, range(5)))}</div>'
              + f'<button aria-haspopup="dialog" aria-label="Kol tuşları" title="Kol tuşları" onClick="{H("ko.ac")}" style="position: absolute; {H("ko.d")}; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; font-size: 14px; line-height: 18px; color: #c9ced6">{KOL}<span>Tuşlar</span></button>')


def iz_yazi(st):
    """Kamera ölçülmediyse yol çizgisinin yanında."""
    return ev('izYak', f'<span class="koyu" style="position: absolute; {st}; text-align: center; font-size: 14px; line-height: 18px; color: #fff; text-shadow: 0 1px 4px #000; pointer-events: none">Yol çizgisi yaklaşık</span>')

def dikey_konfor(ustkat, taban):
    return (ev('ta.surus', ustkat(_sabit('position: absolute; left: 16px; top: 430px') + _korna('position: absolute; right: 68px; top: 430px') + _daha('position: absolute; right: 16px; top: 430px')) ) + ev('e.surus', _serit(f'position: absolute; left: 24px; right: 24px; top: {H("kf.ust.0")}px'))
            + ev('altKam', '<div class="koyu">' + ev('g.tam', taban(_sabit('position: absolute; left: 16px; top: 304px; background: rgb(5 6 8 / .72)') + _korna('position: absolute; right: 16px; top: 304px; background: rgb(5 6 8 / .72)') + _deklansor('position: absolute; left: 176px; top: 346px'))) + _serit(f'position: absolute; left: 24px; right: 24px; top: {H("kf.ust.1")}px') + '</div>')
            + ev('deste', taban(_egim(f'position: absolute; {H("dz.egim")}; width: {H("dz.egimEn")}px') + _sinyal(f'position: absolute; {H("dz.sinyal")}'))))

def yatay_konfor(taban):
    return (f'<div class="{H("dK")}">' + ev('altHiz', taban(_sabit(f'position: absolute; {H("dz.sabit")}; background: var(--sak)'), 'width: 100%') + _serit('position: absolute; left: calc(50% - 180px); width: 360px; top: 52px'))
            + ev('e.surus', taban(_daha(f'position: absolute; {H("dz.daha")}'), 'width: 100%')) + ev('altHiz', taban(_korna(f'position: absolute; {H("dz.korna")}; background: var(--sak)'), 'width: 100%'))
            + ev('altKam', taban(_deklansor(f'position: absolute; {H("dz.foto")}'), 'width: 100%'))
            + ev('deste', taban(_egim(f'position: absolute; {H("dz.egim")}; width: {H("dz.egimEn")}px'), 'width: 100%')) + taban(_sinyal('position: absolute; left: calc(50% - 104px); top: 232px; width: 208px; height: 44px'), 'width: 100%') + '</div>')

def far_oto():
    """Işıklar sayfasında Far anahtarının solundaki "Otomatik" düğmesi."""
    k = 'kf.oto'
    return ev(k + '.v', f'<button aria-pressed="{H(k+".on")}" aria-disabled="{H(k+".yok")}" onClick="{H(k+".tap")}" style="height: 44px; padding: 0 6px; display: flex; flex-direction: column; justify-content: center; gap: 5px; font-size: 15px; line-height: 20px; color: {H(k+".c")}"><span>Otomatik</span><span style="width: 100%; height: 2px; background: {H(k+".l")}; transform: skewX(-20deg)"></span></button>')
