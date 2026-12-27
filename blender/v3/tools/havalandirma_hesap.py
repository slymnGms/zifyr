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
VPIL = 11.1

# ---------------- isi butcesi: bugunku elektrik duzeni (netlist 3.3). (T) = tahmin, olculmedi ----------------
# Akimlar ve verimler elektrik/netlist.json'dan okunur; gerisi burada, kaynagiyla.
NET = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "elektrik", "netlist.json"), encoding="utf-8"))
_REG = {e['ad']: e for e in NET['elemanlar'] if e['tur'] == 'regulator'}
_YUK = {y['ad']: y for y in NET['yukler']}


def _a(*bas):
    """Adi bu parcalarla baslayan LED yuklerinin en cok akimi (A)."""
    return sum(y['i_max'] for ad, y in _YUK.items() if 'px' in ad and ad.startswith(bas))


LED_A = dict(burun=_a('V band'), stop=_a('Stop'), yuzgec=_a('Yüzgeç LED'), yan=_a('Yan LED'), kaput=_a('Kaput LED'))      # tam beyaz: 17,28 A (model: isiklar.amps_worst)
LED_HALKA = _a('Şarj halkası')
LED_SAHNE = 10.52 / 17.28         # varsayilan sahnenin payi: anchors.json -> isiklar.amps_default_scene / amps_worst
LED_ISI = 0.70                    # (T) LED elektrik gucunun isiya donen payi (COB beyaz ~ %30 isik)
LED_ICERI = 0.50                  # (T) o isinin govde icine kalan payi (serit kabuga yapisik: yarisi kabuktan disari)
SERIT_VERIM = 0.93                # pi-seridi-sema.md: dusurucu %94 (T) + ideal diyot
MOTOR_VERIM, ESC_VERIM = 0.85, 0.96      # (T)
MOTOR_ICERI = 0.50                # (T) motor kaybinin ic havaya gecen payi (kalani motor yatagi -> aluminyum sasi plakasi -> alt akis)
R_PIL = 0.010                     # (T) 3S pilin ic direnci, ohm
GUC_KARTI = (0.4, 5.33e-3)        # elektrik/kicad/isi.py sonuclarina (25 / 30 / 40 A: 3,6 / 5,2 / 9,3 W) oturan a + b I^2

# Senaryolar: [park / gosteri (tam beyaz), seyir, sert surus, sarj]
SEN = ['park_gosteri', 'seyir', 'sert_surus', 'sarj']
SEN_AD = dict(park_gosteri="Park, gösteri (LED tam beyaz)", seyir="Seyir (varsayılan sahne)",
              sert_surus="Sert sürüş", sarj="Şarj, 3 A (araç duruyor)")
HIZ = dict(park_gosteri=0.0, seyir=4.0, sert_surus=7.0, sarj=0.0)       # m/s
PI_W = dict(park_gosteri=8.0, seyir=10.0, sert_surus=12.0, sarj=4.0)    # (T) USB'deki iki kamera dahil
LED_PAY = dict(park_gosteri=1.0, seyir=LED_SAHNE, sert_surus=LED_SAHNE, sarj=0.0)
MOTOR_A = dict(park_gosteri=0, seyir=_YUK['ESC + motor (sürekli etkin)']['i_tip'], sert_surus=_YUK['ESC + motor (sürekli etkin)']['i_sur'], sarj=0)
SERVO_W = {s: 5.43 * _YUK['Direksiyon servosu'][k] for s, k in (('seyir', 'i_tip'), ('sert_surus', 'i_sur'))}


def _kayip(reg, amper):
    r = _REG[reg]
    return r['v'] * amper * (1 / r['verim'] - 1)


def _kur():
    """(ad, bolge, {senaryo: W ic havaya}, modeldeki nesneler). Bolge, havanin gecis sirasi: burun -> ust (kat ustu) -> alt (sasi) -> kuyruk."""
    k = []

    def ekle(ad, bolge, f, *nesne):
        k.append((ad, bolge, {s: f(s) for s in SEN}, nesne))
    halka = {s: LED_HALKA if s == 'sarj' else 0.0 for s in SEN}
    led = lambda s, *z: LED_PAY[s] * sum(LED_A[q] for q in z)                                                       # noqa: E731
    ic = lambda a: 5.1 * a * LED_ISI * LED_ICERI                                                                   # noqa: E731
    mantik = lambda ad, reg: 3.3 / _REG[reg]['verim'] * sum(y['i_tip'] for n, y in _YUK.items() if n.startswith(ad))      # noqa: E731
    v3a = sum(y['i_tip'] for y in NET['yukler'] if y['ag'] == 'V3_ANA' and not y.get('opsiyon'))
    f_mantik = mantik('ZONE_F mantık', 'U_3F') + mantik('Teşhis', 'U_3F')
    ekle("ZONE_F: LED düşürücüsü + mantık", 'burun', lambda s: _kayip('U_5F', led(s, 'burun') + f_mantik / 5.1) + f_mantik)
    ekle("Burun LED’leri (içeri kalan pay)", 'burun', lambda s: ic(led(s, 'burun')))
    ekle("Direksiyon servosu ve fan motoru", 'burun', lambda s: SERVO_W.get(s, 0) + (0.75 if s != 'sarj' else 0.25))
    ekle("ANA KART: iki 5 V modül + mantık", 'ust', lambda s: _kayip('U_5K', led(s, 'kaput')) + _kayip('U_5M', led(s, 'yan') + v3a) + 5.2 * v3a, 'ana_kart')
    ekle("Pi 5 (USB’deki kameralar dahil)", 'ust', lambda s: PI_W[s], 'pi5')
    ekle("Pi şeridi: 5 V düşürücü + diyot", 'ust', lambda s: PI_W[s] * (1 / SERIT_VERIM - 1), 'pi_serit')
    ekle("Kaput LED’leri (içeri kalan pay)", 'ust', lambda s: ic(led(s, 'kaput')), 'led_hood', 'cob_hood', 'carrier_hood')
    ekle("Yan LED’ler (içeri kalan pay)", 'ust', lambda s: ic(led(s, 'yan')), 'led_gill', 'led_sill', 'cob_side')
    ekle("Park sensörleri (12) ve GNSS", 'ust', lambda s: 0.0 if s == 'sarj' else 12 * .02 * VPIL + .13)

    def elektronik_w(s):                                                                                             # pilden cekilen elektronik gucu
        l5 = 5.1 * (led(s, 'burun') + led(s, 'stop', 'yuzgec') + halka[s]) / .9 + 5.2 * led(s, 'kaput', 'yan') / .88
        return l5 + PI_W[s] / SERIT_VERIM + 4.5 + SERVO_W.get(s, 0) / .9 + (2.7 if s != 'sarj' else 0)

    def pil_a(s):
        return 3.0 if s == 'sarj' else MOTOR_A[s] + elektronik_w(s) / VPIL
    ekle("GÜÇ KARTI (bakır, sigorta, MOSFET, servo düşürücüsü)", 'alt', lambda s: GUC_KARTI[0] + GUC_KARTI[1] * pil_a(s) ** 2, 'guc_karti')
    ekle("ESC (150 A sınıfı)", 'alt', lambda s: MOTOR_A[s] * VPIL * (1 - ESC_VERIM) + (.5 if s == 'park_gosteri' else 0), 'esc')
    ekle("Motor 4274 (içeri kalan pay)", 'alt', lambda s: MOTOR_A[s] * VPIL * (1 - MOTOR_VERIM) * MOTOR_ICERI, 'motor_4074')
    ekle("Pil (iç direnç)", 'alt', lambda s: R_PIL * pil_a(s) ** 2, 'battery_lipo')
    r_mantik = mantik('ZONE_R mantık', 'U_3R')
    ekle("ZONE_R: LED düşürücüsü + mantık", 'kuyruk', lambda s: _kayip('U_5R', led(s, 'stop', 'yuzgec') + halka[s] + r_mantik / 5.1) + r_mantik)
    ekle("Kuyruk ve yüzgeç LED’leri (içeri kalan pay)", 'kuyruk', lambda s: ic(led(s, 'stop', 'yuzgec') + halka[s]))
    return k, {s: round(pil_a(s), 1) for s in SEN}


KAYNAK, PIL_A = _kur()
KUTU_5V = (-1.4, 2.4, 25.0, 30.4)       # ana karttaki iki 5 V modulunun yeri (x0, x1, s0, s1; cm). Kart isisinin tamami burada cikar sayilir (T)
OLCUM = dict(kart=['ana_kart'], modul_5v=(['ana_kart'], KUTU_5V), pi=['pi5', 'pi_serit'], guc=['guc_karti'], esc=['esc'], motor=['motor_4074'], pil=['battery_lipo'])      # hava_benzetim.py'nin sicaklik okudugu parcalar


def yerel_isi(sen):
    """hava_benzetim.py icin: [(nesne adi baslari, W, sinir kutusu)]. Burun isisi giris havasina, kuyruk isisi cikisa katilir: burada yok."""
    return [(n, w[sen], KUTU_5V if 'ana_kart' in n else None) for _, _, w, n in KAYNAK if n]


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
       ("T1 kirişi: kanal ağzının 5 mm önünde, kesitin %30’unu örter", 16.1, 2.0),      # K: hava_benzetim.py'nin kabin basinc farkina (14,5 Pa, 16,4 m3/h) oturtuldu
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


def hesap(alanlar=None):
    yol_guncelle(alanlar)
    out = dict(kabul=dict(rho=RHO, cp=CP, dt_hedef=DT_HEDEF, led_isi=LED_ISI, led_iceri=LED_ICERI,
                          motor_iceri=MOTOR_ICERI, pil_a=PIL_A, a_kabuk=A_KABUK, a_plaka=A_PLAKA, cp_fark=CP_FARK),
               kaynak=[], senaryo={}, yol=[], fan=[])
    for ad, bolge, w, _ in KAYNAK:
        out['kaynak'].append(dict(ad=ad, bolge=bolge, w={k: round(w[k], 1) for k in SEN}))
    for s in SEN:
        top = sum(w[s] for _, _, w, _ in KAYNAK)
        bol = {q: round(sum(w[s] for _, b, w, _ in KAYNAK if b == q), 1) for q in ('burun', 'ust', 'alt', 'kuyruk')}
        ps = pasif(HIZ[s])
        out['senaryo'][s] = dict(ad=SEN_AD[s], hiz=HIZ[s], toplam_w=round(top, 1), bolge_w=bol, pil_a=PIL_A[s],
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


# hava_benzetim.py sonuclari (sert surus, 16,4 m3/h; 3 mm izgara, parantezde 2,5 mm). Paylar fanin verdigi havanin yuzdesi, dT giris havasina gore C. Kod degil, kayit: model degisince yeniden kosulur.
BENZETIM = dict(
    yok=dict(ad="Perdesiz (bugünkü model)", yol_sag=29.0, yol_kart=14.1, yol_sol=1.7, inis_on=34.1, inis_pil=13.6, dT_kart=18.0, dT_pi=33.3, dT_esc=9.0, dT_motor=54.1),
    boy=dict(ad="Boylamasına duvar, pil ağzı ile ana kart arası", yol_sag=25.9, yol_kart=14.7, yol_sol=1.8, inis_on=34.8, inis_pil=16.7, dT_kart=17.6, dT_pi=34.2, dT_esc=8.9, dT_motor=54.1),
    en=dict(ad="Enine duvar, sağ yolun yarısı", yol_sag=26.9, yol_kart=14.7, yol_sol=1.7, inis_on=35.0, inis_pil=12.3, dT_kart=17.9, dT_pi=33.5, dT_esc=9.0, dT_motor=54.3),
    boy_en=dict(ad="İkisi birlikte", yol_sag=24.1, yol_kart=15.0, yol_sol=1.9, inis_on=35.5, inis_pil=15.6, dT_kart=17.4, dT_pi=34.7, dT_esc=8.9, dT_motor=54.2),
    tam=dict(ad="Sağ yol tam kapalı (yapılamaz, sınır)", yol_sag=19.1, yol_kart=17.4, yol_sol=2.0, inis_on=37.8, inis_pil=11.4, dT_kart=17.0, dT_pi=35.1, dT_esc=8.9, dT_motor=54.6),
    on_acik=dict(ad="Perdesiz, ön aks bölmesi çıkış sayılırsa", yol_sag=13.9, yol_kart=8.8, yol_sol=0.3, inis_on=52.1, inis_pil=12.6, dT_kart=23.3, dT_pi=53.3, dT_esc=13.7, dT_motor=93.8))
BENZETIM_INCE = dict(yok=dict(yol_sag=30.5, yol_kart=16.9, dT_kart=17.9, dT_pi=49.6, dT_motor=60.9), boy_en=dict(yol_sag=24.6, yol_kart=17.8, dT_kart=17.2, dT_pi=49.4, dT_motor=60.7))


def md_benzetim():
    L = ["| Durum | Sağ yol | Ana kart üstü | Sol kenar | Ön kenardan aşağı | Pil ağzından aşağı | Kart çevresi ΔT | Pi ΔT | ESC ΔT | Motor ΔT |", "|---|" + "---:|" * 9]
    for b in BENZETIM.values():
        L.append("| %s | %s | %s |" % (b['ad'], " | ".join("%% %.0f" % b[k] for k in ('yol_sag', 'yol_kart', 'yol_sol', 'inis_on', 'inis_pil')),
                                        " | ".join("%.0f °C" % b[k] if k != 'dT_kart' else ("%.1f °C" % b[k]).replace('.', ',') for k in ('dT_kart', 'dT_pi', 'dT_esc', 'dT_motor'))))
    return "\n".join(L)


def model_alan():
    """Son derlemede modelden olculen aciklik alanlari; derleme yoksa None."""
    an = os.path.join(os.environ.get("BAT_OUT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out"), "anchors.json")
    if not os.path.exists(an):
        return None
    yol = json.load(open(an, encoding="utf-8")).get('havalandirma', {}).get('hesap', {}).get('yol', [])
    return {i: y['alan_cm2'] for i, y in enumerate(yol)} if len(yol) == len(YOL) else None


if __name__ == "__main__":
    o = hesap(model_alan() if "--model" in sys.argv else None)
    print(json.dumps(o, indent=1, ensure_ascii=False) if "--json" in sys.argv else md(o) + "\n\n" + md_benzetim())
