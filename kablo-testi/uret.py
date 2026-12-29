#!/usr/bin/env python3
"""Kablo test kutusunun tablolarını elektrik/netlist.json'dan üretir. Yalnız standart kütüphane.

  python3 kablo-testi/uret.py            kutu/src/beklenen.h, beklenen.js, elle-denetim.html, sema.svg
  python3 kablo-testi/uret.py --denetle  dosyalar netlist ile aynı mı (değilse çıkış kodu 1)
  python3 kablo-testi/uret.py --kapsam   hangi başlık kaç kabloyu sınıyor

Bağlantı elle yazılmaz. Elle yazılan tek şey YÖNTEM: kablo kutuda mı, multimetreyle mi sınanır (yontem()).
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "elektrik"))
import denetim  # noqa: E402

UC = 8                                  # kutunun bir yanındaki hat sayısı
KUTU_AILE = {"microfit_2x4", "nanofit_2", "nanofit_1", "xh", "ph", "vh", "gh"}
# Sabit başlık çiftleri. Kalan fişler tek pimli tellerle sınanır.
BASLIK = {("microfit_2x4", 8): "Micro-Fit 2×4", ("nanofit_2", 8): "Nano-Fit 2×4", ("nanofit_1", 8): "Nano-Fit 1×8", ("xh", 3): "XH 1×3", ("gh", 4): "GH 1×4", ("gh", 5): "GH 1×5", ("gh", 8): "GH 1×8"}      # GH 1,25 mm aralıklı: tek pimli tel girmez
SINIF_AD = {"pil": "pil hattı", "v6": "6 V", "v5": "5 V", "v3": "3,3 V", "toprak": "toprak", "sinyal": "sinyal", "bos": "boş"}


def hat_sinifi(h):
    """Hattın gerilim sınıfı; bilinmeyen besleme adı hata verir, sessizce 'sinyal' sayılmaz."""
    if h == "BOS":
        return "bos"
    if h in denetim.TOPRAK or h in ("CELL_BN", "BAL_BN", "ESC_SG"):
        return "toprak"
    if re.match(r"(VBAT|BAT_P|CELL_B|BAL_B|CHG_P$|ESC_P$|VPARK|FAZ_)", h):
        return "pil"                    # VPARK: alışveriş listesine göre pil hattına taşınacak; ihtiyatlı sınıf
    if re.match(r"(V6|ESC_BEC)", h):
        return "v6"
    if re.match(r"(V5|USB5)", h):
        return "v5"
    if re.match(r"V3", h):
        return "v3"
    if re.match(r"V\d|VCC|VDD|\+", h):
        raise ValueError(f"tanınmayan besleme hattı: {h}")
    return "sinyal"


def yontem(f):
    """('kutu' | 'el' | 'yasak', neden)"""
    hatlar = {p["hat"] for p in f["a"]["pimler"]}
    if "PIL" in (f["a"]["kart"], f["b"]["kart"]):
        return "yasak", "Pilin kendi ucu, her zaman gerilimli. Kutuya hiç takılmaz."
    if hatlar & denetim.PIL:
        raise ValueError(f"{f['ad']}: pil hücresi hattı var ama ucu PIL değil")
    if f["aile"] == "mermi4":
        return "el", "Tek telli motor fazı. Sırası değil, sağlamlığı ve yalıtımı denetlenir."
    if f["aile"] == "xt60":
        return "el", "12 AWG güç teli, ESC’ye lehimli. Önce kutup, sonra gerilim düşümü ölçülür."
    if f["aile"] == "microfit_ara":
        return "el", "İki ucu lehimli, arada kilitli fiş var. Fiş ayrıkken iki yarı ayrı ayrı, sonra birleşikken uçtan uca ölçülür."
    if f["aile"] == "rj45":
        return "el", "Hazır ağ kablosu. Ağ kablosu sınayıcısıyla ya da iki ucundan ölçü aletiyle, sekiz tel sırayla ölçülür."
    if f["aile"] in ("usb_a", "usb_c"):
        return "el", "USB fişinin kutuda karşılığı yok."
    if f["aile"] == "servo" or f["ad"] in ("J_ESCS", "J_NTC", "J_ISIM", "J_ISIE", "X6", "X10"):
        return "el", "Kablonun öbür ucu parçaya sabit; kutu parçanın kendisini de ölçerdi."
    if "ayrilir" in f["a"]:
        return "el", f"Kendi fişi yok, telleri {f['a']['ayrilir']['fis']} kabuğundan ayrılır. Modüle lehimlemeden önce ölçülür."
    if o := f["a"].get("ortak"):
        return "el", f"Kart ucu ortak {o['pim']}’li fiştedir, kutuda karşılığı yok. a sütunu o fişin göz numarasıdır; komşu kabloların telleri de ölçülür."
    if f["ad"] == "X7":
        return "kutu", ""                 # öbür ucu şeride lehimli: kutuda lehimden önce sınanır
    if f["aile"] == "lehim":
        return "el", "İki ucu da lehimli. Lehimden sonra, LED şeridi beslenmeden ölçülür."
    if f["aile"] == "manyetik":
        return "el", "Şarj cihazının kablosu. Cihaza bağlamadan önce ölçülür."
    if f["aile"] in KUTU_AILE and f["pim"] <= UC:
        return "kutu", ""
    raise ValueError(f"{f['ad']} ({f['aile']}, {f['pim']} pim): sınama yöntemi tanımlı değil")


def mv_1a(n, boy, f, awg):
    """1 A'de beklenen düşüm (mV): bir tel + iki ucun teması. RHO ve temas değerleri denetim.py / netlist.json'dan."""
    cm = boy.get(f["ad"]) or f["kablo"]["boy_cm"]
    return denetim.RHO[awg] * cm / 100 + n["aileler"][f["aile"]]["kontak_mohm"] * f.get("temas", f["kablo"].get("temas", 2))


ARAC_DISI = {"PORT_FIS"}     # şarj cihazının kablosu: netlist'te boyu ve tel kesiti yok (kablo: null), gene de elle ölçülür


def oku(ac=None, yol=None, yapi=None):
    ham = denetim.yukle(yol) if yol else denetim.yukle()
    n = denetim.surum(ham, ac, yapi)
    boy = {k: float(v) for k, v in json.loads(denetim.BOYLAR.read_text(encoding="utf-8")).items()}
    out, kabuk = [], {}                                                       # kabuk: {(kart, soket): {göz: hat}}, ortak fişler
    for f in n["fisler"]:
        if o := f["a"].get("ortak"):
            kabuk.setdefault((f["a"]["kart"], o["soket"]), {}).update(zip(o["goz"], [p["hat"] for p in sorted(f["a"]["pimler"], key=lambda p: p["no"])]))
    for f in n["fisler"]:
        if f["kablo"] is None and f["ad"] not in ARAC_DISI:          # X0 kör geçme, J_PI ve X9 başlık: kablosu yok
            continue
        ap, bp = ([p["hat"] for p in sorted(f[u]["pimler"], key=lambda p: p["no"])] for u in "ab")
        if len(ap) != f["pim"] or len(bp) != f["pim"]:
            raise ValueError(f"{f['ad']}: pim sayısı tutmuyor")
        # a pimi → b pimi: ad aynıysa aynı numara; değilse hattın karşıdaki tek yeri
        esle = []
        for i, h in enumerate(ap):
            if h == "BOS":
                esle.append(-1)
            elif bp[i] == h:
                esle.append(i)
            elif bp.count(h) == 1:
                esle.append(bp.index(h))
            else:
                raise ValueError(f"{f['ad']} pim {i + 1} ({h}): b ucundaki karşılığı belirsiz")
        tek = [x for x in esle if x >= 0]
        if len(set(tek)) != len(tek):
            raise ValueError(f"{f['ad']}: iki a pimi aynı b pimine gidiyor")
        y, neden = yontem(f)
        guc = []
        for p in f["a"]["pimler"]:
            if p["hat"] != "BOS" and p.get("awg") and p["i_max"] >= 0.5 and f["kablo"]:
                guc.append({"no": p["no"], "hat": p["hat"], "awg": p["awg"], "a": p["i_max"], "mv": round(mv_1a(n, boy, f, p["awg"]), 1)})
        o = f["a"].get("ortak")
        out.append({"goz": o["goz"] if o else list(range(1, f["pim"] + 1)), "kabuk": kabuk[f["a"]["kart"], o["soket"]] if o else None, "ad": f["ad"], "a": f["a"]["kart"], "b": f["b"]["kart"], "aile": f["aile"], "aile_ad": n["aileler"][f["aile"]]["ad"],
                    "anahtar": f.get("anahtar", ""), "etiket": f.get("etiket", ""), "not": f.get("not", ""), "sinif": f["sinif"], "pim": f["pim"],
                    "hat_a": ap, "hat_b": bp, "esle": esle, "yontem": y, "neden": neden, "guc": guc,
                    "baslik": BASLIK.get((f["aile"], f["pim"]), "tek pimli tel") if y == "kutu" else ""})
    imza = lambda k: (k["aile"], tuple(k["esle"]), tuple(hat_sinifi(h) for h in k["hat_a"]))     # noqa: E731
    for k in out:
        k["ayni"] = [x["ad"] for x in out if x is not k and k["yontem"] == "kutu" == x["yontem"] and imza(x) == imza(k)]
    kimlik = json.dumps([[k["ad"], k["hat_a"], k["hat_b"], k["esle"], k["yontem"]] for k in out], ensure_ascii=False)
    return out, hashlib.sha256(kimlik.encode()).hexdigest()[:8], [o for o, v in n["opsiyon"].items() if v]


SINIFLAR = ["bos", "toprak", "sinyal", "v3", "v5", "v6", "pil"]


def baslik_h(kab, ozet):
    o = ["// ÜRETİLDİ: python3 kablo-testi/uret.py (kaynak elektrik/netlist.json). Elle değiştirme.", "#pragma once", '#include "cekirdek.h"', "namespace kt {",
         f'static const char TABLO_OZET[] = "{ozet}";', "static const Kablo KABLOLAR[] = {"]
    for k in kab:
        if k["yontem"] != "kutu":
            continue
        dolgu = k["pim"]
        hat = ", ".join(f'"{h}"' for h in k["hat_a"] + [""] * (UC - dolgu))
        hatb = ", ".join(f'"{h}"' for h in k["hat_b"] + [""] * (UC - dolgu))
        sa, sb = (", ".join(str(SINIFLAR.index(hat_sinifi(h))) for h in k[u] + ["BOS"] * (UC - dolgu)) for u in ("hat_a", "hat_b"))
        es = ", ".join(str(x) for x in k["esle"] + [-1] * (UC - dolgu))
        o.append(f'  {{"{k["ad"]}", {k["pim"]}, {{{es}}}, {{{hat}}}, {{{hatb}}}, {{{sa}}}, {{{sb}}}}},')
    o += ["};", "static const int KABLO_N = sizeof(KABLOLAR) / sizeof(KABLOLAR[0]);", "}  // namespace kt", ""]
    return "\n".join(o)


def tablo_js(kab, ozet, ops):
    d = {"ozet": ozet, "opsiyon": ops, "kablolar": [{x: k[x] for x in ("ad", "a", "b", "aile_ad", "anahtar", "etiket", "pim", "hat_a", "hat_b", "esle", "yontem",
                                                                      "neden", "guc", "baslik", "ayni")} for k in kab]}
    return "// ÜRETİLDİ: python3 kablo-testi/uret.py. Elle değiştirme.\nwindow.TABLO = " + json.dumps(d, ensure_ascii=False, indent=1) + ";\n"


# ---------------------------------------------------------------- multimetre listesi
EK_SOZ = ("Sensör modülüne ve alıcıya LEHİMLEMEDEN ÖNCE sına. 5 ve 6. gözde tel yoktur (kart ucunda 6. gözde TX hattı durur). 8. teldeki Schottky diyot ölçümü bozar: diyotu bu sınamadan sonra ekle, "
          "sonra diyot kademesinde yalnız bir yönde değer okunmalı.")
OZEL = {
    "K_USB": "1. telin (VBUS) KESİK olduğunu iki uçtan da ölç: ses gelirse kablo takılmaz, iki 5 V kaynağı birleşir.",
    "K_USBC": "Artı ve eksi ters olursa Pi yanar. USB-C ucuna ölçüm için bir USB-C ara kartı gerekir; fişin içine uç sokma.",
    "K_PI": "Kamera fiş kartını pil geriliminden besler. Artı ve eksi ters olursa kart yanar: kutuda geçse de takmadan önce kutbu bir kez de elle ölç.",
    "K_BEYIN": "İki uçta da aynı numara. 1 (12 V) ile 4 (GND) yer değiştirirse F8 atar; 1 ile bir sinyal kısa olursa seri hat bozulur. İkisine de iki kez bak.",
    "J_BAT": "Bip kademesi KULLANILMAZ. DC gerilim kademesinde kırmızı uç 1’de (+), siyah uç 2’de (−): artı okunmalı.",
    "J_BAL": "Bip kademesi KULLANILMAZ. DC gerilim: siyah uç 1’de; 2, 3 ve 4. pimde gerilim sırayla artmalı (≈ 1, 2 ve 3 hücre).",
    "J_NTC": "Direnç kademesi: 1–2 arası oda sıcaklığında ≈ 10 kΩ, avucunda ısınınca düşer. 0 Ω ya da sonsuz = hatalı.",
    "J_ESCS": "ESC’nin kendi teli. 2. göz ESC’nin 6 V çıkışıdır: MOTOR KARTI yalnız ESC açık mı diye ölçer, hiçbir yeri beslemez. 2’nin 1, 3, 4 ve 5 ile kısa olmadığını ölç; kısa devre ölçüm girişini ya da ESC’yi yakar.",
    "J_STEER": "Servonun kendi teli. Fişte sıra: 1 toprak (kahverengi / siyah), 2 artı (kırmızı), 3 sinyal. Renk markaya göre değişir, etiketine bak.",
    "X10": "Bu kablonun öbür ucu fiş değil, düğmenin vidalı kontaklarıdır. Düğme BIRAKILMIŞKEN 1–2 ve 3–4 ses verir, basılıyken ikisi de susar; 1–3, 1–4, 2–3 ve 2–4 hiçbir durumda ses vermez. 5. tel düğmede boştur, bantla. Köprü fişi yapıyorsan yalnız 1–2 ve 3–4.",
    "X6": "Fanın kendi teli; b sütunu fişsiz fan ucudur. Fan teli kırmızı → 1, siyah → 2, sarı → 4. Bip kademesi fanın içinden geçemez: önce teli fan yanındaki ucundan ölç, sonra 1 kırmızı, 2 siyah, 4 sarı mı diye bak. Siyah tel toprak değildir, 3’e takma. 3, 5, 6 ve 7. gözlerin telleri fana gitmez: ısı modülününkiler X6_ISI’dedir; ısı modülü ya da SHT40 yapılmadıysa bu dört göz boştur, ses beklenmez.",
    "J_ISIM": "Direnç kademesi: 1–2 arası oda sıcaklığında ≈ 10 kΩ, avucunda ısınınca düşer. 0 Ω ya da sonsuz = hatalı.",
    "J_ISIE": "J_ESCS kabuğunun 4. ve 5. gözüdür. Direnç kademesi: ikisi arasında oda sıcaklığında ≈ 10 kΩ, avucunda ısınınca düşer. 0 Ω ya da sonsuz = hatalı.",
    "F_EK": EK_SOZ, "R_EK": EK_SOZ,
    "X7": "Şeride LEHİMLEMEDEN ÖNCE sına. Lehimden sonra 220 µF ölçümü bozar: 1–3 arasında kısa bir ses normaldir, sürekli ses kısa devredir. İki 5 V ve iki GND teli şeridin ucunda birleşir; veri teli (5) 330 Ω’dan geçer, bip sesi beklenmez.",
    "PORT_FIS": "Şarj cihazının ucunu boşta bırak. Fişte 9 pim var: 1. hat 1 ve 2. pimde, 2–5. hatlar 3–6. pimde, 6. hat 7 ve 8. pimde, 8. hat 9. pimdedir; 7. hattın pimi yok. Çift pimlerin ikisini de ölç. Mıknatıs fişi ters çevrilince de tutuyorsa 1 ve 6. hattı iki kez ölç.",
}


def elle_html(kab, ozet, ops):
    E = html.escape
    kart = []
    for k in kab:
        sat = []
        for i, h in enumerate(k["hat_a"]):
            j = k["esle"][i]
            g = next((g for g in k["guc"] if g["no"] == i + 1), None)
            if k["yontem"] == "yasak":
                bek = "gerilim"
            else:
                bek = "ses YOK" if j < 0 else "ses var"
            ayni = [k["goz"][x] for x, y in enumerate(k["hat_a"]) if y == h and x != i and h != "BOS"]
            ek = f'<small>{", ".join(map(str, ayni))} ile aynı hat</small>' if ayni else ""
            sat.append(f'<tr><td class="n">{k["goz"][i]}</td><td class="n">{"–" if j < 0 else j + 1}</td><td><code>{E(h if h != "BOS" else "boş")}</code>{ek}</td><td>{bek}</td>'
                       f'<td class="n">{("≤ %s" % str(round(2 * g["mv"])) ) if g and k["yontem"] != "yasak" else ""}</td><td class="kutu"></td></tr>')
        ks = []
        if k["yontem"] != "yasak":
            siniflar = [hat_sinifi(h) for h in k["hat_a"]]
            dolu = [i for i, s in enumerate(siniflar) if s != "bos"]
            for i, j in zip(dolu, dolu[1:]):                                              # aradaki boş pim atlanır
                if not k["kabuk"] and k["hat_a"][i] != k["hat_a"][j]:
                    ks.append(f"{i + 1}–{j + 1}")
            if k["kabuk"]:                                                                # ortak fiş: kabuktaki komşular, öbür kabloların telleri de
                ks += [f"{x}–{x + 1}" for x in k["kabuk"] if {x, x + 1} & set(k["goz"]) and k["kabuk"].get(x + 1, k["kabuk"][x]) != k["kabuk"][x]]
            if "2" in k["aile"].split("_")[-1][:1] and k["pim"] > 3:                       # çift sıra: karşı pim de komşudur
                y = k["pim"] // 2
                ks += [f"{i + 1}–{i + 1 + y}" for i in range(y) if k["hat_a"][i] != k["hat_a"][i + y] and "bos" not in (siniflar[i], siniflar[i + y])]
            gt = [(i, j) for i, s in enumerate(siniflar) for j, t in enumerate(siniflar) if s in ("pil", "v6", "v5", "v3") and t == "toprak"]
            ks += ["%d–%d" % tuple(sorted((k["goz"][i], k["goz"][j]))) for i, j in gt]
        ks = sorted(set(ks), key=lambda s: tuple(map(int, s.split("–"))))
        kisa = f'<p class="kisa"><b>Bunlar arasında ses OLMAYACAK:</b> {" · ".join(f"<span>{x}</span>" for x in ks)}</p>' if ks else ""
        ozel = f'<p class="ozel">{E(OZEL[k["ad"]])}</p>' if k["ad"] in OZEL else ""
        yer = {"kutu": "Kutuda sınanır; bu liste kutu yoksa.", "el": "Yalnız elle. " + k["neden"], "yasak": "PİL UCU: " + k["neden"]}[k["yontem"]]
        kart.append(f'<section class="{k["yontem"]}"><h2>{E(k["ad"])} <span>{E(k["a"])} → {E(k["b"])}</span></h2><p class="alt">{E(k["aile_ad"])}'
                    f'{", anahtar " + E(k["anahtar"]) if k["anahtar"] else ""}{" · etiket: " + E(k["etiket"]) if k["etiket"] else ""}</p><p class="yer">{E(yer)}</p>{ozel}'
                    f'<table><thead><tr><th>a</th><th>b</th><th>Hat</th><th>Beklenen</th><th>mV, 1 A</th><th>Tamam</th></tr></thead><tbody>{"".join(sat)}</tbody></table>{kisa}</section>')
    return f'''<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Zifyr: multimetreyle kablo denetimi</title>
<style>
/* ÜRETİLDİ: python3 kablo-testi/uret.py. Elle değiştirme. */
@page {{ size: A4; margin: 12mm }}
* {{ box-sizing: border-box }}
body {{ font: 10pt/1.4 system-ui, sans-serif; color: oklch(0.24 0.01 260); background: oklch(0.99 0.003 260); max-width: 186mm; margin: 0 auto; padding: 16px }}
h1 {{ font-size: 18pt; line-height: 1.15; margin: 0 0 6px; text-wrap: balance }}
.giris {{ max-width: 68ch; margin: 0 0 12px; padding-left: 1.3em }}
.giris li {{ margin-bottom: 3px }}
main {{ columns: 2; column-gap: 8mm }}
section {{ break-inside: avoid; padding: 0 0 7mm }}
h2 {{ font-size: 13pt; margin: 0 }} h2 span {{ font-size: 9pt; font-weight: 500 }}
p {{ margin: 0 0 3px }} .alt, .yer {{ font-size: 8.5pt; color: oklch(0.42 0.01 260) }}
.ozel {{ font-weight: 600; font-size: 9pt }} .yasak h2, .yasak .yer {{ color: oklch(0.45 0.17 27) }} .yasak .yer {{ font-weight: 700 }}
table {{ width: 100%; border-collapse: collapse; font-size: 9pt; margin-top: 3px }}
th {{ text-align: left; font-size: 8pt; font-weight: 600 }} th, td {{ padding: 1.5px 4px; border-bottom: 1px solid rgb(0 0 0 / .16) }}
.n {{ font-variant-numeric: tabular-nums; width: 9mm }} code {{ font: 8.5pt ui-monospace, monospace }} small {{ display: block; font-size: 7.5pt }}
td.kutu::after, .kisa::after {{ content: ""; display: block; width: 4mm; height: 4mm; border: 1.2px solid currentColor; border-radius: 1px }}
.kisa::after {{ margin-top: 2px }} .kisa span {{ white-space: nowrap }} td {{ white-space: nowrap }}
.kisa {{ font-size: 8.5pt; margin-top: 3px; font-variant-numeric: tabular-nums }}
@media (max-width: 700px) {{ main {{ columns: 1 }} }}
@media print {{ body {{ background: none; padding: 0; max-width: none }} }}
</style></head><body>
<h1>Kabloyu takmadan önce multimetreyle denetle</h1>
<ul class="giris">
<li><b>Kablonun iki ucu da araçtan sökülü olacak.</b> Pil araçta takılı olmayacak. Kırmızı başlıklı pil uçlarında bip kademesi kullanılmaz.</li>
<li>Bip kademesinde uçları birbirine değdir, sesi duy. Sonra tabloyu satır satır git; ardından “ses olmayacak” çiftlerine bak. Ölçerken teli hafifçe oynat.</li>
<li>Pim numarasını fişin üstünden oku. Çift sıralı fişte ilk yarı üst sıradır. Uçları kovana bastırma: yay gevşer, temas bozulur. Yandan ya da arkadan dokun.</li>
<li><b>mV sütunu yalnız güç telleri içindir:</b> telden 1 A geçirirken iki ucu arasında ölçülen düşüm. Sınır, hesaplanan değerin iki katıdır (tahmin). Kaynak pil değil, akımı 1 A’e ayarlı bir güç kaynağıdır. Bip sesi telin akım taşıdığını göstermez.</li>
</ul>
<main>{"".join(kart)}</main>
<p class="alt">Tablo {ozet} · açık opsiyon: {", ".join(ops) or "yok"} · kaynak elektrik/netlist.json</p>
</body></html>
'''


# ---------------------------------------------------------------- bağlantı şeması
def pinler():
    """GPIO sırası tek yerde durur: kutu/kutu.ino → PIN."""
    m = re.search(r"PIN\[kt::HAT\] = \{([^}]*)\}", (HERE / "kutu/kutu.ino").read_text(encoding="utf-8"))
    return [int(x) for x in m.group(1).split(",")]


def sema_svg():
    p = pinler()
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 560" role="img" aria-label="Kablo test kutusu bağlantı şeması">',
         "<!-- ÜRETİLDİ: python3 kablo-testi/uret.py. Pinler kutu/kutu.ino dosyasından. -->",
         "<style>text{font:15px system-ui,sans-serif;fill:#20242c}.b{font-weight:700}.k{font-size:13px;fill:#4a5160}.t{stroke:#20242c;stroke-width:1.8;fill:none}.g{fill:#eef1f6;stroke:#8a93a5}</style>",
         '<rect width="900" height="560" fill="#fbfcfe"/>',
         '<text x="40" y="38" class="b" style="font-size:20px">Zifyr kablo test kutusu</text>',
         '<text x="40" y="62" class="k">Pil girişi yok, yalnız USB’den beslenir. Kabloya 3V3, 5V ve GND verilmez: fişlere yalnız bu 16 hat gider. Bilgisayara “USB” yazılı soket bağlanır.</text>',
         '<rect x="330" y="92" width="240" height="380" rx="14" class="g"/><text x="450" y="270" text-anchor="middle" class="b">ESP32-S3</text>',
         '<text x="450" y="292" text-anchor="middle" class="b">DevKitC-1</text>']
    for i in range(16):
        a, y = i < 8, 122 + (i % 8) * 46
        x = (lambda v: v) if a else (lambda v: 900 - v)
        ad, an = ("A" if a else "B") + str(i % 8 + 1), "start" if a else "end"
        o.append(f'<circle cx="{x(76)}" cy="{y}" r="17" fill="#fff" stroke="#20242c" stroke-width="1.8"/><text x="{x(76)}" y="{y + 5}" text-anchor="middle" class="b">{ad}</text>')
        o.append(f'<path class="t" d="M{x(93)} {y}H{x(160)}M{x(232)} {y}H{x(330)}"/><rect x="{min(x(160), x(232))}" y="{y - 11}" width="72" height="22" rx="3" fill="#fff" stroke="#20242c" stroke-width="1.8"/>')
        o.append(f'<text x="{x(196)}" y="{y + 5}" text-anchor="middle" class="k">3,3 kΩ</text><text x="{x(340)}" y="{y + 5}" text-anchor="{an}">GPIO {p[i]}</text>')
    o += ['<text x="76" y="504" text-anchor="middle" class="b">A başlığı</text><text x="824" y="504" text-anchor="middle" class="b">B başlığı</text>',
          '<text x="450" y="504" text-anchor="middle" class="k">1×8 erkek başlık, 2,54 mm: kuyruklar buraya takılır</text>',
          '<text x="450" y="534" text-anchor="middle" class="k">Direnç hattın üzerinde, yonga ile başlık arasında. Atlanırsa yanlış takılan pil kartı yakar.</text>', "</svg>", ""]
    return "\n".join(o)


def dosyalar(ac=None, yapi=None):
    kab, ozet, ops = oku(ac, yapi=yapi)
    return {HERE / "kutu/src/beklenen.h": baslik_h(kab, ozet), HERE / "beklenen.js": tablo_js(kab, ozet, ops), HERE / "elle-denetim.html": elle_html(kab, ozet, ops),
            HERE / "sema.svg": sema_svg()}


def kapsam(kab):
    d = {}
    for k in kab:
        d.setdefault(k["baslik"] if k["yontem"] == "kutu" else k["yontem"], []).append(k["ad"])
    return d


def main(arg):
    if "--kapsam" in arg:
        kab = oku()[0]
        for b, ks in sorted(kapsam(kab).items(), key=lambda x: -len(x[1])):
            print(f"{b:14} {len(ks):2}  {' '.join(ks)}")
        print("fiş çeşidi (aile, pim), kutuda:", len({(k["aile"], k["pim"], k["anahtar"]) for k in kab if k["yontem"] == "kutu"}))
        return 0
    ac = arg[arg.index("--ac") + 1].split(",") if "--ac" in arg else None
    ds = dosyalar(ac, [] if "--yapi" in arg and arg[arg.index("--yapi") + 1] == "eski" else None)
    if "--denetle" in arg:
        eski = [str(p.name) for p, t in ds.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        print("ESKİ: " + ", ".join(eski) + " → python3 kablo-testi/uret.py" if eski else "tablolar netlist ile aynı")
        return 1 if eski else 0
    for p, t in ds.items():
        p.write_text(t, encoding="utf-8")
        print(p.relative_to(HERE.parent), len(t))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
