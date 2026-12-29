#!/usr/bin/env python3
"""Zifyr panelinin bütün renkleri: koyu ve açık (güneş) tema tek tabloda (kumanda-ve-ekran.md).

uret.py ve surus.js renkleri eskisi gibi #rrggbb olarak yazar; sayfaya konurken buradaki tabloyla var(--ad) olur. Yani başka bir
dalın eklediği düğme, tablodaki renkleri kullandığı sürece iki temada da kendiliğinden doğru çıkar. Tabloda olmayan renk
tests/test_tema.py'de hata verir: ya var olan bir rengi kullan ya da buraya açık karşılığıyla ekle.

Hep koyu kalması gereken yer (kamera üstü, araç vitrini, STOP düğmesi) class="koyu" alır; içindeki değişkenler koyuya döner.
Kırmızı dolgunun üstündeki yazı temadan etkilenmez: "background: #c4231a … color: #fff" kendiliğinden, ötekiler var(--ust) ile."""
import re

# ad: (koyu, açık)
RENK = {
    "zemin": ("#060708", "#f1f3f5"), "zemin2": ("#0a0b0d", "#e8ebee"), "zemin3": ("#0c0e10", "#e8ebee"),
    "yuzey": ("#14171b", "#fbfcfd"), "yuzey2": ("#1b1f24", "#dfe3e7"), "yuzey3": ("#20242a", "#d9dde2"),
    "cizgi": ("#22262c", "#c2c8cf"), "cizgi2": ("#2a2f36", "#b4bbc4"), "cizgi3": ("#2f353d", "#a9b1bb"), "cizgi4": ("#343a43", "#98a1ac"),
    "pasif": ("#3a4049", "#7c8590"), "pasif2": ("#3f464f", "#7c8590"), "orta": ("#59616c", "#5f6873"), "orta2": ("#5b636f", "#5f6873"),
    "orta3": ("#6a727d", "#565f6a"), "orta4": ("#6b737e", "#565f6a"), "orta5": ("#7d8590", "#4d5560"), "orta6": ("#8b939e", "#4d5560"),
    "soluk": ("#a0a7b1", "#414852"), "yazi4": ("#b4bac3", "#363d46"), "yazi3": ("#c9ced6", "#2b3139"), "yazi2": ("#d5d9df", "#20252b"),
    "yazi": ("#eef1f5", "#0e1114"), "beyaz": ("#fff", "#07090b"),
    "kirmizi": ("#ff3b2f", "#c4231a"), "uyari": ("#ff8a80", "#9c160d"), "uyari2": ("#ff7468", "#9c160d"),
}
# İki temada da aynı: kırmızı dolgular ve hep koyu duran çizimler (minik araç, STOP düğmesi, örtü)
SABIT = {"#c4231a", "#dc3427", "#b3221a", "#8f1d16", "#3a1a18", "#4a1410", "#4a1a16", "#7a241d", "#000",
         "#1c2024", "#23282e", "#24282d", "#282d34", "#2d3238", "#343a42", "#383e46", "#4a515a",
         "#fff1e0", "#4a7dff", "#3ddc6e",
         "#ffa01f", "#4a3212", "#8b7247"}       # ışıkla yazının örnek renkleri: ışığın kendi rengi, temadan etkilenmez; sonuncusu sönük sinyal oku
UST = "#fff"                                                # kırmızı dolgu üstündeki yazı
TABLO = {**{k: ad for ad, (k, _) in RENK.items()}, "#ffffff": "beyaz"}
HEX = re.compile(r"(?<![\w&/])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
KIRMIZI_DOLGU = re.compile(r'style="[^"]*background: (?:#c4231a|#b3221a)[^"]*"')


def bilinmeyen(metin):
    return sorted({h.lower() for h in HEX.findall(metin)} - set(TABLO) - SABIT)


def renkle(metin):
    """#hex → var(--ad). Kırmızı dolgulu öğenin beyaz yazısı beyaz kalır."""
    metin = KIRMIZI_DOLGU.sub(lambda m: re.sub(r"(?<![-\w])color: #fff\b", "color: var(--ust)", m[0]), metin)
    metin = HEX.sub(lambda m: f"var(--{TABLO[m[0].lower()]})" if m[0].lower() in TABLO else m[0], metin)
    return metin.replace("rgb(6 7 8 /", "rgb(var(--zemin-u) /")


def css():
    d = lambda i: ";".join(f"--{ad}:{x[i]}" for ad, x in RENK.items())
    uc = lambda h: " ".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    koyu, acik = f"{d(0)};--zemin-u:{uc(RENK['zemin'][0])};--sak:rgb(6 7 8 / .8);--golge:0 0 3px rgb(6 7 8 / .95),0 1px 5px rgb(6 7 8 / .9)", f"{d(1)};--zemin-u:{uc(RENK['zemin'][1])};--sak:transparent;--golge:none"
    return (f":root{{--ust:{UST};color-scheme:dark}}\n:root,.koyu{{{koyu}}}\n[data-tema=acik]:root{{{acik};color-scheme:light}}\n"
            f"[data-tema=acik] .koyu{{{koyu};color-scheme:dark}}\n"
            ".koyu{color:var(--yazi)}\n.vitrin{display:none;position:absolute;background:#0c0e10;pointer-events:none}\n[data-tema=acik] .vitrin{display:block}\n"
            # yatay kamera ekranı: düğmeler görüntünün üstünde, soluk yazılar parlak karede kaybolmasın
            ":root .koyu.kmr{--soluk:#e3e7ec;--orta5:#e3e7ec;--pasif:#aab1bb;--pasif2:#aab1bb;text-shadow:var(--golge)}\n"
            "[data-tema=acik] .sahne img{filter:brightness(1.6)}\n"
            "[data-tema=acik] [style*='drop-shadow']:not(.koyu *){filter:none!important}\n")


# --- WCAG 2.2 karşıtlık (ölçüm testlerde) ---
def _isik(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    k = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in k)
    return .2126 * r + .7152 * g + .0722 * b


def karsitlik(a, b):
    x, y = sorted((_isik(a), _isik(b)), reverse=True)
    return (x + .05) / (y + .05)


if __name__ == "__main__":
    for i, tema in enumerate(("Koyu", "Açık")):
        print(f"\n{tema}: zemin / yüzey üstünde")
        for ad in ("beyaz", "yazi", "yazi2", "yazi3", "yazi4", "soluk", "orta5", "uyari", "kirmizi"):
            print(f"  {ad:8} {RENK[ad][i]}  {karsitlik(RENK[ad][i], RENK['zemin'][i]):5.1f}  {karsitlik(RENK[ad][i], RENK['yuzey3'][i]):5.1f}")
    print(f"\nKırmızı düğmede beyaz yazı: {karsitlik(UST, '#c4231a'):.1f}")
