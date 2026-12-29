# -*- coding: utf-8 -*-
"""Araç profili: araclar/<ad>.json. Zifyr aracın beynidir; bir aracı ötekinden ayıran her şey profildedir (../beyin.md).

Öncelik: DEFAULTS < profil < config.json. config.json yalnız kullanıcı seçimlerini tutar ve "arac" ile profili seçer.
Eski config.json'da araca özel bölümler durabilir: yalnız Zifyr için geçerlidir, başka araç seçilirse sunucu açılmaz
(bir aracın ölçüsü ötekine karışmasın). Standart kütüphaneden başka şey istemez: install.sh ve elektrik/denetim.py de kullanır."""
import json
import re
from pathlib import Path

import beyin_bagi
import isik_sade

HERE = Path(__file__).resolve().parent
ZIFYR = "zifyr"
KLASOR = "araclar"
AD = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
KARTLAR = ("F", "M", "R")
ISIKLAR = ("far", "fren", "sinyal", "geri", "serit")         # serit: 288 piksel, efektler; ötekiler tek kartta da çalışır (isik_sade.py)
SINIFLAR = ("A", "B", "C", "tam")
# Araçtan araca değişenler. "a.b": yalnız o alt anahtar araca özeldir, bölümün kalanı kullanıcı ayarıdır.
ARACA_OZEL = (
    "kimlik", "donanim", "opsiyon", "kapisma", "olculdu", "kit", "akim_koruma", "cutoff_cell_v", "low_cell_v", "dip_cell_v", "battery_stop_s",
    "battery_temp_stop_c", "battery_cells", "battery_mah", "pil_sure", "esc_ac", "drive", "reverse_limit", "steer_center_us",
    "steer_range_us", "steer_left_us", "steer_right_us", "steer_invert", "esc_neutral_us", "esc_range_us", "esc_invert",
    "pca_address", "pca_channels", "i2c_bus", "ina_address", "power_sensor", "shunt_ohm", "leds", "isik_cikis", "can", "sonars", "park_sensors",
    "geometry", "assist", "airbrake", "camera", "usb_device", "usb_copy", "rear_camera", "rear_flip", "yan_kamera", "fpv_kamera", "ag_kamera", "park", "esp32", "nav", "tank",
    "dusme", "hareket", "direksiyon_orta", "koruma.guc_karti", "koruma.isi", "koruma.servo_akimi", "koruma.kacak", "konfor.cizgi", "karakter.ayar", "isaret.kamera", "kurulum")
GENEL = ("modes", "default_mode", "boost_extra", "steer_expo", "steer_speed_reduction", "steer_speed_kaynak", "lights", "power", "bakim", "karakter", "kumanda",
         "konfor", "sound", "volume", "koruma", "kayit", "olcum_kaydi", "konum", "isaret", "nobet", "arka_goz", "nesne", "kol_sessizlik_s")
OLCULER = {"wheelbase_m": (0.05, 1.0), "front_m": (0.05, 1.5), "rear_m": (0.0, 1.0), "half_width_m": (0.03, 0.6), "body_half_m": (0.03, 0.5),
           "max_steer_deg": (5, 60), "v_full_mps": (0.5, 40)}
BOS_DONANIM = {"kartlar": [], "kamera": {"on": False, "arka": False}, "teker_hizi": False, "imu": False, "gps": False,
               "pil_olcumu": False, "sarj": False, "isik": []}


def ad_denetle(ad):
    """Profil adı dosya yoluna girer: yalnız küçük harf, rakam ve tire."""
    if not isinstance(ad, str) or not AD.fullmatch(ad):
        raise ValueError(f"Araç adı geçersiz: {ad!r}. Yalnız küçük harf (a-z), rakam ve tire olabilir, en çok 40 karakter")
    return ad


def oku(yol):
    try:
        d = json.loads(Path(yol).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{Path(yol).name} okunamadı: {exc.lineno}. satırda yazım hatası ({exc.msg})") from None
    if not isinstance(d, dict):
        raise ValueError(f"{Path(yol).name}: en dışta {{ }} olmalı")
    return d


def klasorler(config=None):
    """Önce config.json'un yanındaki araclar/, sonra yazılımla gelen."""
    out = [Path(config).resolve().parent / KLASOR] if config else []
    return out + [HERE / KLASOR] * (HERE / KLASOR not in out)


def profil_yolu(ad, config=None):
    ad_denetle(ad)
    return next((k / f"{ad}.json" for k in klasorler(config) if (k / f"{ad}.json").is_file()), None)


def liste(config=None):
    return sorted({p.stem for k in klasorler(config) for p in k.glob("*.json") if AD.fullmatch(p.stem)})


def _bak(d, yol):
    for k in yol.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def araca_ozel(user):
    """config.json'daki araca özel bölümler (boş {} sayılmaz)."""
    return [y for y in ARACA_OZEL if _bak(user, y) not in (None, {})]


def sec(user, config=None, arac=None):
    """Dönüş: (ad, profil sözlüğü, profilin yolu ya da None). arac: --arac bayrağı, config.json'daki "arac"ı ezer."""
    ad = ad_denetle(arac if arac is not None else user.get("arac", ZIFYR))
    yol = profil_yolu(ad, config)
    if yol is None and ad != ZIFYR:
        raise ValueError(f"Araç profili yok: {KLASOR}/{ad}.json. Var olanlar: {', '.join(liste(config)) or 'hiçbiri'}")
    if ad != ZIFYR and (k := araca_ozel(user)):
        raise ValueError(f"config.json'da araca özel bölümler var: {', '.join(k)}. Seçilen araç {ad!r}; bunlar başka araca ait olabilir. "
                         f"{ad!r} içinse {KLASOR}/{ad}.json dosyasına taşı, değilse config.json'dan sil")
    p = oku(yol) if yol else {}
    if yol and (k := [a for a in p if not a.startswith("_") and a not in ARACA_OZEL + GENEL]):
        raise ValueError(f"{KLASOR}/{ad}.json: bilinmeyen bölüm {', '.join(k)}")
    if ad != ZIFYR:
        _tam_mi(p, f"{KLASOR}/{ad}.json")
    return ad, p, yol


def _sayi(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def _tam_mi(p, yer):
    """Zifyr dışındaki profil kendi kendine yeter: yazılmayan değer sessizce Zifyr'inkine dönmesin."""
    gerek = ["kimlik", "donanim", "drive", "geometry", "sonars"]
    d = p.get("donanim") if isinstance(p.get("donanim"), dict) else {}
    kam = d.get("kamera") if isinstance(d.get("kamera"), dict) else {}
    gerek += [f"konfor.cizgi.{k}.{x}" for k in ("on", "arka") if kam.get(k) for x in ("y", "z", "egim", "fov")]
    gerek += [f"park.{x}" for x in ("cam_height_m", "cam_tilt_deg", "cam_hfov_deg") if kam.get("arka")]
    gerek += [f"esp32.{x}" for x in ("wheel_d_m", "pulses_per_rev") if d.get("teker_hizi")]
    gerek += [x for x in ("battery_cells", "battery_mah", "shunt_ohm") if d.get("pil_olcumu")]
    gerek += [x for x in ("steer_center_us", "steer_range_us", "esc_neutral_us", "esc_range_us") if p.get("drive") == "car"]
    gerek += [f"geometry.{x}" for x in OLCULER if isinstance(p.get("geometry"), dict)]
    if eksik := [g for g in gerek if _bak(p, g) is None]:
        raise ValueError(f"{yer}: eksik {', '.join(eksik)}. Yazılmayan değer Zifyr'den alınmaz")


def denetle(cfg, yer):
    """Birleşmiş ayarda kimlik, donanım ve ölçüler. yer(bölüm): hatada yazılacak dosya."""
    zifyr = cfg["arac"] == ZIFYR

    def ret(bolum, ne):
        raise ValueError(f"{yer(bolum)} → {bolum}: {ne}")
    k, d = cfg["kimlik"], cfg["donanim"]
    if not isinstance(k, dict) or not all(isinstance(k.get(x), str) and k[x].strip() for x in ("ad", "sinif", "olcek")) or k["sinif"] not in SINIFLAR:
        ret("kimlik", f"ad, sinif ({', '.join(SINIFLAR)}) ve olcek yazılmalı")
    if not isinstance(d, dict) or set(d) != set(BOS_DONANIM):
        ret("donanim", "yalnız " + ", ".join(BOS_DONANIM))
    if not isinstance(d["kartlar"], list) or not set(d["kartlar"]) <= set(KARTLAR) or len(set(d["kartlar"])) != len(d["kartlar"]):
        ret("donanim", "kartlar F, M, R'den seçilir")
    if not isinstance(d["kamera"], dict) or set(d["kamera"]) != {"on", "arka"} or not all(
            isinstance(x, bool) for x in [*d["kamera"].values(), *(d[a] for a in ("teker_hizi", "imu", "gps", "pil_olcumu", "sarj"))]):
        ret("donanim", "kamera on / arka, teker_hizi, imu, gps, pil_olcumu ve sarj true ya da false olmalı")
    if not isinstance(d["isik"], list) or not set(d["isik"]) <= set(ISIKLAR):
        ret("donanim", "isik yalnız " + ", ".join(ISIKLAR))
    for x, (lo, hi) in OLCULER.items():
        if not _sayi(cfg["geometry"].get(x), lo, hi):
            ret("geometry", f"{x} {lo}–{hi} arasında bir sayı olmalı")
    if cfg["drive"] not in ("car", "tank", "yok"):
        ret("drive", "car, tank ya da yok")
    _sensorler(cfg, ret)
    if cfg["drive"] == "yok":
        if d["kartlar"]:
            ret("donanim", "drive yok iken kartlar boş olmalı: bu araçta ESP32 kartı yok")
    elif not zifyr:
        # Sürüş ESP32 kartından geçer: bağlantı kopunca nötre dönen odur, Pi motora doğrudan komut vermez
        if cfg["drive"] != "car":
            ret("drive", "tank yalnız Zifyr profilinde var, hazır araçta denenmedi")
        if "M" not in d["kartlar"]:
            ret("donanim", "sürüş için kartlar içinde M şart: bağlantı kopunca motoru o durdurur")
        if cfg["leds"]["transport"] != "can" or cfg["can"]["interface"] != "kopru":
            ret("can", "sürüş için leds.transport can ve can.interface kopru olmalı: komut ESP32 kartından geçer")
        if cfg["can"]["offline_locks_drive"] is not True or cfg["park_sensors"]["timeout_locks_drive"] is not True:
            ret("can", "offline_locks_drive ve park_sensors.timeout_locks_drive kapatılamaz")
    if not d["kartlar"] and not (zifyr and cfg["drive"] != "yok"):
        if k := [ad for ad in ("teker_hizi", "imu", "gps", "pil_olcumu", "sarj") if d[ad]]:
            ret("donanim", f"{', '.join(k)} ESP32 kartına bağlanır, kartlar boş")
    if not d["kartlar"] and d["isik"] and not zifyr:
        ret("donanim", "isik ESP32 kartına bağlanır, kartlar boş; [] yaz")
    beyin_bagi.denetle(cfg, ret)
    isik_sade.denetle(cfg, ret)
    if not zifyr and set(d["kartlar"]) != set(KARTLAR) and (k := [a for a, v in cfg["opsiyon"].items() if v is True and a not in ("ses", "yan_kamera", "fpv_kaput")]):
        ret("opsiyon", f"{', '.join(k)} üç kartlı yapı ister")


def _sensorler(cfg, ret):
    yer, ad, k = set(), set(), cfg["donanim"]["kartlar"]
    if not isinstance(cfg["sonars"], list):
        ret("sonars", "liste olmalı ([] = sensör yok)")
    for u in cfg["sonars"]:
        if not isinstance(u, dict) or not isinstance(u.get("id"), str) or not all(_sayi(u.get(x), -360, 360) for x in ("ch", "f", "r", "a")):
            ret("sonars", "her satırda id, zone, ch, f, r, a olmalı")
        if u["zone"] not in KARTLAR or u["ch"] not in (0, 1, 2, 3) or (u["zone"], u["ch"]) in yer or u["id"] in ad:
            ret("sonars", f"{u['id']}: zone F / M / R, ch 0…3; aynı ad ya da aynı kanal iki kez yazılamaz")
        if k and u["zone"] not in k or cfg["drive"] == "yok":
            ret("sonars", f"{u['id']}: {u['zone']} kartı bu araçta takılı değil")
        yer.add((u["zone"], u["ch"]))
        ad.add(u["id"])


def olcum_yeri(config, ad, bolum, arac=None):
    """Ölçülen değer (ad, bolum) hangi dosyaya yazılır? Araca aittir: profile. config.json'da aynı değer ya da eski "olculdu"
    listesi duruyorsa o dosya profili ezer, bu yüzden oraya. Dönüş: yol."""
    config = Path(config)
    user = oku(config) if config.is_file() else {}
    _, _, yol = sec(user, config, arac)
    ust = user.get(bolum) if bolum else user
    if yol is None or "olculdu" in user or isinstance(ust, dict) and ad in ust:
        return config
    return yol


def deger(anahtar, config=HERE / "config.json", arac=None):
    """Sunucuyu yüklemeden tek değer: deger("opsiyon.ses"). Yazılmamışsa None."""
    user = oku(config) if Path(config).is_file() else {}
    p = sec(user, config, arac)[1]
    v = _bak(user, anahtar)
    return _bak(p, anahtar) if v is None else v


def alt_klasor(cfg):
    """Araca özel kayıtların (bakım, sayaç, öğrenilen orta) alt klasörü. Zifyr eski yerinde kalır."""
    ad = cfg.get("arac", ZIFYR)
    return "" if ad == ZIFYR else f"arac-{ad}"
