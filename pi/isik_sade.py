# -*- coding: utf-8 -*-
"""Sade ışık çıkışı: tek kartlı hazır araçta far, stop, sol ve sağ sinyal, geri lambası (bolge/sade-isik.md).

Profildeki görevler (donanim.isik) kanala çevrilir; pin ve kısma isteğe bağlı isik_cikis bölümünden gelir. Kart (bolge/src/sade.h) pini
listeden denetler, Pi susunca kendi güvenli desenine geçer. Üç kartlı şerit yerleşimi (Zifyr) bu dosyadan etkilenmez."""
import dortlu
from isik_ek import SUS_S, bip_isik, bul_parlaklik, evre

KANAL = ("far", "fren", "sol", "sag", "geri")                # sıra kartla aynı (sade.h SadeKanal)
GOREV = {"far": ("far",), "fren": ("fren",), "sinyal": ("sol", "sag"), "geri": ("geri",)}
PINLER = (7, 8, 9, 10, 11, 13, 16, 21)                       # sade.h SADE_PINLER
VARSAYILAN = {"far": 7, "fren": 8, "sol": 11, "sag": 13, "geri": 16}
KISILIR = {"far": True, "fren": True, "sol": False, "sag": False, "geri": False}     # stop kısık yanınca park lambası da olur
FT_SADE = 128                                                # CAPS özellik biti
YENILE_S, SESSIZ_S, AYAR_S, BEKLE_S = 0.2, 0.6, 5.0, 3.0


def sade_mi(cfg):
    """Işıkları tek karttan mı sürülür? Üç kartlı araçta şerit çizimi geçerlidir."""
    d = cfg["donanim"]
    return cfg.get("arac", "zifyr") != "zifyr" and cfg["drive"] == "car" and bool(d["isik"]) and "M" in d["kartlar"] and set(d["kartlar"]) != {"F", "M", "R"}


def kanallar(cfg):
    """{kanal: (pin, kısılır mı)}; sade ışık yoksa {}."""
    if not sade_mi(cfg):
        return {}
    c = cfg.get("isik_cikis") or {}
    return {k: (c.get(k, {}).get("pin", VARSAYILAN[k]), c.get(k, {}).get("pwm", KISILIR[k])) for k in KANAL if any(k in GOREV.get(g, ()) for g in cfg["donanim"]["isik"])}


def denetle(cfg, ret):
    """Profil denetimi (arac.denetle çağırır). ret(bölüm, cümle) hata fırlatır."""
    c, d = cfg.get("isik_cikis") or {}, cfg["donanim"]
    c = {k: v for k, v in c.items() if not k.startswith("_")} if isinstance(c, dict) else c
    if not sade_mi(cfg):
        if c:
            ret("isik_cikis", "yalnız tek kartlı araçta ve donanim.isik doluyken yazılır")
        return
    if "serit" in d["isik"]:
        ret("donanim", "serit üç kartlı yerleşim ister; tek kartlı araçta far, fren, sinyal ve geri yazılabilir")
    if not isinstance(c, dict) or not set(c) <= set(KANAL):
        ret("isik_cikis", "yalnız " + ", ".join(KANAL))
    if cfg["sonars"]:                                        # zone_m sensör okur, zone_m_tek lamba sürer; aynı uçları kullanırlar
        ret("sonars", "tek kartta mesafe sensörü ile lamba birlikte çalışmaz: ikisi aynı pinleri kullanır, birini kaldır")
    k = kanallar({**cfg, "isik_cikis": {}})
    for ad, v in c.items():
        if ad not in k:
            ret("isik_cikis", f"{ad} için donanim.isik içinde karşılığı yok")
        if not isinstance(v, dict) or not {x for x in v if not x.startswith("_")} <= {"pin", "pwm"} or not isinstance(v.get("pwm", True), bool):
            ret("isik_cikis", f"{ad}: pin (sayı) ve pwm (true / false) yazılabilir")
        if isinstance(v.get("pin", 7), bool) or v.get("pin", 7) not in PINLER:
            ret("isik_cikis", f"{ad}: pin {', '.join(map(str, PINLER))} içinden seçilmeli")
    pin = {}
    for ad, (p, _) in kanallar(cfg).items():
        if p in pin:
            ret("isik_cikis", f"{pin[p]} ve {ad} aynı pinde ({p})")
        pin[p] = ad


def ayar_karesi(kanal):
    """ISIK_CFG: takılı maske, kısılan maske, 5 pin."""
    m = sum(1 << i for i, k in enumerate(KANAL) if k in kanal)
    pwm = sum(1 << i for i, k in enumerate(KANAL) if k in kanal and kanal[k][1])
    return bytes([m, pwm] + [kanal[k][0] if k in kanal else 0 for k in KANAL])


def duzeyler(now, p, show, nobet=False, uyari=None):
    """Sürüş durumundan beş düzey (0…255). p: LightShow.frame'in aldığı sözlük; kurallar ve evreler şeridinkiyle aynıdır.
    show: LightShow (acil fren çakışının anı). uyari: unutma uyarısının 0 / 1 değeri. Işık ayarları (renk, efekt) burada geçmez."""
    v = dict.fromkeys(KANAL, 0.0)
    if nobet:                                                # nöbette araç karanlık durur
        return bytes(5)
    if uyari is not None:
        v.update(far=uyari, fren=uyari, sol=uyari, sag=uyari)
    else:
        if not p["locked"]:
            kis = 0.6 if p["battery"] in ("low", "cutoff") else 1.0
            if p["head"]:
                v["far"], v["fren"] = kis, 0.35 * kis        # farla birlikte arkada park lambası
            bip = p["beep"]
            if now - show.flash_at < 0.6:                    # acil fren: üç çakış
                v["fren"] = 1.0 if int((now - show.flash_at) * 10) % 2 == 0 else 0.0
            elif p["brake"]:
                v["fren"] = 1.0
            elif p["park"]:
                v["fren"] = 0.35 if bip is None else 1.0 if now - show.flash_at < SUS_S or bip_isik(now, bip) else 0.2
            if p["v"] < -0.05 or p["t"] < -0.05:
                v["geri"] = 1.0
            yon = p.get("sinyal", 0)
            if yon:
                v["sol" if yon < 0 else "sag"] = 1.0 if evre(now, p.get("sinyal_t0")) < 0.5 else 0.0
        if p.get("dortlu"):                                  # kilitliyken de yanar
            v["sol"] = v["sag"] = 1.0 if dortlu.yanik(now) else 0.0
        elif p.get("bul") is not None:
            e = bul_parlaklik(p["bul"], "v")
            v.update(far=max(v["far"], e), fren=max(v["fren"], e), sol=e, sag=e)
    return bytes(int(round(255 * min(1.0, max(0.0, x)) ** 2.2)) for x in v.values())


class Baglanti:
    """ZoneLink'in tuttuğu gönderici: ayarı karta kurar, düzeyleri yeniler, kartın kuramadığını bildirir."""

    def __init__(self, kanal):
        self.kanal, self.kare = kanal, ayar_karesi(kanal)
        self.istek, self.istek_at = None, -1e9               # Pilot'un son yazdığı
        self._giden, self._giden_at, self._ayar_at = None, -1e9, -1e9
        self.durum, self._hazir_at = None, None

    def yaz(self, duzey, now):
        self.istek, self.istek_at = duzey, now

    def bildirim(self, d):
        """ISIK_STAT: [takılan, istenen, hata, özet u16]"""
        if len(d) >= 5:
            self.durum = (d[0], d[1], d[2], int.from_bytes(d[3:5], "little"))

    def kurulu(self, crc16):
        return self.durum is not None and self.durum[3] == crc16(self.kare)

    def adim(self, now, eslesti, crc16):
        """Gönderilecek kareler: [("cfg" | "cmd", veri)]. Pilot SESSIZ_S yazmazsa düzey yinelenmez: kart güvenli desene geçer."""
        if not eslesti:
            self.durum = self._hazir_at = self._giden = None
            self._giden_at = self._ayar_at = -1e9
            return []
        if self._hazir_at is None:
            self._hazir_at = now
        out = []
        if now - self._ayar_at >= (AYAR_S if self.kurulu(crc16) else 0.5):
            self._ayar_at = now
            out.append(("cfg", self.kare))
        if self.istek is not None and now - self.istek_at <= SESSIZ_S and now - self._giden_at >= (0.02 if self.istek != self._giden else YENILE_S):
            self._giden, self._giden_at = self.istek, now
            out.append(("cmd", self.istek))
        return out

    def sorun(self, now, ozellik, crc16):
        """Kart ışığı kuramadı mı: eski yazılım (özellik biti yok) ya da reddedilen pin. Yanmayan ampul buradan anlaşılmaz."""
        if self._hazir_at is None or now - self._hazir_at < BEKLE_S:
            return False
        return not (ozellik or 0) & FT_SADE or not self.kurulu(crc16) or self.durum[0] != self.durum[1]
