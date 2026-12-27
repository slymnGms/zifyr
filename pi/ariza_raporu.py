# -*- coding: utf-8 -*-
"""Paylaşılabilir arıza raporu: son olayın ölçümleri, sürümler ve arıza kodları tek dosyada. Belge: ../saglik-gecmisi.md § 5.

Kural: yasaklananı ayıklamaz, yalnız izin verileni yazar. Rapora giren her sözcük bu dosyadaki ya da çağıranın verdiği SABİT sözlüktendir;
sözlükte olmayan tek bir dizgi bile rapor üretimini durdurur (denetle). Konum, görüntü, ağ adı, adres, anahtar, PIN, kişi, araç, profil ve pil
adı ile tarih hiçbir alana girmez: kaynaktaki serbest metin (olay açıklaması, bildirim) hiç okunmaz. Dosyayı araç göndermez, telefon indirir."""
import csv
import functools
import io
import json
import re
import zipfile
from pathlib import Path

import kara_kutu as kk
from kara_kutu_bag import veri_oku

SURUM = 1
ONCE_S, SONRA_S, EN_COK_OLAY = 30.0, 30.0, 40
KOD = re.compile(r"[A-Z]-[0-9A-Z]{3}")
BICIM = re.compile(r"\d{1,3}\.\d{1,3}\.\d{1,4}|1/\d{1,2}")     # sürüm numarası, ölçek
YAPI = {"zifyr": "Zifyr"}
KART = {"F": "Ön kart", "M": "Ana kart", "R": "Arka kart"}
# Kara kutudan alınan sütunlar: rapordaki adı. Konum (lat, lon) ve uydu sayısı burada olmadığı için hiç okunmaz.
SUTUN = {"v": "hiz_mps", "gi": "gaz_istek", "g": "gaz", "fr": "fren", "d": "direksiyon_derece", "e": "gerilim_v", "i": "akim_a", "pc": "pil_yuzde", "sp": "pi_c",
         "sb": "pil_c", "ax": "ivme_x_g", "ay": "ivme_y_g", "az": "ivme_z_g", "gz": "donme_z_dps", "pitch": "egim_derece", "roll": "yatma_derece", "gt": "darbe_g"}
DIZI = {"u": ("mesafe_{}_m", 12), "hc": ("hucre_{}_v", 3), "sk": ("kart_{}_c", 3)}
EGILIM = {"sicak": "İlk sürüşlerden sıcak", "yavas": "Fan ilk sürüşlerden yavaş", "sabit": "Belirgin değişim yok", "artti": "Arttı", "cok": "Çok arttı", "takilma": "Tepeler büyüdü",
          "azaldi": "Küçüldü", "degistir": "Çok küçüldü", "artiyor": "Artıyor", "az": "Yeterli sürüş yok", "kosul": "Benzer koşulda sürüş yok", "sicaklik": "Benzer sıcaklıkta sürüş yok"}
KONU = {"sogutma": "Kart ısınması", "fan": "Fan devri", "servo": "Direksiyon servosu akımı", "lastik": "Lastik çapı", "pil": "Takılı pilin iç direnci"}
BILINMEYEN = "bilinmeyen kod"


class Sizinti(ValueError):
    """Sözlükte olmayan bir dizgi rapora girmek üzereydi."""


def son_kayit(kutu):
    """En yeni kara kutu kaydının yolu ve türü ya da None. Tekrar bakılan yer: önce araçtaki kart, sonra USB bellek."""
    aday = []
    for depo in (kutu.sd, kutu.usb):
        if depo is not None and depo.hazir():
            d = depo.dosyalar()
            if d:
                aday.append((d[-1][2].stat().st_mtime, d[-1][1], d[-1][2]))
    return max(aday, key=lambda x: x[0])[1:] if aday else None


def _sayi(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def olay_ozeti(tur, yol):
    """Kaydın olay çevresindeki parçası; saniye 0 = ilk olay."""
    d = veri_oku(yol)
    yer = [i for i, t in enumerate(d["t"]) if -ONCE_S <= t <= SONRA_S]
    ad, sutun = ["saniye"], [[d["t"][i] for i in yer]]
    for k, a in SUTUN.items():
        if k in d["s"]:
            ad.append(a)
            sutun.append([_sayi(d["s"][k][i]) for i in yer])
    for k, (a, n) in DIZI.items():
        if k in d["s"]:
            for j in range(n):
                ad.append(a.format(j + 1))
                sutun.append([_sayi((d["s"][k][i] or [])[j]) if len(d["s"][k][i] or []) > j else None for i in yer])
    kod = lambda l: [k for k in l if isinstance(k, str) and KOD.fullmatch(k)]      # noqa: E731
    return {"tur": kk.TURLER[tur],
            "olaylar": [{"saniye": e["t"], "ne": kk.TURLER[e["tur"]], "kod": next(iter(kod([e.get("kod")])), None)} for e in d["olaylar"][:EN_COK_OLAY] if e.get("tur") in kk.TURLER],
            "kodlar": [{"saniye": t, "acilan": kod(a), "kapanan": kod(k)} for t, a, k in d["kodlar"] if -ONCE_S <= t <= SONRA_S],
            "sutun": ad, "satir": [list(s) for s in zip(*sutun)]}


def hazirla(surum, kartlar, profil, olcek, kodlar, gecmis, eksik, egilim, olay, dtc, parca):
    """kartlar: {harf: "0.3.0" ya da yanıt vermiyorsa None}; kodlar, gecmis: [(kod, bölge harfi)]; eksik: takılı olmayan parça adları; egilim: {konu: durum}; dtc: {kod: (metin, önem)}; parca: izinli parça adları."""
    satir = lambda l: [{"kod": k, "ne": dtc.get(k, (BILINMEYEN,))[0], "kart": KART.get(z)} for k, z in l if isinstance(k, str) and KOD.fullmatch(k)]      # noqa: E731
    r = {"bicim": SURUM, "arac": YAPI.get(profil, "Başka araç"), "olcek": olcek if isinstance(olcek, str) and BICIM.fullmatch(olcek) else None,
         "yazilim": surum if isinstance(surum, str) and BICIM.fullmatch(surum) else None,
         "kartlar": [{"kart": KART[k], "surum": v if isinstance(v, str) and BICIM.fullmatch(v) else None} for k, v in kartlar.items() if k in KART],
         "kodlar": satir(kodlar), "gecmis": satir(gecmis), "takiliDegil": [p for p in eksik if p in parca],
         "egilim": [{"ne": KONU[k], "durum": EGILIM[v]} for k, v in egilim.items() if k in KONU and v in EGILIM], "olay": olay}
    denetle(r, dtc, parca)
    return r


def denetle(r, dtc, parca):
    """Rapordaki her dizgi sabit sözlükten, bir arıza kodu ya da sürüm numarası olmalı. Değilse Sizinti: dosya hiç üretilmez."""
    izin = {"Başka araç", BILINMEYEN, "saniye", *YAPI.values(), *KART.values(), *kk.TURLER.values(), *SUTUN.values(), *EGILIM.values(), *KONU.values(),
            *(m[0] for m in dtc.values()), *parca, *(a.format(j + 1) for a, n in DIZI.values() for j in range(n))}

    def bak(x):
        if isinstance(x, dict):
            for v in x.values():                             # anahtarlar bu dosyada yazılıdır
                bak(v)
        elif isinstance(x, list):
            for v in x:
                bak(v)
        elif isinstance(x, str):
            if x not in izin and not KOD.fullmatch(x) and not BICIM.fullmatch(x):
                raise Sizinti("rapora izin verilmeyen metin giriyordu")
        elif not (x is None or isinstance(x, (int, float))):
            raise Sizinti("rapora izin verilmeyen değer giriyordu")
    bak(r)


@functools.lru_cache(maxsize=1)
def ingilizce():
    """Panelin çeviri sözlüğü (static/dil-en.js): arıza, parça ve kart adları iki yerde ayrı ayrı çevrilmesin. Okunamazsa o adlar Türkçe kalır."""
    try:
        t = (Path(__file__).resolve().parent / "static" / "dil-en.js").read_text(encoding="utf-8")
    except OSError:
        t = ""
    return {**{json.loads(m[1]): json.loads(m[2]) for m in re.finditer(r'^\s*("(?:[^"\\]|\\.)*"):\s*("(?:[^"\\]|\\.)*"),?\s*$', t, re.M)}, **EN}


# Yalnız rapor.txt'nin sözleri ve panel sözlüğünde olmayan adlar
EN = {"ZİFYR ARIZA RAPORU": "ZIFYR FAULT REPORT", "Konum, görüntü, ağ adı, kişi adı ve tarih bu dosyada yoktur.": "This file has no location, images, network names, personal names or dates.",
      "Araç": "Vehicle", "Yazılım": "Software", "bilinmiyor": "unknown", "yanıt vermiyor": "not responding", "Şu anki arıza kodları": "Current fault codes", "Geçmiş arıza kodları": "Past fault codes",
      "yok": "none", "Takılı olmayan parçalar": "Parts not fitted", "Sürüşten sürüşe değişim": "Change from drive to drive", "Son olay": "Last event", "Kayıtlı olay yok": "No recorded event",
      "Ölçümleri olcum.csv dosyasında, saniye 0 olay anıdır.": "Its measurements are in olcum.csv; second 0 is the moment of the event.", "sn": "s", "açıldı": "set", "kapandı": "cleared",
      "Başka araç": "Another vehicle", BILINMEYEN: "unknown code", "ön kart": "front board", "arka kart": "rear board", "ön kamera": "front camera", "arka kamera": "rear camera", "GPS": "GPS", "far": "headlight"}


def metin(r, dil="tr"):
    """Raporun okunan hâli, telefondaki önizlemeyle aynı bilgiler: rapor.txt Türkçe, report.txt İngilizce."""
    c = (lambda x: ingilizce().get(x, x)) if dil == "en" else lambda x: x
    kod = lambda l: [f"  {k['kod']}  {c(k['ne'])}" + (f" ({c(k['kart'])})" if k["kart"] else "") for k in l] or ["  " + c("yok")]      # noqa: E731
    s = [c("ZİFYR ARIZA RAPORU"), c("Konum, görüntü, ağ adı, kişi adı ve tarih bu dosyada yoktur."), "",
         f"{c('Araç')}: {c(r['arac'])}" + (f", {r['olcek']}" if r["olcek"] else ""), f"{c('Yazılım')}: {r['yazilim'] or c('bilinmiyor')}",
         *(f"{c(k['kart'])}: {k['surum'] or c('yanıt vermiyor')}" for k in r["kartlar"]), "", c("Şu anki arıza kodları"), *kod(r["kodlar"]), "", c("Geçmiş arıza kodları"), *kod(r["gecmis"])]
    if r["takiliDegil"]:
        s += ["", c("Takılı olmayan parçalar"), "  " + ", ".join(map(c, r["takiliDegil"]))]
    if r["egilim"]:
        s += ["", c("Sürüşten sürüşe değişim"), *(f"  {c(e['ne'])}: {c(e['durum'])}" for e in r["egilim"])]
    o = r["olay"]
    s += ["", c("Son olay")]
    if o is None:
        s.append("  " + c("Kayıtlı olay yok"))
    else:
        s += [f"  {c(o['tur'])}. {c('Ölçümleri olcum.csv dosyasında, saniye 0 olay anıdır.')}"]
        s += [f"  {e['saniye']:+.1f} {c('sn')}  {c(e['ne'])} {e['kod'] or ''}".rstrip() for e in o["olaylar"]]
        s += [f"  {k['saniye']:+.1f} {c('sn')}  " + " ".join([*([c("açıldı"), *k["acilan"]] if k["acilan"] else []), *([c("kapandı"), *k["kapanan"]] if k["kapanan"] else [])])
              for k in o["kodlar"] if k["acilan"] or k["kapanan"]]
    return "\r\n".join(s) + "\r\n"


def dosya(r):
    """Tek zip: rapor.txt (okunan), report.txt (İngilizcesi), rapor.json (makine), olcum.csv (olay varsa). Dosya saatleri sabittir: içerik tarih taşımaz."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        yaz = lambda ad, v: z.writestr(zipfile.ZipInfo(ad, (1980, 1, 1, 0, 0, 0)), v, zipfile.ZIP_DEFLATED)      # noqa: E731
        yaz("rapor.txt", "\ufeff" + metin(r))
        yaz("report.txt", "\ufeff" + metin(r, "en"))
        o = r["olay"]
        yaz("rapor.json", json.dumps({**r, "olay": o and {k: v for k, v in o.items() if k not in ("sutun", "satir")}}, ensure_ascii=False, indent=1))
        if o:
            m = io.StringIO()
            w = csv.writer(m, delimiter=";")
            w.writerow(o["sutun"])
            w.writerows([["" if x is None else str(x).replace(".", ",") for x in s] for s in o["satir"]])
            yaz("olcum.csv", "\ufeff" + m.getvalue())
    return b.getvalue()
