"""Sürüş göstergesinin görünümleri: hız çubuğu ve yarış sayıları. Seçim ve değerler static/surus-gosterge.js'tedir (go.*).
Yalnız hızın çevresi değişir; STOP, kumandalar ve uyarılar uret.py'deki yerlerinde kalır."""
from parca import H, cubuk, ev

GRI = 'color: #a0a7b1'
DILIM = 24


def hiz_yazi(st):
    """Büyük hız sayısının değişen biçemi."""
    return f'{st}; font-weight: {H("go.w")}; color: {H("go.c")}'


def hiz_cubuk(w, dolu, renk, par, st):
    """Sakin: ince kırık çizgi. Yarış: dolan dilimler. Gece: çubuk yok."""
    a = w / DILIM
    dilim = "".join(f'<path d="M{i*a+4:.1f} 0H{i*a+a:.1f}L{i*a+a-4:.1f} 14H{i*a:.1f}Z" fill="{H(f"go.d.{i}")}"></path>' for i in range(DILIM))
    return ev("go.egri", cubuk(w, dolu, renk, par, st)) + ev("go.yaris", f'<svg aria-hidden="true" width="{w}" height="14" viewBox="0 0 {w} 14" style="display: block; {st}">{dilim}</svg>')


def yaris_sayi(st, sutun=False):
    """En iyi tur ve fark; tur sayacı kapalıyken bu sürüşün en yüksek hızı."""
    h = lambda i: f'<span style="flex: 1; min-width: 0; font-size: 14px; line-height: 18px; {GRI}; white-space: nowrap">{H(f"go.h.{i}.ad")}<b style="display: block; font-size: 21px; line-height: 24px; font-weight: 600; color: #eef1f5">{H(f"go.h.{i}.de")}</b></span>'      # noqa: E731
    return ev("go.yaris", f'<div style="{st}; display: flex; gap: {10 if sutun else 14}px{"; flex-direction: column" if sutun else "; text-align: center"}">{h(0)}{ev("go.iki", h(1))}</div>')
