# -*- coding: utf-8 -*-
"""Zifyr koruma: bağlantı kalitesi, unutma koruması, motor / ESC sıcaklığı. Belge: ../koruma.md. Web tarafı: koruma_web.py.

Kural: buradaki her şey yalnız KISAR. Pilot'un sınırları, 0,5 sn kopma duruşu, STOP ve asistan aynen geçerlidir; fren gücü
hiçbir korumada azaltılmaz. Saat dışarıdan verilir, donanım ve sunucu gerekmez."""
import collections
import copy
import logging
import subprocess
import sys
import time
from pathlib import Path

import koruma_pil

log = logging.getLogger("zifyr")

# (T): üretici değeri değil, benim seçimim; araçta ölçülüp düzeltilecek
AYAR = {
    # Eşik: (kötüleşme, iyileşme). Kademe 1 yalnız uyarır, 2 ve 3 hızı indirir. Hepsi (T).
    "baglanti": {"gecikme_ms": [[150, 100], [250, 180], [400, 300]], "kayip": [[0.05, 0.02], [0.15, 0.08], [0.30, 0.18]],
                 "sinyal_dbm": [-75, -70], "tavan": [None, None, 0.30, 0.15], "kotu_sn": 0.4, "iyi_sn": 3.0,
                 "inis": 0.6, "cikis": 0.1},                 # tavanın değişme hızı (güç payı / sn)
    "unutma": {"acik": True, "uyar_dk": 10, "kapat_sn": 120, "ertele_dk": 30},
    # Güç kartı (elektrik/kartlar.md) takılı mı? false: Pi kapanır ama pil bağlı kalır, ekranda pil fişini çekmen istenir.
    "guc_karti": False,
    # takili: sensör gerçekten bağlanınca true yap. kis: güç azalmaya başlar, dur: güç sıfır, ac: durduktan sonra yeniden açılır (°C).
    # motor: Hobbywing 4274SL G2 kılavuzu kılıf < 100 °C ister; dur 95, 5 °C pay. esc: üretici sayı vermiyor (T).
    "isi": {"motor": {"takili": False, "kis": 80, "dur": 95, "ac": 75}, "esc": {"takili": False, "kis": 70, "dur": 85, "ac": 65}},
    # Direksiyon servosunun akımı (saglik-gecmisi.md § 3): şönt + yükseltici, ikinci ADS1115'in A2 ucu. Yalnız izlenir, hiçbir şeyi kısmaz.
    "servo_akimi": {"takili": False, "sont_ohm": 0.02, "kazanc": 20},
    "guncelleme": {"adres": "", "pil_en_az": 40},
    **koruma_pil.AYAR,
}
AD = {"motor": "Motor", "esc": "Motor sürücüsü"}
IYI, UYARI, ZAYIF, KOTU = range(4)
KADEME = ("iyi", "uyari", "zayif", "kotu")


def ayar(cfg):
    a = copy.deepcopy(AYAR)

    def kat(b, u, yol):
        for k, v in u.items():
            if k.startswith("_"):
                continue
            if k not in b:
                raise ValueError(f"config.json → koruma{yol}: bilinmeyen ayar {k}")
            if isinstance(b[k], dict):
                kat(b[k], v, f"{yol}.{k}")
            else:
                b[k] = v
    kat(a, cfg.get("koruma") or {}, "")
    for ad, c in a["isi"].items():
        if not c["ac"] < c["kis"] < c["dur"] <= 100:
            raise ValueError(f"config.json → koruma.isi.{ad}: ac < kis < dur ≤ 100 olmalı")
    s = a["servo_akimi"]
    if not (isinstance(s["takili"], bool) and 0 < s["sont_ohm"] <= 1 and 1 <= s["kazanc"] <= 500):
        raise ValueError("config.json → koruma.servo_akimi: takili true/false, sont_ohm 0…1, kazanc 1…500 olmalı")
    koruma_pil.denetle(a)
    u = a["unutma"]
    if not (u["uyar_dk"] >= 1 and u["kapat_sn"] >= 30 and 1 <= u["ertele_dk"] <= 240):
        raise ValueError("config.json → koruma.unutma: uyar_dk ≥ 1, kapat_sn ≥ 30, ertele_dk 1…240 olmalı")
    return a


def wifi_dbm(yol="/proc/net/wireless"):
    """Pi bir ağa bağlıysa sinyal (dBm). Pi kendi ağını kurmuşsa ya da sürücü bildirmiyorsa None."""
    try:
        for satir in Path(yol).read_text().splitlines()[2:]:
            p = satir.split()
            dbm = float(p[3])
            if -120 <= dbm < 0:
                return round(dbm)
    except (OSError, ValueError, IndexError):
        pass
    return None


class Olcer:
    """Bir ekranın bağlantısı: yankı süresi (websocket üstünden gidiş dönüş) ve cevapsız kalan yoklamalar."""
    PENCERE, GEC = 3.0, 0.4

    def __init__(self, kim=""):
        self.kim, self.no, self.bekleyen, self.son = kim, 0, {}, collections.deque()
        self.konusuyor = False                               # hiç yankı vermeyen (eski) sayfa kayıp sayılmaz

    def yokla(self, now):
        self.no += 1
        self.bekleyen[self.no] = now
        while len(self.bekleyen) > 64:
            self.bekleyen.pop(next(iter(self.bekleyen)))
        return self.no

    def yanki(self, no, now):
        t = self.bekleyen.pop(no, None) if isinstance(no, int) and not isinstance(no, bool) else None
        if t is not None:
            self.konusuyor = True
            self.son.append((now, now - t))

    def oku(self, now):
        """(gecikme ms | None, kayıp 0…1 | None). Geç kalan yoklama kayıptır: TCP'de paket kaybolmaz, gecikir."""
        while self.son and now - self.son[0][0] > self.PENCERE:
            self.son.popleft()
        if not self.konusuyor:
            return None, None
        acik = [now - t for t in self.bekleyen.values() if now - t > self.GEC]
        sure = sorted([s for _, s in self.son] + acik)
        if not sure:
            return None, None
        gec = sum(s > self.GEC for s in sure)
        return round(1000 * sure[int(0.8 * (len(sure) - 1))]), gec / len(sure)


class Baglanti:
    """Süren ekranın bağlantı kademesi. Kötüleşme kotu_sn, iyileşme iyi_sn sürmeden kademe değişmez; her seferinde bir kademe.
    Bu yüzden 1 (uyarı) her zaman hız düşmeden önce görünür. Kopma burada yönetilmez: Pilot 0,5 sn'de durdurur."""
    ARALIK, PENCERE = 0.15, 2.0                              # sayfa 20 Hz komut yollar; 0,15 sn'den uzun boşluk gecikmedir

    def __init__(self, c, sinyal=wifi_dbm):
        self.c, self._sinyal = c, sinyal
        self.kademe, self.aday_at, self.yon = IYI, 0.0, 0
        self.kim = self.komut_at = None
        self.bosluk = collections.deque()
        self.gecikme = self.kayip = self.dbm = None
        self.dbm_at = -9.0
        self.t = None
        self.tavan = None                                    # güç payı; None: sınır yok
        self.kaynak = None

    def komut(self, now):
        """Telefondan sürüş komutu geldi (misafir ekranı yankı vermese de buradan ölçülür)."""
        if self.komut_at is not None and now - self.komut_at > self.ARALIK:
            self.bosluk.append((now, now - self.komut_at - self.ARALIK))
        self.komut_at = now

    def birakti(self):
        self.komut_at = None

    def _surucu(self, kim):
        """Başka telefon: eski telefonun kötü bağlantısı ona yazılmaz. Aynı telefon yeniden bağlanınca kademe korunur."""
        if kim is not None and kim != self.kim:
            if self.kim is not None:
                self.kademe, self.tavan, self.yon = IYI, None, 0
                self.bosluk.clear()
            self.kim = kim

    def _hedef(self):
        """Ölçümlerin istediği en kötü kademe. Bulunulan kademe ve altı için iyileşme eşiği kullanılır (histerezis)."""
        h = IYI
        for i in range(3):
            sut = 1 if self.kademe > i else 0
            if (self.gecikme is not None and self.gecikme > self.c["gecikme_ms"][i][sut]) or \
               (self.kayip is not None and self.kayip > self.c["kayip"][i][sut]):
                h = i + 1
        # Sinyal Pi'nin ağ sinyalidir, tek başına yalnız uyarır: hız gerçekten ölçülen gecikme ve kayıpla düşer
        if h == IYI and self.dbm is not None and self.dbm < self.c["sinyal_dbm"][1 if self.kademe else 0]:
            h = UYARI
        return h

    def tik(self, now, kaynak, olcer=None, kim=None, limit=0.55):
        dt, self.t = 0.0 if self.t is None else min(0.2, now - self.t), now
        self.kaynak = kaynak
        if now - self.dbm_at >= 1.0:
            self.dbm, self.dbm_at = self._sinyal(), now
        self._surucu(kim)
        if kaynak != "ws":
            self.birakti()
        while self.bosluk and now - self.bosluk[0][0] > self.PENCERE:
            self.bosluk.popleft()
        self.gecikme, k = olcer.oku(now) if olcer else (None, None)
        acik = max(0.0, now - self.komut_at - self.ARALIK) if self.komut_at is not None else 0.0
        b = min(1.0, (sum(s for _, s in self.bosluk) + acik) / self.PENCERE) if kaynak == "ws" else None
        self.kayip = max((x for x in (k, b) if x is not None), default=None)
        h = self._hedef()
        yon = (h > self.kademe) - (h < self.kademe)
        if yon != self.yon:
            self.yon, self.aday_at = yon, now
        if yon and now - self.aday_at >= self.c["kotu_sn" if yon > 0 else "iyi_sn"]:
            self.kademe += yon
            self.aday_at = now
            log.info("bağlantı: %s (gecikme %s ms, kayıp %s)", KADEME[self.kademe], self.gecikme, self.kayip)
        # Araca bağlı oyun kolu telefona muhtaç değildir: telefonun bağlantısı onu yavaşlatmaz
        # (dururken kaynak yoktur; tavan yine kurulur ki zayıf bağlantıda kalkış baştan sınırlı olsun)
        hedef = self.c["tavan"][self.kademe] if kaynak != "pad" else None
        if kaynak == "pad":
            self.tavan = None
        elif hedef is not None:
            bas = limit if self.tavan is None else self.tavan
            self.tavan = max(hedef, bas - self.c["inis"] * dt) if bas > hedef else min(hedef, bas + self.c["cikis"] * dt)
        elif self.tavan is not None:
            self.tavan += self.c["cikis"] * dt
            if self.tavan >= limit:
                self.tavan = None

    def ozet(self):
        kol = self.kaynak == "pad"
        olculdu = self.gecikme is not None or self.kayip is not None
        return {"kademe": KADEME[self.kademe], "gecikme": self.gecikme, "kayip": None if self.kayip is None else round(100 * self.kayip),
                "sinyal": self.dbm, "kol": kol, "olculdu": olculdu, "sinirli": self.tavan is not None and not kol}


class Isi:
    """Motor ya da ESC sıcaklığı → güç çarpanı 0…1. Sensör yoksa çarpan 1 ve durum "yok": sıcaklık tahmin edilmez."""
    KOPUK_SN, SOGUMA_SN, KOPUK_CARPAN = 2.0, 600.0, 0.3      # kopunca güç %30'a iner; durmuşken koptuysa 10 dk kapalı kalır (T)

    def __init__(self, ad, c):
        self.ad, self.c = ad, c
        self.c_ = None                                       # son geçerli ölçüm
        self.at = self.t = self.durdu_at = None
        self.durum, self.carpan, self.durdu = "yok" if not c["takili"] else "bekliyor", 1.0, False

    def tik(self, now, derece):
        dt, self.t = 0.0 if self.t is None else min(0.2, now - self.t), now
        if not self.c["takili"]:
            return
        if self.at is None:
            self.at = now
        if derece is not None and -30 <= derece <= 150:
            self.c_, self.at = derece if self.c_ is None else self.c_ + (derece - self.c_) * min(1.0, dt / 0.5), now
        kopuk = now - self.at > self.KOPUK_SN
        if kopuk:
            self.c_ = None
            hedef = self.KOPUK_CARPAN
            if self.durdu and now - self.durdu_at < self.SOGUMA_SN:
                hedef = 0.0
            else:
                self.durdu = False
        elif self.c_ is None:
            hedef = 1.0
        else:
            k, d = self.c["kis"], self.c["dur"]
            if self.c_ >= d:
                self.durdu, self.durdu_at = True, now
            elif self.durdu and self.c_ <= self.c["ac"]:
                self.durdu = False
            hedef = 0.0 if self.durdu else max(0.0, min(1.0, (d - self.c_) / (d - k)))
        onceki = self.durum
        self.durum = "durdu" if self.durdu else "kopuk" if kopuk else "bekliyor" if self.c_ is None else "kisik" if hedef < 1 else "iyi"
        if self.durum != onceki and self.durum in ("durdu", "kopuk", "kisik"):
            log.warning("%s sıcaklığı: %s (%s)", AD[self.ad], self.durum, "ölçülmüyor" if self.c_ is None else f"{self.c_:.0f} °C")
        # Yumuşak: aşağı 0,5 / sn, yukarı 0,1 / sn
        self.carpan = max(hedef, self.carpan - 0.5 * dt) if hedef < self.carpan else min(hedef, self.carpan + 0.1 * dt)

    def ozet(self):
        return {"durum": self.durum, "c": None if self.c_ is None else round(self.c_), "guc": round(100 * self.carpan)}


def isi_denetim(cfg, oku):
    """zifyr.py --check satırları: [(iyi mi, metin)]. Takılı ama okunmayan ve bağlı ama ayarı kapalı sensör hatadır; ikisi de yoksa satır yok."""
    s = []
    for ad, c in ayar(cfg)["isi"].items():
        d = oku(ad)
        if d is not None and not -30 <= d <= 150:            # Isi.tik ile aynı aralık
            d = None
        if c["takili"]:
            s.append((d is not None, f"{AD[ad]} sıcaklığı " + (f"{d:.0f} °C" if d is not None else "okunmuyor: tel kopuk, kısa devre ya da ölçüm modülü (0x49) susuyor. Güç %30'a iner")))
        elif d is not None:
            s.append((False, f"{AD[ad]} sıcaklığı {d:.0f} °C ölçülüyor ama ayarı kapalı: güç kısılmaz. koruma.isi.{ad}.takili true yap"))
    return s


def kapat_komutu():
    """Var olan kapatma yolu: Pi kapanırken install.sh'ın system-shutdown betiği --guc-kes 15 ile güç kartına haber verir."""
    return subprocess.run(["sudo", "-n", "/usr/bin/systemctl", "poweroff"], timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def sahte_kapat():
    log.warning("BENZETİM: kapatma komutu çalıştırılmadı")
    return True


class Unutma:
    """Açık ve hareketsiz unutulan araç: bekliyor → uyari → kapaniyor (Pilot'un kendi Kapat sırası) → kapandi (Pi kapanma komutu verildi).
    Sürüş, şarj, bakım modu ya da başka bir engel saati sıfırlar. Komut verilene kadar her an geri alınabilir."""

    def __init__(self, c, kapat):
        self.c, self.kapat = c, kapat
        self.durum, self.son, self.uyari_at, self.erteli = "bekliyor", None, 0.0, 0.0
        self.hata = False

    def etkin(self, now):
        """Biri araçla ilgilendi."""
        self.son = now
        if self.durum == "uyari":
            self.durum = "bekliyor"

    def ertele(self, now):
        if self.durum not in ("bekliyor", "uyari"):
            return False
        self.durum, self.son, self.erteli = "bekliyor", now, now + 60 * self.c["ertele_dk"]
        return True

    def tik(self, now, p, engel=None):
        if self.son is None:
            self.son = now
        if not self.c["acik"] or self.durum == "kapandi":
            return
        mesgul = engel or p.source is not None and abs(p.inp["t"]) + abs(p.inp["s"]) > 0.02 or abs(p.v) > 0.05 or abs(p.out_t) > 0.02
        if mesgul:
            self.son = now
            if self.durum != "bekliyor":
                log.info("unutma koruması vazgeçti: %s", engel or "araç kullanılıyor")
            self.durum = "bekliyor"
            return
        if self.durum == "bekliyor":
            if now >= self.erteli and now - self.son >= 60 * self.c["uyar_dk"]:
                self.durum, self.uyari_at, self.hata = "uyari", now, False
                log.warning("Araç %d dakikadır açık ve hareketsiz: %d sn sonra kapanacak", self.c["uyar_dk"], self.c["kapat_sn"])
        elif self.durum == "uyari":
            if now - self.uyari_at >= self.c["kapat_sn"]:
                self.durum = "kapaniyor"
                p.set_power(False)
        elif self.durum == "kapaniyor":
            if p.power.state in ("on", "boot"):              # sürücü START'a bastı
                self.etkin(now)
                self.durum = "bekliyor"
            elif p.power.state == "off":
                try:
                    ok = self.kapat()
                except (OSError, subprocess.SubprocessError) as exc:
                    log.error("Kapatma komutu çalışmadı: %s", exc)
                    ok = False
                if ok:
                    self.durum = "kapandi"
                else:
                    self.durum, self.hata, self.son, self.erteli = "bekliyor", True, now, 0.0
                    log.error("Pi kapatılamadı: pil fişini elle çek")

    def isik(self, now):
        """Uyarıda ışık: 2 sn'de bir çift çakma. Dönüş: None ya da 0 / 1."""
        if self.durum != "uyari":
            return None
        e = (now - self.uyari_at) % 2.0
        return 1.0 if e < 0.18 or 0.36 <= e < 0.54 else 0.0

    def ozet(self, now):
        return {"durum": self.durum, "kalan": max(0, int(self.c["kapat_sn"] - (now - self.uyari_at) + 0.99)) if self.durum == "uyari" else None,
                "ertele_dk": self.c["ertele_dk"], "hata": self.hata}


class Koruma:
    """Pilot'un gördüğü tek nesne (Pilot.koruma)."""

    def __init__(self, pilot, cfg, sim=False, kapat=None, saat=time.monotonic):
        self.p, self.sim, self.saat = pilot, sim, saat
        self.a = ayar(cfg)
        self.guc_karti = bool(self.a["guc_karti"]) and cfg["leds"].get("transport") == "can" and cfg["can"].get("interface") == "kopru"
        self.bag = Baglanti(self.a["baglanti"], (lambda: None) if sim else wifi_dbm)
        self.isi = {k: Isi(k, c) for k, c in self.a["isi"].items()}
        self.unutma = Unutma(self.a["unutma"], kapat or (sahte_kapat if sim or sys.platform != "linux" else kapat_komutu))
        self.direksiyon = koruma_pil.Direksiyon(self.a["direksiyon"])
        self.soguk = koruma_pil.Soguk(self.a["soguk"])
        self.saklama = koruma_pil.Saklama(self.a["saklama"])
        self.olcer = None                                    # süren ekranın Olcer'i (koruma_web.py verir)
        self.kilitler = {}                                   # neden → metin (güncelleme sürüyor, yeni sürüm sınanıyor)
        self.sim_isi = {}
        self.sayac = 0                                       # sürüş döngüsü canlı mı (güncelleme sağlık sınaması)
        pilot.koruma = self

    # ---- Pilot'un çağırdıkları ----
    def komut(self, kaynak):
        if kaynak == "ws":
            self.bag.komut(self.saat())

    def sinir(self, limit):
        """Güç sınırı: hiçbir zaman verilenden büyük dönmez. (kilitler ayrı: Pilot.engel_nedeni okur.)"""
        for i in self.isi.values():
            limit *= i.carpan
        limit = self.soguk.sinir(limit)
        return limit if self.bag.tavan is None else min(limit, self.bag.tavan)

    def dir(self, s):
        """Direksiyon komutu: yalnız duran araçta uzun tutma bırakılır."""
        return self.direksiyon.uygula(self.saat(), s, self.p.inp["t"], self.p.v)

    def gaz(self, out):
        """Son çekiş değeri (fren değil): soğuk pilde artış hızı sınırlanır."""
        return self.soguk.rampa(self.saat(), out)

    def _pil(self):
        """(pil sıcaklığı | None, paket gerilimi | None). Köprüde yumuşatılmamış son gerilim okunur: çökme kısa sürer."""
        b = self.p.battery
        if self.sim:
            return self.sim_isi.get("pil"), self.sim_isi.get("volt", b.v)
        t = b.ina.batt_temp() if hasattr(b.ina, "batt_temp") else None
        try:
            return t, b.ina.volts() if hasattr(b.ina, "guc_giris") else b.v
        except OSError:
            return t, None

    def kisan(self):
        """Gazı şu an kısan koruma (telemetri "cap") ya da None."""
        for ad, i in self.isi.items():
            if i.carpan < 1:
                return f"{AD[ad].lower()} " + ("sıcaklığı ölçülmüyor" if i.c_ is None else "sıcak")
        if self.soguk.cokme is not None:
            return "pil gerilimi düştü"
        if self.soguk.tavan is not None:
            return "pil soğuk"
        return "bağlantı zayıf" if self.bag.tavan is not None else None

    def eksik(self):
        """Pilot.eksikler için: takılı olmayan sıcaklık sensörleri."""
        yok = [AD[k] for k, i in self.isi.items() if i.durum == "yok"]
        return None if not yok else " ve ".join([yok[0]] + [a.lower() for a in yok[1:]]) + " sıcaklığı ölçülmüyor: ısınınca güç kendiliğinden kısılmaz"

    def guc_keser(self):
        """GÜÇ KARTI pili kesebilir mi? Ayar yetmez: kart şu an yanıt da vermeli (EspBridge.guc_giris)."""
        b = getattr(self.p.battery, "ina", None)
        return self.guc_karti and hasattr(b, "guc_giris") and b.guc_giris() is not None

    def sicaklik(self, ad):
        if self.sim:
            return self.sim_isi.get(ad)
        b = getattr(self.p.battery, "ina", None)
        return b.motor_isi(ad) if hasattr(b, "motor_isi") else None

    def _engel(self):
        p = self.p
        c = p.charge
        if (c and c["plugged"]) or (p.battery.a is not None and p.battery.a < -0.1):
            return "şarj oluyor"
        if p.service:
            return "bakım modu"
        if getattr(p, "nobet", None) and p.nobet.acik:       # nöbet bitince saat baştan başlar
            return "nöbet açık"
        if (ck := getattr(p, "cekim", None)) and ck.uyanik:  # parkta zaman atlama: kendi süre ve pil sınırı var
            return ck.uyanik
        return next((v for k, v in self.kilitler.items() if k != "carpma"), None)      # çarpma kontrolünü bekleyen araç da unutulabilir

    def tik(self, now=None):
        """Sürüş döngüsü, 50 Hz."""
        now, p = self.saat() if now is None else now, self.p
        self.sayac += 1
        lim = p.cfg["modes"][p.mode_i]["limit"] + (p.cfg["boost_extra"] if p.inp["boost"] else 0.0)
        o, y = self.olcer, p.yetki
        if y and y.surucu and y.surucu.oturum.rol == "misafir":
            o = None                                         # sahibin ekranının gecikmesi misafiri kısmasın
        self.bag.tik(now, p.source, o, o.kim if o else None, lim)
        for ad, i in self.isi.items():
            durdu = i.durdu
            i.tik(now, self.sicaklik(ad))
            if durdu and not i.durdu and p.inp["t"] > 0.05:  # soğudu ama gaz basılı: ana kuraldaki gibi önce bırakılmalı
                p.birak = True
        self.soguk.tik(now, *self._pil(), lim, abs(p.v) < 0.05 and abs(p.out_t) < 0.02)
        self.saklama.tik(p)                                  # unutma'dan önce: kapanırken son telemetride görünsün
        self.unutma.tik(now, p, self._engel())

    def isik(self, out, px, now, acik=True):
        """Unutma uyarısı: ön, arka ve yanlar birlikte çakar. Işıkların ana anahtarı kapalıysa ona uyar."""
        k = self.unutma.isik(now) if acik else None
        if k is None:
            return out
        return [((k, 0.6 * k, 0.1 * k) if z in ("v", "tail", "sill") else (0.0, 0.0, 0.0)) for (z, *_) in px]

    def ozet(self):
        now = self.saat()
        return {"soguk": self.soguk.ozet(), "saklama": self.saklama.ozet(), "bag": self.bag.ozet(), "isi": {k: i.ozet() for k, i in self.isi.items()},
                "unutma": {**self.unutma.ozet(now), "pilFisi": not self.guc_keser()}}
