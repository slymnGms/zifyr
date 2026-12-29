"""3. tur: modul - dugum haritasi ve out/anchors.json -> baglanti verisi (mimari-tur3.md § 7).

bpy gerektirmez. Her dugum (GLB dugumu = Blender nesnesi) tam BIR module aittir: `modul_of(ad)`.
Koordinat: cm; x sol +, s burundan kuyruga, z yukari (model y = s - 28.8).
Tutucu / fis / kablo kayitlari derleme sirasinda `tutucu()`, `fis()`, `kablo()` ile toplanir; `derle()` anchors.json'a yazar.
"""
import json
import os
import re

# Baslangic surumu (mimari-tur3.md § 2b): kapali opsiyonun parcasi uretilmez, baglanti yeri kalir. Acik = parcanin yeri, tutucusu ve kablosu modelde (elektrik/netlist.json ile ayni);
# parca araca takilinca ayrica pi/araclar/zifyr.json'da acilir. Son dort ucuz parca 26 Aralik 2026'da modele girdi (eksik-donanim.md).
OPSIYON = dict(sht40=False, su=False, kapak_algi=False, sarj_kapak_servo=False, yuzgec_servo=False, hava_freni=False, kalkan=False, ses=True, dusme=True, isi=True, ir_alici=True)
EK_MODUL = 'ek_modul' in os.environ.get('BAT_OPSIYON', '').split(',')      # MODUL taban karti bos modul yerinde: yalniz yer denemesi (arac opsiyonu degil, netlist'te yok)
if os.environ.get('BAT_OPSIYON'):                                  # deneme derlemesi: BAT_OPSIYON=hepsi ya da virgullu liste
    _ac = os.environ['BAT_OPSIYON']
    OPSIYON = {k: (_ac == 'hepsi' or k in _ac.split(',')) for k in OPSIYON}

# Kurulum secimi (elektrik/netlist.json -> yapilar): Pi seridi, K_PI + K_USBC + K_USB + hazir 5 V modulunun yerine gecer. Olagan secim netlist'teki
# `acik` alanidir; eski uc kablolu kurulum icin deneme derlemesi: BAT_YAPI=eski (BAT_OUT ile birlikte)
if os.environ.get('BAT_YAPI'):
    SERIT = 'pi_seridi' in os.environ['BAT_YAPI'].split(',')
    KAMERA = 'kamera_karti' in os.environ['BAT_YAPI'].split(',')      # kamera karti (kamera-karti-sema.md): dort USB kamera tek kartta
else:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'elektrik', 'netlist.json'), encoding='utf-8') as _f:
        _y = json.load(_f)['yapilar']
        SERIT, KAMERA = _y['pi_seridi']['acik'], _y['kamera_karti']['acik']

# ad, taban dugum, baglandigi modul, asama (modulun kendi kuruldugu yer), dugum kaliplari
MODULLER = [
    ("M-SASI", "Şasi", "chassis_plate", None, [
        r"^chassis_plate$", r"^side_guards$", r"^diff_(front|rear)$", r"^shock_tower_[FR]$", r"^center_(diff|shafts)$",
        r"^motor_4074$", r"^steering$", r"^bumper_front$", r"^body_post_[0-3]$", r"^battery_tray$", r"^esc$", r"^esc_uclar$",
        r"^hall_sensor$", r"^wheel_[FR][LR]$", r"^(arm|dogbone|knuckle|upright|shockb|shockr|spring|tierod|ulink)_[FR][LR]$",
        r"^ntc_(motor|esc)$", r"^burun_dayama$", r"^vida_dayama_\d+$", r"^kizak_somun_(on|arka)$", r"^guc_karti$", r"^kapak_f0$", r"^dif_logo$", r"^motor_bant$", r"^guc_braket$", r"^motor_karti$", r"^x0_sasi$", r"^sasi_kanal$", r"^sasi_kablo_yolu$", r"^spiral_sasi_", r"^vida_(guc|gucb|motork|sasikanal)_\d+$",
        r"^kb_sasi_", r"^fis_sasi_", r"^klips_sasi_\d+$", r"^kanal_guc(_dis)?$"]),
    ("PIL", "Pil (3S LiPo, kendi uçlarıyla)", "battery_lipo", "M-SASI", [r"^battery_lipo$", r"^kb_pil_", r"^fis_pil_", r"^pil_(kayis|besik|mandal|kilif)$", r"^klips_pil_\d+$"]),
    ("M-ISKELET", "İskelet", "frame_tubes", "M-SASI", [
        r"^frame_(tubes|nodes|hoops|hinges|sills|sira|nose_cradle)$", r"^frame_tubes_(on|arka|sira)$", r"^frame_nodes_(T0|T2|T3|K)$", r"^frame_(hinges_T1|dayama)$", r"^frame_kulak_[A-Za-z0-9_]+$", r"^kanal_(govde|kapak|sag_ust|sira)$",
        r"^insert_iskelet$", r"^park_klips_", r"^vida_iskelet_\d+$", r"^vida_kanal_\d+$", r"^estop_(braket|dugme)$", r"^vida_estop_\d+$", r"^kb_iskelet_", r"^fis_iskelet_", r"^klips_(iskelet_\d+|ek_[1-3])$"]),
    ("M-KAT", "Elektronik katı", "deck_plate", "M-ISKELET", [
        r"^deck_plate$", r"^on_bolme(_yan_[LR])?$", r"^pi5$", r"^ana_kart$", r"^x0_kat$", r"^speaker_5w$", r"^gnss_modul$", r"^pi_5v$", r"^ses_modul$", r"^ek_modul$", r"^kamera_(karti|modulu|fis_karti|yuva_karti)$", r"^kanal_(sag_kapak|kat)$", r"^pi_ayak$",
        r"^vida_(kat|katon|ana|sokum|pi|hoparlor|gps|pi5v|ses|kamk|ek)_\d+$", r"^sokum_(yatak|itici|mil)_[LR]$", r"^sokum_kolu$", r"^(kb|spiral)_kat_", r"^fis_kat_", r"^klips_(kat_\d+|ek_4)$"] + ([r"^pi_serit$", r"^vida_serit_\d+$"] if SERIT else [])),
    ("M-ON", "Ön modül", "carrier_front", "M-ISKELET", [
        r"^carrier_front$", r"^cob_front$", r"^led_(v|intake)$", r"^camera_front$", r"^kam_braket_on$", r"^ir_gun$", r"^zemin_on$", r"^ir_alici_on$",
        r"^shield_(plate|rails|arm|servo)$", r"^park_F[1-4]$", r"^zone_F$", r"^burun_dikme$",
        r"^vida_(on|zonef|kamon|kalkan|irtabanca|zemin_on|park_F\d)_\d+$", r"^kb_on_", r"^fis_on_", r"^klips_on_\d+$", r"^kanal_on$"]),
    ("M-BURUN", "Burun paneli (teşhis)", "nose_panel", "M-ON", [
        r"^nose_panel$", r"^nose_panel_port$", r"^burun_karti$", r"^vida_burun_\d+$"]),
    ("M-YAN_L", "Yan modül L", "carrier_side_L", "M-ISKELET", [
        r"^carrier_side_L$", r"^cob_side_L$", r"^led_(gill|sill)_L$", r"^park_S[FR]L$", r"^yan_karti_L$", r"^vida_(yan_L|park_S[FR]L)_\d+$", r"^kb_yan_L_Y", r"^fis_yan_L_", r"^klips_yan_L_\d+$", r"^yan_(kamera|yuva|kapak)_L$", r"^vida_yankam_L_\d+$"]),      # kamera (istege bagli) yan tasiyicinin yuvasina icten takilir; panel sonra ustune gelir
    ("M-YAN_R", "Yan modül R", "carrier_side_R", "M-ISKELET", [
        r"^carrier_side_R$", r"^cob_side_R$", r"^led_(gill|sill)_R$", r"^park_S[FR]R$", r"^yan_karti_R$", r"^vida_(yan_R|park_S[FR]R)_\d+$", r"^kb_yan_R_Y", r"^fis_yan_R_", r"^klips_yan_R_\d+$", r"^yan_(kamera|yuva|kapak)_R$", r"^vida_yankam_R_\d+$"]),      # kamera (istege bagli) yan tasiyicinin yuvasina icten takilir; panel sonra ustune gelir
    ("M-YUZGEC_L", "Yüzgeç modülü L", "carrier_fin_L", "M-ISKELET", [
        r"^carrier_fin_L$", r"^fin_(servo|horn|rod)_L$",
        r"^vida_yuzgec_L_\d+$", r"^kb_yuzgec_L_", r"^fis_yuzgec_L_", r"^klips_yuzgec_L_\d+$"]),
    ("M-YUZGEC_R", "Yüzgeç modülü R", "carrier_fin_R", "M-ISKELET", [
        r"^carrier_fin_R$", r"^fin_(servo|horn|rod)_R$",
        r"^vida_yuzgec_R_\d+$", r"^kb_yuzgec_R_", r"^fis_yuzgec_R_", r"^klips_yuzgec_R_\d+$"]),
    ("M-KANAT_L", "Yüzgeç takımı L (panelden sonra dıştan)", "finbase_L", "M-YUZGEC_L", [
        r"^fin(base|core|axle|pin)?_L$", r"^led_fin(base)?_L$", r"^fin_fis_L$", r"^vida_kanat_L_\d+$"]),
    ("M-KANAT_R", "Yüzgeç takımı R (panelden sonra dıştan)", "finbase_R", "M-YUZGEC_R", [
        r"^fin(base|core|axle|pin)?_R$", r"^led_fin(base)?_R$", r"^fin_fis_R$", r"^vida_kanat_R_\d+$"]),
    ("M-ARKA", "Arka modül", "carrier_rear", "M-ISKELET", [
        r"^carrier_rear$", r"^cob_rear$", r"^led_tail$", r"^camera_rear$", r"^kam_braket_arka$", r"^park_R[1-4]$", r"^zemin_arka$", r"^ir_alici_arka$",
        r"^airbrake_(servo|horn|clevis|rod)$", r"^charge_port$", r"^port_karti$", r"^sarj_halka$", r"^sensor_T_cikis$", r"^zone_R$", r"^kit_(yuva|tel|anahtar_[AB])$",
        r"^vida_(arka|zoner|port|kamarka|frenservo|zemin_arka|park_R\d)_\d+$", r"^kb_arka_", r"^fis_arka_", r"^klips_arka_\d+$"]),
    ("M-HAVA", "Hava modülü", "fan_govdesi", "M-ISKELET", [
        r"^fan_govdesi$", r"^fan_emis$", r"^filtre_kaseti$", r"^kopru_kanali$", r"^kanal_logo$", r"^on_perde$", r"^hava_conta$", r"^hava_tipa$",
        r"^sensor_T_giris$", r"^rakor_tavan_[LR]$", r"^vida_(hava|sht)_\d+$", r"^kb_hava_", r"^fis_hava_", r"^klips_hava_\d+$"]),
    ("M-KAPUT", "Orta kaput", "body_hood", "M-ISKELET", [
        r"^body_hood$", r"^hinge_tongue_hood$", r"^carrier_hood$", r"^cob_hood$", r"^led_hood$", r"^isik_kaput_ic$", r"^kaput_led_ucu$",
        r"^kb_kaput_", r"^fis_kaput_", r"^klips_kaput_\d+$"]),
    ("ALT-TABAN", "Alt taban", "alt_panel_orta_L", "M-ISKELET", [
        r"^alt_panel_", r"^alt_conta$", r"^alt_drenaj$", r"^vida_alt_\d+$", r"^sensor_su_[LR]$", r"^giris_labirenti_[LR]$",
        r"^cikis_panjuru$", r"^ceki_yuva$", r"^vida_ceki_\d+$", r"^kizak$", r"^vida_kizak_\d+$", r"^tutamak_[LR]$", r"^vida_tutamak_[LR]_\d+$", r"^kb_alt_", r"^fis_alt_"]),
]
# sabit paneller: her biri kendi modulu (tek tek takilir / sokulur). (dugum, ad, ek dugum kaliplari)
PANELLER = [
    ("side_L", "Yan panel L", [r"^yan_kaplama_L$"]), ("side_R", "Yan panel R", [r"^yan_kaplama_R$"]),
    ("haunch_L", "Omuz L", [r"^liner_RL$", r"^pacalik_RL$"]), ("haunch_R", "Omuz R", [r"^liner_RR$", r"^pacalik_RR$"]),
    ("nose_L", "Burun köşesi L", [r"^liner_FL$", r"^pacalik_FL$"]), ("nose_R", "Burun köşesi R", [r"^liner_FR$", r"^pacalik_FR$"]),
    ("bumper_F", "Ön tampon", [r"^cam_glass_front$", r"^win_gun$", r"^tampon_yumusak$", r"^cam_mandal_on_", r"^vida_cam_on_"]),
    ("bumper_FL", "Ön tampon köşesi L", []), ("bumper_FR", "Ön tampon köşesi R", []),
    ("tail_C", "Kuyruk orta", []), ("tail_L", "Kuyruk L", []), ("tail_R", "Kuyruk R", []),
    ("bumper_R", "Arka tampon", []), ("bumper_RL", "Arka tampon köşesi L", []), ("bumper_RR", "Arka tampon köşesi R", []),
]
KAPAKLAR = [
    ("hood_nose", "Burun kaputu", [r"^hinge_tongue_nose$"]), ("deck", "Güverte", [r"^hinge_tongue_deck$", r"^etiket_(yuva|kapak)$", r"^takip_etiketi$", r"^vida_etiket_\d+$"]),
    ("airbrake", "Hava freni", [r"^airbrake_hinge$"]), ("service_R", "Arka servis kapağı", [r"^cam_glass_rear$", r"^cam_mandal_arka_", r"^vida_cam_arka_"]),
    ("charge_flap", "Şarj kapağı", [r"^charge_flap_arm$"]),
]
for _n, _ad, _ek in PANELLER:
    MODULLER.append(("P-" + _n, _ad, "body_" + _n, "M-ISKELET", [r"^body_%s$" % _n, r"^vida_%s_\d+$" % _n] + _ek))
for _n, _ad, _ek in KAPAKLAR:
    MODULLER.append(("K-" + _n, _ad, "body_" + _n, "M-ISKELET", [r"^body_%s$" % _n, r"^vida_%s_\d+$" % _n, r"^miknatis_%s$" % _n] + _ek))

if os.environ.get('BAT_FPV'):                                       # FPV kaput modulu (kit): cam kaputla kalkar, gerisi iskelette kalir
    [m for m in MODULLER if m[0] == 'K-hood_nose'][0][4].append(r"^fpv_cam$")
    MODULLER.append(("M-FPV", "FPV modülü (kit)", "fpv_yatak", "M-ISKELET", [
        r"^fpv_(?!cam$)", r"^vida_fpv_\d+$", r"^kb_fpv_", r"^fis_fpv_"]))

_RX = [(m[0], [re.compile(p) for p in m[4]]) for m in MODULLER]


def modul_of(ad):
    """Dugum adindan modul; hicbiri ya da birden fazlasi tutarsa None / ilk tutan + uyari listesi icin `hepsi`."""
    h = [k for k, rr in _RX if any(r.search(ad) for r in rr)]
    return h[0] if len(h) == 1 else None


def hepsi(ad):
    return [k for k, rr in _RX if any(r.search(ad) for r in rr)]


def moduller_json():
    return {k: {"ad": ad, "taban": tb, "dugum": dg, "baglandigi": bg} for k, ad, tb, bg, dg in MODULLER}


# ---------------- derleme sirasinda toplanan kayitlar ----------------
_T, _F, _K = [], [], []


def sifirla():
    del _T[:], _F[:], _K[:]


def _v(p):
    return [round(float(c), 3) for c in p]


def tutucu(id, tur, parca, karsi, nokta, eksen, olcu="M3x8", asama="arac", **ek):
    """nokta / eksen: (x, s, z) cm. eksen = takma yonu (vidanin ilerledigi yon)."""
    d = {"id": id, "tur": tur, "parca": parca, "karsi": karsi, "nokta": _v(nokta), "eksen": _v(eksen), "olcu": olcu, "asama": asama}
    d.update(ek)
    _T.append(d)
    return d


def fis(ad, a, b, aile, pim, asama="arac", **ek):
    """a / b: (parca, nokta, yon)"""
    d = {"ad": ad, "a": {"parca": a[0], "nokta": _v(a[1]), "yon": _v(a[2])},
         "b": {"parca": b[0], "nokta": _v(b[1]), "yon": _v(b[2])}, "aile": aile, "pim": pim, "asama": asama}
    d.update(ek)
    _F.append(d)
    return d


def kablo(ad, sinif, kanalda, boy_cm, **ek):
    d = {"ad": ad, "sinif": sinif, "kanalda": bool(kanalda), "boy_cm": round(float(boy_cm), 1)}
    d.update(ek)
    _K.append(d)
    return d


def kayit():
    return {"tutucular": list(_T), "fisler": list(_F), "kablolar": list(_K)}


def baglanti(parcalar):
    """parcalar: {modul_adi: {'tutucular': [...], 'fisler': [...], 'kablolar': [...]}} -> § 7 semasi"""
    b = {"_oku": "mimari-tur3.md § 7. Koordinat cm: x sol +, s burundan kuyruga, z yukari (model y = s - 28.8). "
                 "eksen = takma yonu. Her dugum tam bir module aittir (dugum kaliplari).",
         "opsiyon": dict(OPSIYON), "moduller": moduller_json(), "tutucular": [], "fisler": [], "kablolar": []}
    for p in parcalar.values():
        for k in ("tutucular", "fisler", "kablolar"):
            b[k] += p.get(k, [])
    return b


if __name__ == "__main__":
    print(json.dumps(moduller_json(), ensure_ascii=False, indent=1))


# ---------------- son gecis: butun modullerin kayitlarini birlestir, dugum <-> modul esini ve tutunma zincirini denetle ----------------
YAPISIK = (r"^fin_fis_", r"^carrier_hood$", r"^led_", r"^cob_", r"^win_", r"^alt_conta$", r"^hava_conta$", r"^sarj_halka$", r"^liner_", r"^finpin_")
GECME = (r"^kanal_kapak$", r"^filtre_kaseti$", r"^hinge_tongue_", r"^charge_flap_arm$", r"^finbase_", r"^fincore_", r"^finaxle_", r"^insert_",
         r"^airbrake_hinge$", r"^alt_drenaj$", r"^charge_port$")


def son_gecis(nesneler, anchors, yakin=None, mesafe=None):
    """nesneler: {ad: (x, s, z) merkez}. yakin(ad, adaylar) -> (karsi, (x, s, z), mm): en yakin temas. Doner: (baglanti, rapor)."""
    b = baglanti({m: (anchors.get(m) or {}).get('baglanti', {}) for m in anchors if m != 'baglanti' and isinstance(anchors.get(m), dict)})
    rapor = {"modulsuz": [], "cok_modullu": [], "zincirsiz": [], "tutucu_parca_yok": []}
    uye = {}
    for ad in sorted(nesneler):
        h = hepsi(ad)
        if not h:
            rapor["modulsuz"].append(ad)
        elif len(h) > 1:
            rapor["cok_modullu"].append((ad, h))
        else:
            uye.setdefault(h[0], []).append(ad)
    taban = {k: tb for k, ad, tb, bg, dg in MODULLER}
    tutulan = {}
    for t in b["tutucular"]:
        kl = "frame_kulak_" + t["karsi"][6:]                # kulak ayri dugumse ve noktaya daha yakinsa karsi parca odur
        if mesafe is not None and t["karsi"].startswith("frame_") and not t["karsi"].startswith("frame_kulak_") and kl in nesneler:
            if mesafe(kl, t["nokta"]) < mesafe(t["karsi"], t["nokta"]) - 1e-4:
                t["karsi"] = kl
        kp = t["karsi"] if t["karsi"].startswith("frame_kulak_") else kl      # kulaklar baski parcasina gore ekli adlara bolunur (_B, _C, _T0 ...): noktaya en yakini
        if mesafe is not None and t["karsi"].startswith("frame_") and t["karsi"] not in nesneler or t["karsi"] == kl:
            es = [n for n in nesneler if n == kp or re.match(re.escape(kp) + r"_(B|C|K|T[0-3])$", n)]
            if es:
                t["karsi"] = min(es, key=lambda n: mesafe(n, t["nokta"]))
        tutulan.setdefault(t["parca"], []).append(t)
        for uc in ("parca", "karsi"):
            if t[uc] not in nesneler and not t[uc].startswith(("kb_", "klips_")):
                rapor["tutucu_parca_yok"].append((t["id"], uc, t[uc]))

    def ekle(d):
        b["tutucular"].append(d)
        tutulan.setdefault(d["parca"], []).append(d)
    for f in b["fisler"]:                               # fis govdeleri: soketine gecme (kilit tirnagi)
        for uc, harf in (("a", "fis_a"), ("b", "fis_b")):
            nm = f.get(harf)
            nm = nm if nm in nesneler else next((n for n in nesneler if nm and n.startswith(nm + "__")), None)
            if nm:
                f[harf] = nm
                f[uc]["dugum"] = ["^%s$" % nm]
            if nm and nm not in tutulan:
                ekle({"id": "f_" + nm, "tur": "gecme", "parca": nm, "karsi": f[uc]["parca"], "nokta": f[uc]["nokta"], "eksen": [-c for c in f[uc]["yon"]],
                      "olcu": "fis kilidi (%s)" % f.get("aile", ""), "asama": f.get("asama", "arac")})
    for k in b["kablolar"]:                             # kablo: iki ucundaki fis / lehim tutar
        for nm in [n for n in nesneler if n.startswith("kb_") and any(re.search(p, n) for p in (k.get("dugum") or []))]:
            if nm not in tutulan:
                ff = next((f for f in b["fisler"] if f["ad"] == k["ad"]), None) or {}
                fa = ff.get("a") or {}
                fa_ad, uc_ad = ff.get("fis_a"), k.get("a")
                if re.match(r"^kb_%s_%s_\d+(__\w+)?$" % (re.escape(k.get("modul_grup", "")), re.escape(k["ad"])), nm):      # bolunmus kablonun sonraki parcasi B ucundaki fise bagli
                    fa, fa_ad, uc_ad = ff.get("b") or {}, ff.get("fis_b"), k.get("b")
                ekle({"id": "kb_" + nm[3:], "tur": "gecme", "parca": nm, "karsi": (fa_ad if fa_ad in nesneler else None) or fa.get("parca") or uc_ad or "", "nokta": list(fa.get("nokta") or nesneler[nm]), "eksen": [0, 0, -1],
                      "olcu": "iki ucundan fisli / lehimli", "asama": "tezgah" if k["sinif"] == "modul" else "arac"})
    HAFIF = ("vida_", "kb_", "fis_", "klips_", "park_klips_")
    govdeler = [a for a in nesneler if not a.startswith(HAFIF)]
    if yakin is not None:                               # kayitli tutucularin karsi parcasi / noktasi: olculen temasla duzelt
        for t in list(b["tutucular"]):
            pa, kr = t["parca"], t["karsi"]
            if pa not in nesneler:
                continue
            if t["id"].startswith(("f_", "kb_")):        # fis / kablo: ayni parcalar, nokta gercek temasa; kablo kendi fislerinden degdigine baglanir
                kendi = [n for n in nesneler if n.startswith("fis_" + pa[3:].split("__")[0] + "_")] if pa.startswith("kb_") else []
                for g in [kr] + kendi:
                    r_ = yakin(pa, [g]) if g in nesneler else None
                    if r_ is not None and r_[2] <= .3:
                        t["karsi"], t["nokta"] = g, [round(c, 2) for c in r_[1]]
                        break
                continue
            r_ = yakin(pa, [kr]) if kr in nesneler else None
            if r_ is not None and t["tur"] in ("yapistirma", "gecme") and max(mesafe(pa, t["nokta"]), mesafe(kr, t["nokta"])) > .3:
                t["nokta"] = [round(c, 2) for c in r_[1]]
            if r_ is not None and r_[2] <= .3:
                continue
            if pa.startswith(("klips_", "park_klips_")):
                ad_ = [g for g in govdeler if g != pa]
            elif pa.startswith("frame_kulak_"):
                ad_ = [g for g in govdeler if g.startswith("frame_") and g != pa]
            elif t["tur"] == "vida":
                ad_ = [g for g in govdeler if g != pa and mesafe(g, t["nokta"]) < .06]
            else:
                continue
            en = None
            for g in ad_:
                q_ = yakin(pa, [g])
                if q_ is not None and (en is None or q_[2] < en[2]):
                    en = q_
            if en is not None and (r_ is None or en[2] < r_[2] - .01):
                t["karsi"] = en[0]
                if t["tur"] != "vida":
                    t["nokta"] = [round(c, 2) for c in en[1]]
    for mk, adlar in uye.items():                       # kayitsiz parcalar: tabandan baslayarak en yakin TAKILI parcaya baglanir (zincir tabana ulasir)
        tb = taban.get(mk)
        bekleyen = {}
        for ad in adlar:
            if ad == tb or ad in tutulan or ad.startswith("vida_"):
                continue
            if mk == "M-SASI":
                bekleyen[ad] = ("vida", "sasi kiti (fabrikada monte gelir)", "hazir")
            elif any(re.search(p, ad) for p in YAPISIK):
                bekleyen[ad] = ("yapistirma", "yapiskan bant / yuva", "tezgah")
            elif any(re.search(p, ad) for p in GECME):
                bekleyen[ad] = ("gecme", "siki gecme / tirnak", "tezgah")
            else:
                rapor["zincirsiz"].append((mk, ad))
        takili = [a for a in adlar if a not in bekleyen and not a.startswith(HAFIF) and a != "burun_dayama"]      # dayama kite sonradan takilir: kit parcasi ona baglanmaz
        if tb in nesneler and tb not in takili:
            takili.insert(0, tb)
        while bekleyen:
            en = None
            for ad in sorted(bekleyen):
                r_ = yakin(ad, takili) if yakin is not None and takili else None
                mm_ = r_[2] if r_ is not None else 99.0
                if en is None or mm_ < en[1]:
                    en = (ad, mm_, r_)
                if mm_ <= .3:
                    break
            ad, mm_, r_ = en
            tur, olcu, asama = bekleyen.pop(ad)
            kr, nk = (r_[0], r_[1]) if r_ is not None else (tb if tb in nesneler else "", nesneler[ad])
            d = {"id": {"yapistirma": "y_", "gecme": "g_", "vida": "kit_"}[tur] + ad, "tur": tur, "parca": ad, "karsi": kr, "nokta": [round(c, 2) for c in nk],
                 "eksen": [0, 0, -1], "olcu": olcu, "asama": asama}
            if r_ is not None:
                d["aralik_mm"] = round(mm_, 2)
            ekle(d)
            if not ad.startswith(HAFIF):
                takili.append(ad)
    for t in b["tutucular"]:                            # vida: 'nokta' = bas oturma yuzu (tornavidanin degdigi yer), 'arayuz' = iki parcanin birlestigi nokta
        if t["tur"] == "vida" and t.get("t_cm") and "arayuz" not in t:
            e_ = t["eksen"]
            n_ = sum(c * c for c in e_) ** .5 or 1.0
            t["arayuz"] = list(t["nokta"])
            t["nokta"] = [round(t["nokta"][i] - e_[i] / n_ * t["t_cm"], 3) for i in range(3)]
    rapor["bagsiz_modul"] = []
    mod_of = {a: mk for mk, adlar in uye.items() for a in adlar}
    for mk, adlar in uye.items():                       # modulun disariya tutucusu: menteseli kapak -> iskelet yuvasi, pil -> cirt bant; digerleri raporlanir
        if any(mod_of.get(t["karsi"], mk) != mk for a in adlar if not a.startswith(HAFIF) for t in tutulan.get(a, [])) or \
           any(t["karsi"] in adlar and mod_of.get(t["parca"], mk) != mk and not t["parca"].startswith(HAFIF) for t in b["tutucular"]):
            continue
        dil = [a for a in adlar if a.startswith("hinge_tongue_")]
        kok_ = dil[0] if dil else taban.get(mk) if taban.get(mk) in nesneler else None
        if yakin is None or kok_ is None or not (dil or mk == "PIL"):
            if mk not in ("M-SASI",):
                rapor["bagsiz_modul"].append(mk)
            continue
        en = None
        for g_ in govdeler:
            if g_ in adlar or (dil and not g_.startswith("frame_")) or (mk == "PIL" and mod_of.get(g_) != "M-SASI"):
                continue
            q_ = yakin(kok_, [g_])
            if q_ is not None and (en is None or q_[2] < en[2]):
                en = q_
        if en is None:
            rapor["bagsiz_modul"].append(mk)
            continue
        ek_ = {}
        if dil:                                         # gercek donme ekseni: derz cizgisindeki SANAL eksen (yay dil onun cevresinde kayar), acilma acisi MECH'ten
            import ortak as o
            ad_ = {"hinge_tongue_hood": "hood_mid", "hinge_tongue_deck": "hood_deck", "hinge_tongue_nose": "hood_nose"}.get(kok_)
            if ad_:
                pv_, dv_ = o.lid_axis(ad_)
                aci_ = o.MECH["hood_nose"]["angle"] if ad_ == "hood_nose" else o.MECH["service_v"]["hood" if ad_ == "hood_mid" else "deck"]
                ek_ = dict(eksen_nokta=[0.0, round(o.s_of(pv_), 3), round(pv_.z, 3)], eksen_yon=[round(c, 3) for c in dv_], aci_derece=aci_)
        ekle({"id": ("m_" if dil else "c_") + kok_, "tur": "mentese" if dil else "gecme", "parca": kok_, "karsi": en[0], "nokta": [round(c, 2) for c in en[1]],
              "eksen": [1, 0, 0] if dil else [0, 0, -1], "olcu": "sanal eksenli yay dil: iskelet yanaklarindaki iki makarada kayar" if dil else "cirt bant (2 x 20 mm)", "asama": "arac", "aralik_mm": round(en[2], 2), **ek_})
    for mk in b["moduller"]:
        b["moduller"][mk]["uyeler"] = sorted(uye.get(mk, []))
    b["_denetim"] = {k: len(v) for k, v in rapor.items()}
    return b, rapor


def moduller_json_yaz(b, yol):
    d = dict(b)
    d["_durum"] = "gercek (derlemeden): out/anchors.json -> baglanti ile ayni"
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
