# -*- coding: utf-8 -*-
"""Sanal garaj (../sanal-garaj.md): şasi, lastik, motor, pinyon ve pil seçeneklerinin hız, dönüş, ısı ve süre farkı.

Hepsi TAHMİNDİR: hiçbir parça alınmadı, hiçbir araç ölçülmedi. Bilinmeyen bir sayı (motorun devri gibi) gerekiyorsa sonuç None'dır, yerine değer konmaz.
Bu dosya yalnız hesaplar; aracın profiline, hız ve güvenlik sınırlarına hiçbir şey yazmaz."""
import json
import math
from functools import lru_cache
from pathlib import Path

VERI = Path(__file__).resolve().parent / "sanal_garaj.json"
PARCA = ("sasi", "lastik", "motor", "pinyon", "pil")
EN_COK = 4                                                   # yan yana


@lru_cache(maxsize=1)
def veri():
    return json.loads(VERI.read_text(encoding="utf-8"))


def oku(d):
    """{"sasi": …, "lastik": …} → denetlenmiş seçim; eksik parça şimdiki araçtan tamamlanır."""
    v = veri()
    if not isinstance(d, dict) or not set(d) <= set(PARCA):
        raise ValueError("Seçim okunamadı.")
    s = {**v["ilk"], **d}
    if not all(isinstance(s[p], str) and s[p] in v[p] for p in PARCA):
        raise ValueError("Bu parça listede yok.")
    return s


def hesapla(s):
    """Denetlenmiş seçim → sonuçlar (birimler adlarında). None: hesaplanamaz."""
    v = veri()
    t, p = v["temel"], {k: v[k][s[k]] for k in PARCA}
    ilk = {k: v[k][v["ilk"][k]] for k in PARCA}
    volt = 3.7 * p["pil"]["hucre"]
    r = lambda q: q["lastik"]["cap_mm"] / 2000      # noqa: E731
    G = lambda q: t["spur"] / q["pinyon"]["dis"] * t["dif"][0] / t["dif"][1]      # noqa: E731
    kol = (r(p) / G(p)) / (r(ilk) / G(ilk))                  # aynı itiş için motorun tork payı
    kv = p["motor"]["kv"]
    # hız: yüksüz devir × çevre, sonra yük kaybı
    bos = None if kv is None else kv * volt / 60 / G(p) * math.pi * 2 * r(p)
    hiz = None if bos is None else bos * (1 - t["yuk_kaybi"])
    # dönüş: iç tekerin değil, gövdenin ön dış köşesinin çizdiği çember
    aks = p["sasi"]["aks_mm"] / 1000
    R = aks / math.tan(math.radians(t["direksiyon_derece"]))
    donus = 2 * math.hypot(R + t["yari_en_m"], aks + t["on_cikinti_m"])
    # ısı: aynı itişte I ∝ kol·kV, sargı direnci ∝ 1/kV² → I²R ∝ kol² (kV'den bağımsız; aynı boy motor kabulü)
    ayni_boy = kv is not None
    isi = {k: (w * kol ** 2 if ayni_boy else None) for k, w in t["motor_w"].items()}
    # akım: motor akımı kol·kV ile büyür; kartlar, ışık ve Pi aynı kalır
    sert = None if not ayni_boy else t["motor_a"]["sert"] * kol * kv / ilk["motor"]["kv"] + t["diger_a"] * t["olcu_v"] / volt
    # süre: seyirdeki güç = kartlar + motorun yola verdiği (değişmez) + motorun ısısı (değişir)
    sure = None
    if ayni_boy:
        w = t["diger_a"] * t["olcu_v"] + t["motor_a"]["seyir"] * t["olcu_v"] * t["motor_verim"] + isi["seyir"]
        sure = volt * p["pil"]["mah"] / 1000 * (1 - t["rezerv"]) / w * 60
    not_, engel = [], []
    for k in PARCA:
        if p[k].get("not"):
            (engel if p[k].get("sigmaz") else not_).append(p[k]["not"])
    if sert is not None and sert > t["kart_a"]:
        not_.append("Sert sürüşte güç kartının 30 A’lik sürekli sınırını aşıyor.")
    if hiz is not None and hiz > t["hiz_siniri_mps"] + .3:
        not_.append("Yazılım aracı yine 8 m/sn sayar: gerçek hız ölçülmeden bu dişli kullanılmaz.")
    y = lambda x, n: None if x is None else round(x, n)      # noqa: E731
    return {"secim": s, "hiz_kmh": y(hiz and hiz * 3.6, 0), "bos_kmh": y(bos and bos * 3.6, 0), "hiz_mps": y(hiz, 2), "donus_m": y(donus, 2), "yaricap_m": y(R, 3),
            "isi_w": y(isi["sert"], 0), "isi_kat": y(kol ** 2 if ayni_boy else None, 2), "sert_a": y(sert, 0), "sure_dk": y(sure, 0),
            "itis_kat": y(1 / (kol * kv / ilk["motor"]["kv"]) if ayni_boy else None, 3), "tau_s": y(t["tau_s"] * kol ** 2 if ayni_boy else None, 3), "not": not_, "engel": engel}


def kiyas(liste):
    """En çok dört seçim yan yana; ilk sütun hep şimdiki araç."""
    if not isinstance(liste, list) or len(liste) > EN_COK - 1:
        raise ValueError(f"En çok {EN_COK - 1} seçenek yan yana konur.")
    return [hesapla(oku({}))] + [hesapla(oku(d)) for d in liste]


def secenekler():
    """Ekran için: parça → [(anahtar, ad, not, sığmaz, kaynak)]"""
    v = veri()
    return {"ilk": v["ilk"], "parca": {p: [{"id": k, "ad": q["ad"], "not": q.get("not"), "engel": bool(q.get("sigmaz")), "kaynak": q["kaynak"]} for k, q in v[p].items()] for p in PARCA}}


def dunya_araci(s, taban):
    """Benzetimin araç sözlüğü (taban) → seçilen parçalarla kopyası. Hesaplanamayan seçim ikizde sürülemez."""
    h, v = hesapla(s), veri()
    if h["hiz_mps"] is None:
        raise ValueError("Bu motorun devri bilinmiyor, ikizde sürülemez.")
    q, ilk = v["sasi"][s["sasi"]], hesapla(oku({}))
    aks = q["aks_mm"] / 1000
    return {**taban, "aks_m": aks, "iz_m": q["iz_mm"] / 1000, "on_m": round(aks + v["temel"]["on_cikinti_m"], 3), "teker_cap_m": v["lastik"][s["lastik"]]["cap_mm"] / 1000,
            "tam_hiz_mps": round(taban["tam_hiz_mps"] * h["hiz_mps"] / ilk["hiz_mps"], 2), "motor_tau_s": round(taban["motor_tau_s"] * h["isi_kat"], 3),
            "kalkis_mps2": round(taban.get("kalkis_mps2", 4.5) * h["itis_kat"], 2)}      # aynı motor akımında itiş; 4,5 benzetimin tahmini
