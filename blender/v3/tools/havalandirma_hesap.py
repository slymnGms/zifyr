# -*- coding: utf-8 -*-
"""
havalandirma_hesap.py - isi butcesi, gereken hava akisi ve fan calisma noktasi (saf Python, Blender gerekmez).

    python3 tools/havalandirma_hesap.py            tablo (Markdown)
    python3 tools/havalandirma_hesap.py --json     ayni sayilar JSON (havalandirma.py ve belge bunu kullanir)

Butun kabuller bu dosyanin basindadir; olcum geldikce yalniz buradan degistir. Belge: havalandirma.md
"""
import json
import os
import math
import re
import sys

RHO, CP = 1.16, 1005.0            # 30 C hava: kg/m3, J/kgK
DT_HEDEF = 15.0                   # ic hava - dis hava (cikista), C
V_UBEC = 5.0
ETA_BUCK = 0.88                   # README: UBEC verimi (en dusuk pil geriliminde)
LED_A = dict(en_kotu=17.52, varsayilan=10.47)     # anchors.json -> isiklar.amps_*
LED_ISI = 0.70                    # LED elektrik gucunun isiya donen payi (COB beyaz ~ %30 isik)
LED_ICERI = 0.50                  # o isinin govde icine kalan payi (serit kabuga yapisik: yarisi kabuktan disari)
MOTOR_ICERI = 0.50                # motor kaybinin ic havaya gecen payi (kalani motor yatagi -> aluminyum sasi plakasi -> alt akis)

# Senaryolar: [park / gosteri (tam beyaz), seyir, sert surus, sarj]
SEN = ['park_gosteri', 'seyir', 'sert_surus', 'sarj']
SEN_AD = dict(park_gosteri="Park, gösteri (LED tam beyaz)", seyir="Seyir (varsayılan sahne)",
              sert_surus="Sert sürüş", sarj="USB-C şarj (araç duruyor)")
HIZ = dict(park_gosteri=0.0, seyir=4.0, sert_surus=7.0, sarj=0.0)       # m/s
LED_W = dict(park_gosteri=LED_A['en_kotu'] * V_UBEC, seyir=LED_A['varsayilan'] * V_UBEC,
             sert_surus=LED_A['varsayilan'] * V_UBEC, sarj=5.0)
PI_W = dict(park_gosteri=8.0, seyir=10.0, sert_surus=12.0, sarj=4.0)
KAYNAK = [   # (ad, bolge, {senaryo: W ic havaya})
    ("Pi 5 (SoC + PMIC + USB)", 'ust', PI_W),
    ("Pi düşürücü 5 V / 5 A kaybı", 'ust', {k: v * (1 / ETA_BUCK - 1) for k, v in PI_W.items()}),
    ("UBEC-A + UBEC-B kaybı", 'ust', {k: v * (1 / ETA_BUCK - 1) for k, v in LED_W.items()}),
    ("LED şeritleri (içeri kalan pay)", 'ust', {k: v * LED_ISI * LED_ICERI for k, v in LED_W.items()}),
    ("Taşıyıcı kart, USB hub, amfi, kameralar, LiDAR, sonar", 'ust', dict(park_gosteri=6, seyir=6, sert_surus=6, sarj=2)),
    ("Bölge kartları ZONE_F/M/R (3 adet)", 'ust', dict(park_gosteri=16.5, seyir=11.5, sert_surus=11.5, sarj=3.5)),   # iskelet arayuzu: tipik 11.5, tepe 21.5 W
    ("Servolar + 6 V BEC", 'ust', dict(park_gosteri=1, seyir=2.5, sert_surus=4, sarj=0)),
    ("ESC (150 A sınıfı, kısmi gaz)", 'alt', dict(park_gosteri=0.5, seyir=4, sert_surus=9, sarj=0)),
    ("Motor 4074 (içeri kalan pay)", 'alt', dict(park_gosteri=0, seyir=14 * MOTOR_ICERI, sert_surus=30 * MOTOR_ICERI, sarj=0)),
    ("USB-C PD şarj modülü (60 W, verim 0,92)", 'alt', dict(park_gosteri=0, seyir=0, sert_surus=0, sarj=60 * (1 / 0.92 - 1))),
    ("Pil (şarjda iç direnç)", 'alt', dict(park_gosteri=0, seyir=0.6, sert_surus=1.5, sarj=0.5)),
]

# Kabuk ve sasi plakasindan pasif kayip: U (W/m2K) x A (m2) x ortalama ic sicaklik farki (cikis farkinin 0.6'si)
A_KABUK, A_PLAKA = 0.25, 0.056          # modelden: kabuk ust+yan ~0.25 m2; aluminyum plaka 13 x 43 cm
ORT = 0.6


def u_kabuk(v):
    hi, ho = 5.0, 8.0 + 3.5 * v         # ic dogal tasinim; dis: durgun 8, hizla artar
    return 1.0 / (1 / hi + 0.003 / 0.2 + 1 / ho)        # 3 mm PETG, k = 0.2


def u_plaka(v):
    hi, ho = 5.0, 8.0 + 5.0 * v
    return 1.0 / (1 / hi + 1 / ho)


def pasif(v, dt=DT_HEDEF):
    return (u_kabuk(v) * A_KABUK + u_plaka(v) * A_PLAKA) * dt * ORT


# Hava yolu direnci: dp = sum K * 0.5 rho (Q/A)^2. Alanlar cm2 (iki yan toplam), K kayip katsayisi.
YOL = [("Giriş: burun paneli ağızları + labirent, ön salıncak açıklıkları", 30.0, 3.0),
       ("Filtre kaseti (naylon elek + 30 PPI sünger 5 mm)", 24.0, 6.0),
       ("Fan çerçevesi (50 mm)", 12.4, 1.0),
       ("Köprü kanalı (direkler arası) ve perde ağzı", 23.2, 1.2),
       ("Kat üstü geçiş, kat kenarından şasi bölmesine iniş", 30.0, 1.5),
       ("Çıkış: kuyruk panjuru + arka salıncak açıklıkları", 27.6, 2.5)]


def yol_guncelle(alanlar):
    """alanlar: {sira no: cm2} - modelden olculen aciklik alanlari (havalandirma.py cagirir)."""
    for i, a in (alanlar or {}).items():
        ad, _, K = YOL[int(i)]
        YOL[int(i)] = (ad, float(a), K)


def k_sistem():
    """Pa / (m3/s)^2"""
    return sum(K * 0.5 * RHO / (A * 1e-4) ** 2 for _, A, K in YOL)


# Fan secenekleri: (ad, adet, Qmax m3/h tek, pmax Pa tek, dBA, W tek, olcu, kaynak)
# Sunon MF50151V1-1000U-A99 (50x50x15, 12 V, calisma araligi 4.5 - 13.8 V): 17 CFM = 28.9 m3/h, 0.23 inH2O = 57 Pa, 33 dB(A), 0.87 W.
# Baska gerilimde fan yasalari (Q ~ V, p ~ V^2); 5 V satirlari olculmedi, yalniz kiyas icin.
def _sunon(v):
    return 28.9 * v / 12.0, 57.0 * (v / 12.0) ** 2


FAN = [("Sunon MF50151V1 50×15, 3S nominal 11,1 V", 1) + _sunon(11.1) + (31.0, 0.75, "50x50x15", "DigiKey listesi; 12 V değerinden ölçekli"),
       ("Aynı fan, boş pil 9,9 V", 1) + _sunon(9.9) + (28.0, 0.60, "50x50x15", "ölçekli"),
       ("Aynı fan, %50 PWM (yaklaşık 6 V eşdeğeri)", 1) + _sunon(6.0) + (20.0, 0.25, "50x50x15", "ölçekli"),
       ("Noctua NF-A4x10 5V PWM (40 mm, adaptörle tek)", 1, 8.9, 19.1, 19.6, 0.25, "40x40x10", "noctua.at")]
CP_FARK = 0.5          # giris (burun alti gomme agiz, +0.3) - cikis (kuyruk dibi, -0.2) basinc katsayisi farki; olculmedi


def calisma(n, qmax, pmax, v=0.0):
    """Paralel n fan (dogrusal egri) + arac hizindan gelen basinc; donus: Q m3/h, dp Pa"""
    ks = k_sistem()
    ram = CP_FARK * 0.5 * RHO * v * v
    qm = n * qmax / 3600.0
    a, b, c = ks, pmax / qm, -(pmax + ram)       # ks Q^2 = pmax (1 - Q/qm) + ram
    q = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return q * 3600.0, ks * q * q


def gereken(p_w, dt=DT_HEDEF):
    return max(0.0, p_w) / (RHO * CP * dt) * 3600.0


def dt_sonuc(p_w, q_m3h, v):
    """Akis + pasif kayip birlikte: P = rho cp Q dT + UA * ORT * dT"""
    ua = (u_kabuk(v) * A_KABUK + u_plaka(v) * A_PLAKA) * ORT
    return p_w / (RHO * CP * q_m3h / 3600.0 + ua)


def isi_guncelle(isi):
    """isi: iskelet.arayuz.isi_kaynaklari (W_tipik / W_tepe). Bolge kartlari satiri oradan alinir:
    seyir ve sert surus = tipik, park gosteri (LED tam) = tipik ile tepe ortasi, sarj = tipigin %30'u."""
    z = [k for k in (isi or []) if str(k.get('ad', '')).startswith('ZONE_')]
    if not z:
        return
    tip = sum(k['W_tipik'] for k in z)
    tepe = sum(k['W_tepe'] for k in z)
    for i, (ad, bolge, w) in enumerate(KAYNAK):
        if ad.startswith("Bölge kartları"):
            KAYNAK[i] = (ad, bolge, dict(park_gosteri=(tip + tepe) / 2, seyir=tip, sert_surus=tip, sarj=0.3 * tip))


def hesap(alanlar=None, isi=None):
    yol_guncelle(alanlar)
    isi_guncelle(isi)
    out = dict(kabul=dict(rho=RHO, cp=CP, dt_hedef=DT_HEDEF, eta_buck=ETA_BUCK, led_isi=LED_ISI, led_iceri=LED_ICERI,
                          motor_iceri=MOTOR_ICERI, a_kabuk=A_KABUK, a_plaka=A_PLAKA, cp_fark=CP_FARK),
               kaynak=[], senaryo={}, yol=[], fan=[])
    for ad, bolge, w in KAYNAK:
        out['kaynak'].append(dict(ad=ad, bolge=bolge, w={k: round(w[k], 1) for k in SEN}))
    for s in SEN:
        top = sum(w[s] for _, _, w in KAYNAK)
        ust = sum(w[s] for _, b, w in KAYNAK if b == 'ust')
        ps = pasif(HIZ[s])
        out['senaryo'][s] = dict(ad=SEN_AD[s], hiz=HIZ[s], toplam_w=round(top, 1), ust_w=round(ust, 1), alt_w=round(top - ust, 1),
                                 pasif_w=round(ps, 1), hava_w=round(top - ps, 1), q_gereken=round(gereken(top - ps), 1),
                                 q_gereken_pasifsiz=round(gereken(top), 1))
    q10 = 10.0 / 3600.0
    for ad, A, K in YOL:
        out['yol'].append(dict(ad=ad, alan_cm2=A, K=K, hiz_ms=round(q10 / (A * 1e-4), 2),
                               dp_pa=round(K * 0.5 * RHO * (q10 / (A * 1e-4)) ** 2, 2)))
    out['k_sistem_pa_m3h2'] = round(k_sistem() / 3600.0 ** 2, 4)
    for ad, n, qm, pm, db, w, olcu, src in FAN:
        r = dict(ad=ad, adet=n, qmax=qm, pmax=pm, dba=db, w=w, olcu=olcu, kaynak=src, nokta={})
        for s in SEN:
            q, dp = calisma(n, qm, pm, HIZ[s])
            top = out['senaryo'][s]['toplam_w']
            r['nokta'][s] = dict(q=round(q, 1), dp=round(dp, 1), dt=round(dt_sonuc(top, q, HIZ[s]), 1))
        out['fan'].append(r)
    return out


def md(o):
    L = []
    L.append("| Kaynak | Bölge | " + " | ".join(SEN_AD[s] for s in SEN) + " |")
    L.append("|---|---|" + "---:|" * len(SEN))
    for k in o['kaynak']:
        L.append("| %s | %s | %s |" % (k['ad'], k['bolge'], " | ".join(("%.1f" % k['w'][s]).replace('.', ',') for s in SEN)))
    for key, ad in (('toplam_w', "**Toplam (W)**"), ('pasif_w', "Kabuk + şasi plakasından pasif (W, ΔT 15 °C)"),
                    ('hava_w', "**Havanın taşıması gereken (W)**"), ('q_gereken', "**Gereken akış (m³/h)**"),
                    ('q_gereken_pasifsiz', "Pasif kayıp sayılmazsa (m³/h)")):
        L.append("| %s | | %s |" % (ad, " | ".join(("%.1f" % o['senaryo'][s][key]).replace('.', ',') for s in SEN)))
    L.append("")
    L.append("| Hava yolu elemanı | Alan (cm²) | K | Hız (m/s) | Δp (Pa) |")
    L.append("|---|---:|---:|---:|---:|")
    for y in o['yol']:
        L.append("| %s | %.0f | %.1f | %.2f | %.2f |" % (y['ad'], y['alan_cm2'], y['K'], y['hiz_ms'], y['dp_pa']))
    L.append("| **Toplam (10 m³/h'te)** | | | | **%.1f** |" % sum(y['dp_pa'] for y in o['yol']))
    L.append("")
    L.append("| Fan | Adet | Serbest akış (m³/h) | En yüksek basınç (Pa) | dB(A) | W | " +
             " | ".join(SEN_AD[s] + ": Q / ΔT" for s in SEN) + " |")
    L.append("|---|---:|---:|---:|---:|---:|" + "---:|" * len(SEN))
    for f in o['fan']:
        L.append("| %s | %d | %.1f | %.1f | %.1f | %.2f | %s |" % (
            f['ad'], f['adet'], f['adet'] * f['qmax'], f['pmax'], f['dba'], f['adet'] * f['w'],
            " | ".join("%.1f m³/h / %.1f °C" % (f['nokta'][s]['q'], f['nokta'][s]['dt']) for s in SEN)))
    txt = "\n".join(L).replace("m³/h / ", "m³/h · ")
    return re.sub(r"(?<=\d)\.(?=\d)", ",", txt)          # Turkce ondalik


if __name__ == "__main__":
    _an = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "anchors.json")
    _al = None
    if "--model" in sys.argv and os.path.exists(_an):          # modelden olculen alanlarla
        _h = json.load(open(_an)).get('havalandirma', {}).get('hesap', {})
        _al = {i: y['alan_cm2'] for i, y in enumerate(_h.get('yol', []))} or None
    o = hesap(_al)
    print(json.dumps(o, indent=1, ensure_ascii=False) if "--json" in sys.argv else md(o))
