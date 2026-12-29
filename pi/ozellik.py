# -*- coding: utf-8 -*-
"""Özellik listesi: seçili araçta hangi özellik var, olmayanın hangi parçası eksik (../beyin.md).

Yalnız profildeki donanımdan çıkar, canlı sağlıktan değil: takılı ama susan parça burada "var" görünür, arızası telemetridedir.
Karşılama mesajında gider ("arac" anahtarı); ekranlar yalnız açık olanları çizer."""
import math

from arac import ZIFYR


def _yon(cfg, yon):
    """O yöne bakan park sensörü takılı mı (takılı kitin kapattığı yön sayılmaz)? Açı kuralı zifyr.park_group ile aynıdır."""
    if yon in {"hiz": ("arka",), "gizlilik": ("on", "arka")}.get(cfg["kit"], ()):
        return False
    c = [math.cos(math.radians(u["a"])) for u in cfg["sonars"]]
    return any(x >= 0.5 if yon == "on" else x <= -0.5 if yon == "arka" else abs(x) < 0.5 for x in c)


# parça: (ekranda görünen adı, takılı mı)
PARCA = {
    "surus": ("sürüş kartı", lambda c: c["drive"] == "tank" or c["drive"] == "car" and "M" in c["donanim"]["kartlar"]),
    "fan": ("kart fanı", lambda c: {"F", "R"} <= set(c["donanim"]["kartlar"])),      # fanlar gövdenin kart kutularındadır
    "on_kart": ("ön kart", lambda c: "F" in c["donanim"]["kartlar"]),
    "arka_kart": ("arka kart", lambda c: "R" in c["donanim"]["kartlar"]),
    "on_mesafe": ("ön mesafe sensörü", lambda c: _yon(c, "on")),
    "arka_mesafe": ("arka mesafe sensörü", lambda c: _yon(c, "arka")),
    "yan_mesafe": ("yan mesafe sensörü", lambda c: _yon(c, "yan")),
    "mesafe": ("mesafe sensörü", lambda c: any(_yon(c, y) for y in ("on", "arka", "yan"))),
    "teker": ("teker hızı sensörü", lambda c: c["donanim"]["teker_hizi"]),
    "on_kamera": ("ön kamera", lambda c: c["donanim"]["kamera"]["on"]),
    "arka_kamera": ("arka kamera", lambda c: c["donanim"]["kamera"]["arka"] and bool(c["rear_camera"])),
    "kamera": ("ön ya da arka kamera", lambda c: PARCA["on_kamera"][1](c) or PARCA["arka_kamera"][1](c)),
    "yan_kamera": ("yan kamera", lambda c: c["opsiyon"].get("yan_kamera", False)),
    "fpv_kaput": ("FPV kaputu", lambda c: c["opsiyon"].get("fpv_kaput", False)),
    "arka_goz": ("arka kamera ya da arka mesafe sensörü", lambda c: PARCA["arka_kamera"][1](c) or _yon(c, "arka")),
    "imu": ("hareket sensörü", lambda c: c["donanim"]["imu"]),
    "gps": ("GPS", lambda c: c["donanim"]["gps"]),
    "pil": ("pil ölçümü", lambda c: c["donanim"]["pil_olcumu"]),
    "sarj": ("şarj girişi", lambda c: c["donanim"]["sarj"]),
    "far": ("far", lambda c: "far" in c["donanim"]["isik"]),
    "fren_isigi": ("fren ışığı", lambda c: "fren" in c["donanim"]["isik"]),
    "sinyal": ("sinyal ışığı", lambda c: "sinyal" in c["donanim"]["isik"]),
    "geri_lambasi": ("geri lambası", lambda c: "geri" in c["donanim"]["isik"]),
    "serit": ("ışık şeridi", lambda c: "serit" in c["donanim"]["isik"]),
    "hoparlor": ("hoparlör", lambda c: c["opsiyon"].get("ses", False)),
    "dusme": ("düşme sensörü", lambda c: c["opsiyon"].get("dusme", False)),
    "yuzgec": ("yüzgeç servosu", lambda c: c["opsiyon"].get("yuzgec_servo", False)),
    "hava_freni": ("hava freni servosu", lambda c: c["opsiyon"].get("hava_freni", False)),
    "kalkan": ("burun kalkanı servosu", lambda c: c["opsiyon"].get("kalkan", False)),
    "sarj_kapak": ("şarj kapağı servosu", lambda c: c["opsiyon"].get("sarj_kapak_servo", False)),
    "kapak_algi": ("kapak sensörü", lambda c: c["opsiyon"].get("kapak_algi", False)),
    "servo_akimi": ("servo akım sensörü", lambda c: bool((c.get("koruma") or {}).get("servo_akimi", {}).get("takili"))),
    "radyo": ("ön kartta oyun yazılımı", lambda c: "F" in c["donanim"]["kartlar"] and bool((c.get("kapisma") or {}).get("radyo"))),
    "ir_alici": ("kızılötesi alıcı", lambda c: bool((c.get("kapisma") or {}).get("ir_alici"))),
    "su": ("su sensörü", lambda c: c["opsiyon"].get("su", False)),
}
ALGI = ("surus", "on_mesafe", "teker")                       # bunlar yoksa gaz tavanı düşük, turbo kapalı (Pilot.algisiz)
# özellik: gereken parçalar
GEREK = {
    "surus": ("surus",), "hiz_kipleri": ALGI, "turbo": ALGI, "karakter": ("surus",), "misafir": ("surus",), "surus_pini": ("surus",), "surucu_tanima": ("surus",),
    "hiz_olcumu": ("teker",), "kilometre": ("teker",), "performans": ALGI, "hiz_sabitleme": ALGI,
    "otomatik_fren": ALGI, "geri_asistani": ("surus", "arka_mesafe"), "park_sensorleri": ("mesafe",),
    "yan_uyari": ("surus", "yan_mesafe"), "park_modu": ("surus", "arka_goz"), "dusme": ("surus", "dusme"),
    "viraj_siniri": ("surus",), "gaz_birakma": ("surus", "teker"), "enerji_butcesi": ("surus", "teker"), "surucu_dengesi": ("surus",),
    "savrulma_duzeltme": ("surus", "teker", "imu"), "kalkis_kipi": (*ALGI, "imu"), "kayma_kontrolu": ("surus", "teker", "imu"), "kayma_puani": ("surus", "teker", "imu"),
    "kendi_karakteri": ("surus",), "g_cemberi": ("surus", "imu"), "kit_davranisi": ("surus", "arka_kart"),
    "slalom": ("surus", "on_kamera", "teker"), "sarsinti_haritasi": ("surus", "teker", "imu"), "metre_enerji": ("surus", "teker", "pil"),
    "geri_iz": ("surus", "teker", "imu", "arka_mesafe", "dusme"),
    "on_kamera": ("on_kamera",), "arka_kamera": ("arka_kamera",), "dikiz_ayna": ("arka_kamera",), "yan_ayna": ("yan_kamera",), "koltuk_kamerasi": ("fpv_kaput",), "nesne_tanima": ("on_kamera",), "canli_tavan": ("surus", "on_kamera"), "foto": ("on_kamera",), "an_sakla": ("on_kamera",), "park_atlama": ("kamera",), "yol_video": ("on_kamera", "teker"), "isik_yazi": ("surus", "teker", "serit"), "bahce": ("surus", "on_kamera"), "alt_bakis": ("surus", "on_kamera", "far"),
    "akici_video": ("surus", "on_kamera"), "video_sabitleme": ("on_kamera", "imu"), "takip_cekimi": (*ALGI, "on_kamera"), "an_yakala": ("surus", "on_kamera", "teker", "imu"),
    "gizlilik": ("kamera",), "cekim_hareketi": (*ALGI, "on_kamera"), "hayvan_turu": (*ALGI, "on_kamera"),
    "kara_kutu": (),
    "olcum_kaydi": ("surus",), "zemin_olcumu": (*ALGI, "imu"), "pil_sagligi": ("pil",), "titresim_izi": ("surus", "teker", "imu"),
    "yuvarlanma": ("surus", "teker"), "park_sinama": ("mesafe",), "kayit_sagligi": (), "guvenlik_gunlugu": (), "kurulum_denetimi": (),
    "sogutma_egilimi": ("fan",), "servo_sagligi": ("surus", "servo_akimi"), "lastik_asinmasi": ("surus", "teker", "gps"), "ariza_raporu": (), "parca_foto": (), "hayat_defteri": ("surus",),
    "viraj_kocu": ("surus", "on_kamera", "teker"),      # tur sayacına dayanır
    "isaret_tanima": ("on_kamera",), "tur_sayaci": ("on_kamera", "teker"), "takip": (*ALGI, "on_kamera"), "cizgi_takibi": (*ALGI, "on_kamera"),
    "kalkis_isigi": ("surus", "teker"), "isaret_avi": ("surus", "on_kamera"),
    "isaret_park": (*ALGI, "on_kamera"), "levha": ("surus", "teker", "on_kamera"), "oda_konumu": ("surus", "teker", "on_kamera"), "kamera_ayari": ("on_kamera",),
    "pit_duragi": ("surus", "teker", "on_kamera"), "sanal_pist": ("surus", "teker", "on_kamera"), "tur_rakibi": ("on_kamera", "teker"), "pit_ekrani": (), "yaris_bayragi": ("surus", "teker", "imu", "serit"),
    "arac_gorusu": ("surus", "mesafe"), "cikis_oku": ALGI,
    "yasak_bolge": ("surus", "teker", "on_kamera"), "hareketli_engel": ("mesafe", "teker"), "mesafe_koruma": ALGI, "konvoy": ALGI, "gezinti": (*ALGI, "yan_mesafe"), "engelden_gecme": (*ALGI, "yan_mesafe", "arka_mesafe", "imu"),
    "rota": (*ALGI, "on_kamera", "imu"), "yer_park": (*ALGI, "arka_mesafe", "yan_mesafe", "imu"), "oda_izi": ("surus", "teker", "mesafe", "imu"), "pist_mimari": ("surus", "teker", "mesafe", "imu"),
    "garaj_yanas": (*ALGI, "arka_mesafe", "yan_mesafe", "imu", "arka_kamera"),      # garaj-sozlesme.md
    "zemin_tani": ("surus", "teker", "imu"), "sallan": (*ALGI, "arka_mesafe", "imu", "pil"), "gecit": ("surus", "on_kamera"), "gel": (*ALGI, "on_kamera", "imu"), "yokus_uyari": ("surus", "teker", "imu"),
    "far": ("far",), "otomatik_far": ("far", "on_kamera"), "fren_isigi": ("fren_isigi",), "sinyal": ("sinyal",), "elle_sinyal": ("surus", "sinyal"), "dortlu": ("sinyal",), "geri_isigi": ("geri_lambasi",),
    "isik_efektleri": ("serit",), "kendi_isigi": ("surus", "serit"), "pil_isigi": ("serit", "pil"), "arac_adi": ("serit",), "ruh_hali": ("surus", "serit"), "isik_paketi": ("serit",), "kamp": ("serit", "pil"), "gosteri": ("serit",), "karsilama_isigi": ("serit",), "viraj_fari": ("surus", "serit"),
    "konum": ("gps",), "sinir": ("surus", "gps"), "egim": ("imu",), "devrilme": ("surus", "imu"), "carpma_kontrol": ("surus", "imu"), "duz_gitme": ("surus", "imu"),
    "park_alarmi": ("imu",), "nobet": ("imu", "pil"),
    "pil": ("pil",), "kalan_sure": ("pil",), "akim_koruma": ("surus", "pil"), "sarj": ("sarj", "pil"),
    "ses": ("hoparlor",), "motor_sesi": ("hoparlor", "surus"), "yapay_vites": ("hoparlor", "surus"), "yavas_ses": ("hoparlor", "surus"), "korna": ("hoparlor",), "nobet_alarmi": ("hoparlor", "imu", "pil"), "bas_konus": ("hoparlor",),
    "muzik_isigi": ("serit",), "nisan": ("on_kart",), "kizilotesi": ("on_kart",), "ekran": ("on_kart",),
    "yuzgec": ("surus", "yuzgec"), "hava_freni": ("surus", "hava_freni"), "kalkan": ("surus", "kalkan"), "sarj_kapagi": ("sarj", "sarj_kapak"),
    # iki araçlı oyunlar ve yol kutuları (../kapisma.md)
    "kablosuz_stop": ("surus", "radyo"), "arac_haberi": ("surus", "radyo"), "trafik_isigi": ("surus", "radyo"), "atis_talimi": ("on_kart", "radyo"),
    "bitis_kapisi": ("surus", "radyo"), "duello": ("surus", "radyo", "ir_alici"), "pist_gucleri": ("surus", "on_kamera"), "yakalamaca": ("surus", "on_kamera"),
    "operasyon_kipi": ("surus", "on_kamera"), "murettebat_kipi": ("surus",), "sonar_gorusu": (*ALGI, "arka_mesafe", "yan_mesafe"),      # ../operasyon.md
    "yavas_tepki": ("surus",), "anahtar_surus": ALGI, "bas_surus": ALGI, "sesli_komut": (), "serbest_komut": (), "rutinler": (),      # ../erisim.md
    "kapak_algilama": ("kapak_algi",), "su_algilama": ("su",),
    "gosterge_gorunumleri": ("surus",),
    "ruya_kipi": ("surus", "teker", "imu"), "gercek_boy": (),      # biri bilgisayarda, öbürü telefonda çalışır (../ruya.md)
    "ev_baglantisi": (), "disari_izleme": ("imu", "pil"), "canli_ikiz": ("surus", "teker", "imu"), "kaydi_surdur": ("surus", "teker", "imu"),      # ../ev.md
    "kilit_ekrani": (), "saat": (), "ic_gorunum": (), "ev_tarama": (),      # telefonda ve saatte çalışır (../ev.md)
    "blok_kodlama": (*ALGI, "imu"), "komut_kartlari": (*ALGI, "imu", "on_kamera"), "ariza_oyunu": (), "sinif_modu": (*ALGI, "imu"), "surus_dersleri": ("surus", "teker", "imu"), "ros_koprusu": ("surus",),      # ../egitim.md
    "sesli_uyari": ("surus",), "yaris_muhendisi": ("on_kamera", "teker"), "belge_arama": (), "agda_bulma": (), "kisayol": (), "sanal_garaj": (), "kaplama_studyosu": (),      # ../sanal-garaj.md; ilk üçü telefonda çalışır (../sesli-uyarilar.md)
}


# Telefondan ya da koldan gelen istek: gereken özellik. Kapalıysa istek uygulanmaz (ekran gizlese de sunucu kendi denetler).
# Burada olmayan her istek her araçta geçer: STOP (lock), bakım modu, ping, okuma istekleri, "kapat" ve "durdur" anlamındakiler.
ISTEK = {
    "power": "surus", "escRetry": "surus", "titresim": "surus", "karakter": "karakter", "mode": "hiz_kipleri", "cruise": "hiz_sabitleme",
    "assist": "otomatik_fren", "park": "park_modu", "head": "far", "leds": "isik_efektleri", "sound": "ses", "korna": "korna", "aim": "nisan", "fire": "kizilotesi",
    "saha.haber": "arac_haberi", "saha.isik": "trafik_isigi", "saha.talimBasla": "atis_talimi", "saha.duello": "duello", "saha.stopKip": "kablosuz_stop",
    "erisim.anahtarBas": "anahtar_surus", "erisim.basBas": "bas_surus", "erisim.tepki": "yavas_tepki", "erisim.serbest": "serbest_komut", "erisim.komut": "sesli_komut", "erisim.rutin": "rutinler",
    "operasyon.basla": "operasyon_kipi", "sonar.ac": "sonar_gorusu", "goz.tanima": "nesne_tanima", "goz.tavan": "canli_tavan",
    "saha.arka": "yakalamaca", "chargeLimit": "sarj", "chargeSim": "sarj", "chargeFlap": "sarj_kapagi", "track": "konum",
    "kumanda.profil_sec": "karakter", "kumanda.profil_ekle": "karakter", "kumanda.profil_kaydet": "karakter", "kumanda.hassasiyet": "surus", "kumanda.tani": "surucu_tanima", "kumanda.tani_kol": "surucu_tanima",
    "kumanda.kol_ata": "surus", "kumanda.kol_varsayilan": "surus", "kumanda.yakala": "surus",
    "konfor.sabit": "hiz_sabitleme", "konfor.far": "otomatik_far", "konfor.selam": "karsilama_isigi", "konfor.gercek": "elle_sinyal", "konfor.sinyal": "elle_sinyal", "konfor.dortlu": "dortlu", "konfor.selektor": "far", "konfor.olcum.basla": "performans", "konfor.foto.cek": "foto",
    "isaret.takipBas": "takip", "isaret.takipAc": "takip", "isaret.cizgiBas": "cizgi_takibi", "isaret.cizgiAc": "cizgi_takibi", "isaret.turAc": "tur_sayaci", "geriIz.bas": "geri_iz",
    "isaret.kalkisBasla": "kalkis_isigi", "isaret.avBasla": "isaret_avi", "isaret.bolumAyar": "tur_sayaci",
    "konum.baslangic": "konum", "konum.baslangic_geri": "konum", "konum.sinir": "sinir", "konum.tepe": "egim", "konum.duz_gitme": "duz_gitme",
    "konum.orta_ogren": "duz_gitme", "konum.orta_sifirla": "duz_gitme", "konum.orta_geri": "duz_gitme", "konum.park_alarmi": "park_alarmi",
    "nobet": "nobet", "davet": "misafir", "cekim.yol": "yol_video", "cekim.yazi": "isik_yazi", "cekim.bahce": "bahce", "cekim.alt": "alt_bakis", "cekim.video": "akici_video", "cekim.yakala": "an_yakala", "cekim.takip": "takip_cekimi", "cekimHareket.bas": "cekim_hareketi",
    "otonom.parkBas": "isaret_park", "otonom.levha": "levha", "otonom.odaOgren": "oda_konumu", "otonom.kameraOlc": "kamera_ayari",
    "ses.duzey": "ses", "ses.motor": "motor_sesi", "ses.paket": "motor_sesi", "ses.vites": "yapay_vites", "ses.vitesSes": "motor_sesi", "ses.yol": "motor_sesi", "ses.gazVer": "motor_sesi", "ses.yavas": "yavas_ses", "ses.misafir": "korna", "ses.cal": "korna",
    "ses.alarm": "nobet_alarmi", "ses.alarmDene": "nobet_alarmi", "ses.konus": "bas_konus", "isik.muzikAc": "muzik_isigi", "isik.muzik": "muzik_isigi",
    "asistan.gezintiBas": "gezinti", "asistan.rotaBas": "rota", "asistan.rotaOgret": "rota", "asistan.yerParkBas": "yer_park", "asistan.yasakEkle": "yasak_bolge",
    "asistan.mesafe": "mesafe_koruma", "asistan.engelGec": "engelden_gecme", "asistan.konvoy": "konvoy", "asistan.konvoyKod": "konvoy", "asistan.izBasla": "oda_izi", "asistan.pistCiz": "pist_mimari",
    "garaj.girBas": "garaj_yanas", "garaj.cikBas": "garaj_yanas", "garaj.onayla": "garaj_yanas", "garaj.esles": "garaj_yanas",
    "asistan.sallanBas": "sallan", "asistan.gelBas": "gel", "asistan.gecitOlc": "gecit", "asistan.zeminOgren": "zemin_tani",
    "isik.pil": "pil_isigi", "isik.ad": "arac_adi", "isik.ruh": "ruh_hali", "isik.kamp": "kamp", "isik.gosteriYukle": "gosteri", "isik.gosteriBasla": "gosteri", "isik.paket": "isik_paketi", "isik.paketEkle": "isik_paketi", "isik.sarjIsik": "isik_paketi",
}
ALT = {"kumanda": "ne", "konfor": "ne", "isaret": "is", "geriIz": "is", "konum": "ne", "isik": "is", "otonom": "is", "ses": "is", "cekimHareket": "is", "asistan": "is", "saha": "is", "operasyon": "is", "sonar": "is", "goz": "is", "erisim": "is", "garaj": "is"}      # bu iletilerde asıl istek ikinci alandadır


def istek(tur, d=None):
    """İletinin gerektirdiği özellik ya da None (her araçta geçer)."""
    if not isinstance(tur, str):
        return None
    if tur in ALT and isinstance(d, dict):
        ek = d.get(ALT[tur])
        return ISTEK.get(f"{tur}.{ek}") or ISTEK.get(f"{tur}.{ek}.{d.get('is')}")
    return ISTEK.get(tur)


def ret(liste, tur, d=None):
    """liste: ozellikler(cfg). Dönüş: istek bu araçta uygulanmayacaksa ekranda gösterilecek cümle, yoksa None."""
    o = istek(tur, d)
    if o is None or liste[o]["acik"]:
        return None
    return "Bu araçta yok, eksik parça: " + ", ".join(liste[o]["eksik"])


def ozellikler(cfg):
    """Dönüş: {özellik: {"acik": bool, "eksik": [takılı olmayan parçaların adı]}}"""
    yok = {k: ad for k, (ad, takili) in PARCA.items() if not takili(cfg)}
    return {o: {"acik": not (e := [yok[g] for g in gerek if g in yok]), "eksik": e} for o, gerek in GEREK.items()}


def acik(cfg, *adlar):
    """Ek sayfalar için {özellik: açık mı} (konum.js, bakim.js); ana panel hepsini karşılama mesajından alır."""
    o = ozellikler(cfg)
    return {a: o[a]["acik"] for a in adlar}


def ozet(cfg):
    """Karşılama mesajındaki "arac" anahtarı. kartlar ve hucre: Tanılama ve Şarj sayfaları yalnız takılı olanı çizsin."""
    return {"profil": cfg.get("arac", ZIFYR), **{k: cfg["kimlik"][k] for k in ("ad", "sinif", "olcek")}, "kartlar": list(cfg["donanim"]["kartlar"]),
            "hucre": cfg["battery_cells"], "ozellik": ozellikler(cfg)}
