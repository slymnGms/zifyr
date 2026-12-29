# -*- coding: utf-8 -*-
"""Zifyr Tanı (/tani, ../tani.md): tablette bakılan tanılama ürünü. Yalnız okur; tek komutu STOP'tur ve yalnız araç sahibine açıktır.

/ws/tani saniyede 10 kare yollar: yazılımın zaten okuduğu ölçümler tek düz sözlükte ("park.F1": 0.42). Ölçülmeyen değer null'dur, tahmin konmaz.
CAN dinleme yalnız ekran isteyince takılır; kimse bakmıyorken süren hiçbir iş kalmaz. Kart ve sınır bilgisi static/tani-parca.js'tedir."""
import asyncio
import base64
import collections
import glob
import json
import logging
import math
import sys
import time
from pathlib import Path

import yan_kamera

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent
HZ, EN_COK, HAM_EN_COK, KAYIP_S = 10, 4, 24, 10.0            # kare/sn; aynı anda ekran; bir iletideki ham kare; kaybın penceresi
KAMERA_TAZE_S, KAMERA_ESKI_S = 0.4, 2.0                     # bundan yeni kare ikinci ekrana da verilir; bundan eskisi canlı sayılmaz

# Taban kimlik → (ad, anlamı, grup). can_protokol.md § 2 ile aynı (tests/test_tani_urun.py karşılaştırır).
KARE = {
    0x000: ("ESTOP", "Acil durdurma", "surus"), 0x008: ("MODE_CMD", "Kart kipi", "kart"), 0x010: ("DRIVE_LOCK", "Sürüş kilidi", "surus"),
    0x100: ("HEARTBEAT", "Kalp atışı", "kart"), 0x108: ("SERVO_CMD", "Servo komutu", "surus"), 0x110: ("SERVO_CFG", "Servo ayarı", "kart"),
    0x118: ("OUTPUT_CMD", "Çıkış komutu", "surus"), 0x120: ("PARK_CMD", "Park sensörü komutu", "sensor"), 0x128: ("RADYO_YAY", "Radyo yayını", "radyo"),
    0x200: ("INPUT_EVT", "Giriş değişti", "surus"), 0x208: ("PARK_DIST", "Park mesafeleri", "sensor"), 0x210: ("RADYO", "Radyo mesajı", "radyo"),
    0x218: ("IR_VURUS", "Kızılötesi vuruş", "radyo"), 0x300: ("LED_BEGIN", "Işık karesi başlıyor", "isik"), 0x308: ("LED_DATA", "Işık verisi", "isik"),
    0x310: ("LED_SYNC", "Işık karesini göster", "isik"), 0x318: ("LED_FX", "Işık efekti", "isik"), 0x320: ("ISIK_CMD", "Lamba komutu", "isik"),
    0x328: ("ISIK_CFG", "Lamba ayarı", "isik"), 0x400: ("THERMAL", "Kart sıcaklığı ve fan", "kart"), 0x410: ("SERVO_STATE", "Servo konumu", "surus"),
    0x418: ("INPUT_STATE", "Girişler", "surus"), 0x420: ("LED_STAT", "Işık durumu", "isik"), 0x428: ("PARK_STAT", "Park sensörü sağlığı", "sensor"),
    0x430: ("PANEL_STAT", "Gövde panelleri", "kart"), 0x438: ("ISIK_STAT", "Lamba durumu", "isik"), 0x440: ("RADYO_DURUM", "Radyo durumu", "radyo"),
    0x500: ("DTC_EVT", "Arıza kodu", "kart"), 0x508: ("DTC_CMD", "Arıza kodu komutu", "kart"), 0x510: ("DISP_LINE", "Teşhis ekranı", "kart"),
    0x600: ("HELLO", "Kart tanışması", "kart"), 0x608: ("CAPS", "Kart yetenekleri", "kart"), 0x610: ("PAIR", "Eşleşme", "kart"),
    0x618: ("PARAM_SET", "Kart ayarı", "kart"), 0x620: ("RESET", "Yeniden başlatma", "kart"), 0x628: ("RADYO_CFG", "Radyo ayarı", "radyo"),
}
SESSIZ = {0x300, 0x308, 0x310, 0x628}                        # süzgeç yokken ham akışa girmez: ışık verisi akışı boğar; radyo ayarı anahtar taşır
GIZLI = {0x628}                                              # radyo anahtarının parçaları: yükü hiçbir zaman gösterilmez
DUGUM = {0: "Hepsi", 1: "Ön", 2: "Ana", 3: "Arka", 7: "Servis"}


def sayi(x, n=2):
    return round(x, n) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def coz(bm, cid, d, giden):
    """Yükün okunur hâli; kısa ya da bilinmeyen karede boş. Kurallar zifyr.py'deki sabitlerdir."""
    t = cid & 0x7F8
    u16 = lambda k: int.from_bytes(d[k:k + 2], "little")                 # noqa: E731
    i16 = lambda k: int.from_bytes(d[k:k + 2], "little", signed=True)    # noqa: E731
    isi = lambda k: "ölçülmüyor" if i16(k) == 0x7FFF else f"{i16(k) / 10:.1f} °C".replace(".", ",")      # noqa: E731
    sec = lambda l, i: l[i] if i < len(l) else str(i)                    # noqa: E731
    try:
        if t == bm.ID_HEARTBEAT and giden:
            return ", ".join([sec(("açılıyor", "çalışıyor", "servis", "kapanıyor"), d[1])] + [ad for b, ad in ((2, "kilitli"), (4, "park"), (8, "acil durdurma")) if d[2] & b])
        if t == bm.ID_HEARTBEAT:
            return ", ".join([sec(bm.ZONE_STATE_TEXT, d[1])] + [ad for b, ad in ((2, "arıza kodu var"), (8, "acil durdurma")) if d[2] & b] + [ad for b, ad in bm.LOCK_TEXT.items() if d[3] & b])
        if t == bm.ID_DRIVE_LOCK:
            return ", ".join(ad for b, ad in bm.LOCK_TEXT.items() if d[0] & b) or "kilit yok"
        if t == bm.ID_MODE_CMD:
            return sec(("çalış", "güvenli dur", "karart", "servis"), d[0])
        if t == bm.ID_SERVO_CMD:
            return f"kanal {d[0]}: %{u16(1) / 10:.0f}"
        if t == bm.ID_PARK_CMD:
            return f"{sec(('kapalı', 'açık', 'yakın'), d[0])}, {d[2]} cm"
        if t == bm.ID_PARK_DIST:
            soz = {"clear": "açık", "near": "çok yakın", "skip": "ölçülmedi", "fault": "yanıt yok", "absent": "yok"}
            return " · ".join(soz.get(st) or f"{100 * m:.0f} cm" for m, st in map(bm.park_value, bm.park_unpack(d)[0][:bm.PARK_CH]))
        if t == bm.ID_LED_BEGIN:
            return f"kare {d[0]}, {u16(3)} bayt"
        if t in (bm.ID_LED_DATA, bm.ID_LED_SYNC):
            return f"{'parça' if t == bm.ID_LED_DATA else 'kare'} {d[0]}"
        if t == bm.ID_THERMAL:
            return f"{isi(0)}, fan %{100 * d[4] / 255:.0f}"
        if t == bm.ID_SERVO_STATE:
            return f"kanal {d[0]}: %{u16(1) / 10:.0f}, hedef %{u16(3) / 10:.0f}"
        if t == bm.ID_LED_STAT:
            return f"{d[6]} kare/sn, {u16(4)} bozuk"
        if t == bm.ID_PARK_STAT:
            return f"{bin(d[0]).count('1')} sensör sağlam, {d[6]} ölçüm atıldı"
        if t == bm.ID_DTC_EVT:
            k = bm.dtc_decode(u16(0))
            return f"{k} {bm.DTC_TABLE.get(k, ('bilinmeyen kod',))[0]}"
        if t == bm.ID_HELLO:
            return f"yazılım {d[2]}.{d[3]}.{d[4]}"
        if t == bm.ID_CAPS:
            return f"{d[0]} piksel, {d[2]} servo"
        if t == bm.ID_DISP_LINE:
            return d[1:].decode("utf-8", "replace").rstrip("\0 ")
    except IndexError:
        pass
    return ""


class CanDinle:
    """ZoneLink'in alıp verdiği karelerin kopyası. tak() ile başlar, cikar() ile iz bırakmadan biter; hatta hiçbir şey eklemez."""

    def __init__(self, bm, link):
        self.bm, self.link = bm, link
        self.takili = False
        self.sil()

    def sil(self):
        self.son, self.ham, self.no = {}, collections.deque(maxlen=400), 0
        self.gecmis = collections.deque()
        self.kalp = {n: collections.deque() for n in (1, 2, 3)}          # düğüm → (an, eksik sıra no sayısı)
        self.sira, self.hata, self.kalp_at = {}, {}, {}

    def tak(self):
        if self.takili or self.link is None or not hasattr(self.link, "_on_frame"):
            return
        self.sil()
        al, ver = type(self.link)._on_frame, type(self.link)._tx

        def on_frame(cid, d, now):
            self.kare(cid, bytes(d), False)
            return al(self.link, cid, d, now)

        def tx(cid, d):
            self.kare(cid, bytes(d), True)
            return ver(self.link, cid, d)
        self.link._on_frame, self.link._tx, self.takili = on_frame, tx, True

    def cikar(self):
        if self.takili:
            for ad in ("_on_frame", "_tx"):
                self.link.__dict__.pop(ad, None)
            self.takili = False

    def kare(self, cid, d, giden):
        """Kartlarla konuşan iş parçacığından çağrılır: hata araca sıçramasın diye yalnız sayar."""
        t = time.monotonic()
        e = self.son.setdefault((cid, giden), [0, 0.0, b""])
        e[0] += 1
        e[1], e[2] = t, d
        self.no += 1
        self.ham.append((self.no, t, cid, giden, d))
        n = cid & 7
        if not giden and cid & 0x7F8 == self.bm.ID_HEARTBEAT and n in self.kalp and len(d) >= 8:
            eksik = (d[0] - self.sira[n] - 1) & 0xFF if n in self.sira else 0
            self.kalp[n].append((t, eksik if eksik < 100 else 0))        # büyük atlama: kart yeniden başladı, kayıp değil
            self.sira[n], self.hata[n], self.kalp_at[n] = d[0], d[6], t

    def dugumler(self, now):
        out = []
        for ad, n in self.bm.ZONE_IDS.items():
            q = self.kalp[n]
            while q and now - q[0][0] > KAYIP_S:
                q.popleft()
            eksik = sum(e for _, e in list(q))
            out.append({"id": ad, "takili": ad in self.link.beklenen, "kayip": round(100 * eksik / (len(q) + eksik), 1) if q else None,
                        "hata": self.hata.get(n), "yas": round(1000 * (now - self.kalp_at[n])) if n in self.kalp_at else None})
        return out

    def ozet(self, suz, sonra):
        """suz: taban kimlik ya da None · sonra: ekranın gördüğü son sıra no."""
        if self.link is None:                                # kartsız araç: CAN hattı yok
            return {"satir": [], "ham": [], "no": 0, "dugum": []}
        now, bm = time.monotonic(), self.bm
        son = {k: tuple(e) for k, e in list(self.son.items())}
        if not self.gecmis or now - self.gecmis[-1][0] >= 0.09:
            self.gecmis.append((now, {k: e[0] for k, e in son.items()}))
        while len(self.gecmis) > 2 and now - self.gecmis[1][0] >= 1.0:
            self.gecmis.popleft()
        t0, eski = self.gecmis[0]
        dt = max(0.2, now - t0)
        satir = []
        for (cid, giden), (n, t, d) in sorted(son.items()):
            ad, anlam, grup = KARE.get(cid & 0x7F8, ("0x%03X" % (cid & 0x7F8), "Bilinmeyen", "kart"))
            satir.append({"id": cid, "ad": ad, "anlam": anlam, "grup": grup, "dugum": DUGUM.get(cid & 7, "?"), "giden": giden, "hat": "CAN" if self.link.wire(cid) else "USB",
                          "hz": round((n - eski.get((cid, giden), 0)) / dt, 1), "yas": round(1000 * (now - t)), "deger": "" if cid & 0x7F8 in GIZLI else coz(bm, cid, d, giden)})
        ham = [[no, cid, giden, "" if cid & 0x7F8 in GIZLI else d.hex(" ")] for no, _t, cid, giden, d in list(self.ham)
               if no > sonra and (cid & 0x7F8 == suz if suz is not None else cid & 0x7F8 not in SESSIZ)]
        return {"satir": satir, "ham": ham[-HAM_EN_COK:], "no": self.no, "dugum": self.dugumler(now)}


class Islemci:
    """Pi'nin işlemci, bellek ve fan ölçümü; /proc olmayan bilgisayarda (benzetim) hepsi null."""

    def __init__(self, kok="/"):
        self.kok, self._once, self._son, self._at = Path(kok), None, {"cpu": None, "bellek": None, "fan": None}, -9.0

    def _cpu(self):
        a = [int(x) for x in (self.kok / "proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        bos, top = a[3] + a[4], sum(a)
        once, self._once = self._once, (bos, top)
        return None if once is None or top <= once[1] else round(100 * (1 - (bos - once[0]) / (top - once[1])))

    def _bellek(self):
        m = {s.split(":")[0]: int(s.split()[1]) for s in (self.kok / "proc/meminfo").read_text().splitlines() if ":" in s}
        return round(100 * (1 - m["MemAvailable"] / m["MemTotal"]))

    def _fan(self):
        y = glob.glob(str(self.kok / "sys/devices/platform/cooling_fan/hwmon/hwmon*/fan1_input"))
        return int(Path(y[0]).read_text()) if y else None

    def oku(self, now):
        if now - self._at >= 1.0:
            self._at = now
            for ad, f in (("cpu", self._cpu), ("bellek", self._bellek), ("fan", self._fan)):
                try:
                    self._son[ad] = f()
                except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError):
                    self._son[ad] = None
        return self._son


class Tani:
    def __init__(self, pilot, cfg, sim):
        self.p, self.cfg, self.sim = pilot, cfg, bool(sim)
        # Sabitler ve çözücüler tek yerde: zifyr.py. Pilot'u yarış bağı sarmış olabilir, o yüzden asıl sınıfın modülü aranır
        self.bm = next(m for c in type(pilot).__mro__ if hasattr(m := sys.modules[c.__module__], "DTC_TABLE"))
        self.can = CanDinle(self.bm, pilot.zones)
        self.islemci = Islemci()
        self.gercek = None                                   # yalnız benzetim takar: dünyadaki doğru değerler
        self.app, self.kare_izi = None, {}                   # kamera nesneleri buradan okunur; ad → (son kare, geldiği an)
        self.ekranlar = {}                                   # ws → {"can": bool, "suz": taban | None, "no": son görülen}

    def selam(self, app):
        p, c, bm = self.p, self.cfg, self.bm
        return {"type": "selam", "surum": 1, "sim": self.sim, "ad": c["kimlik"]["ad"], "arac": c.get("arac", "zifyr"), "hz": HZ, "sensorler": p.sonar.layout(),
                "menzil": c["park_sensors"]["range_m"], "koni": c["assist"]["sensor_cone_deg"], "direksiyon": c["geometry"]["max_steer_deg"], "aks": c["geometry"]["wheelbase_m"],
                "olculmemis": list(p.olculmemis or []), "kayit": p.kayit is not None, "gercek": self.gercek is not None, "kodlar": {k: list(v) for k, v in bm.DTC_TABLE.items()}}

    def kameralar(self, now):
        """kamera.on / kamera.arka: "var" (son 2 sn'de yeni kare geldi), "takılı değil" ya da null (takılı ama kare gelmiyor)."""
        o, kb = {}, self.cfg["konfor"].get("cizgi", {}) if isinstance(self.cfg.get("konfor"), dict) else {}
        for ad, k in (("on", "camera"), ("arka", "rear")):
            c, iz = self.app[k] if self.app else None, self.kare_izi.get(ad, (None, -9.0))
            f = getattr(c, "frame", None)
            if f is not None and f is not iz[0]:
                iz = self.kare_izi[ad] = (f, now)
            o["kamera." + ad] = "takılı değil" if c is None else "var" if now - iz[1] < 2.0 else None
            o["fov." + ad] = kb.get(ad, {}).get("fov")
        o.update({"kamera." + y: self.yan_ayna(y, now) for y in yan_kamera.YANLAR})
        return o

    def yan_ayna(self, yan, now):
        """Yan aynanın hâli. Kamerayı açmaz: yan kamera yalnız bir ekran bakarken çalışır, o yüzden boş durması arıza değildir."""
        if yan not in yan_kamera.yanlar(self.cfg):
            return "takılı değil"
        k = self.app["yan"].get(yan) if self.app else None
        return "bulunamadı" if k is None else "var" if k.frame is not None and now - k.kare_t < 2.0 else "kapalı, bakan yok"

    def olcumler(self):
        """Düz ölçüm sözlüğü. Anahtarı burada olmayan ölçüm ekranda "ölçülmüyor"dur."""
        p, now = self.p, time.monotonic()
        o = {"gaz": round(100 * p.out_t, 1), "gaz_istek": round(100 * p.inp["t"]), "dir_istek": round(100 * p.inp["s"]),
             "dir": round(p.out_s * self.cfg["geometry"]["max_steer_deg"], 1), "kilitli": bool(p.locked), "asama": p._shown if p.assist else "kapali", "engel": p.engel,
             "hiz": sayi(p.v * 3.6) if p.speed_src in ("wheel", "sim") else None, "hiz_kaynak": p.speed_src}
        for u in p.sonar.list():
            o["park." + u["id"]], o["park_st." + u["id"]] = sayi(u["d"], 3), u["st"]
        d = p.esp.d if p.esp is not None and p.esp.fresh else {}
        for k in ("ax", "ay", "az", "gx", "gy", "gz", "gt", "pitch", "roll", "odo"):
            o["imu." + k if k != "odo" else "yol"] = sayi(d.get(k), 3)
        if p.oz["konum"]["acik"]:                            # yer değil, yalnız alımın kalitesi: tanılama haritası yoktur
            o["gps.uydu"], o["gps.hdop"], o["gps.kilit"] = sayi(d.get("sats"), 0), sayi(d.get("hdop"), 1), bool(d.get("fix"))
        b = p.battery.summary()
        o.update({"pil.v": b["v"], "pil.a": b["a"], "pil.w": b["w"], "pil.pct": sayi(b["pct"], 0), "pil.mah": b["mah"] if b["takili"] else None, "pil.c": b.get("temp"), "pil.takili": b["takili"],
                  **{f"pil.h{i + 1}": x for i, x in enumerate(b.get("cells") or ())}})
        z = p.zones.summary() if p.zones else None
        if z:
            o.update({"can.yuk": z["load"], "can.isik_fps": z["fps"], "can.atlanan": z["skipped"], "can.hata": z["error"], "sarj": z["charge"].get("state") if isinstance(z["charge"], dict) else None,
                      "esc": (z["esc"] or {}).get("text")})
            for u in z["zones"]:
                k, s, son = "kart." + u["id"], p.zones.z[u["id"]], p.zones.z[u["id"]]["last"]
                if not u["takili"]:
                    continue
                canli = u["online"]
                o.update({k + ".acik": canli, k + ".durum": u["state"], k + ".c": u["temp"] if canli else None, k + ".hava": u.get("air") if canli else None, k + ".fan": u["fan"] if canli else None,
                          k + ".devir": u["rpm"] if canli else None, k + ".surum": u["fw"], k + ".yas": None if son is None else round(1000 * (p.zones.clock() - son)), k + ".kilit": u["lock"]})
                ps = s["park_stat"]
                if ps and canli:
                    o.update({k + ".park_ring": ps["ring_us"], k + ".park_atilan": ps["rejected"], k + ".park_kirli": ps["dirty"]})
                for ch, x in s["servo"].items():
                    o[f"servo.{u['id']}{ch}"], o[f"servo_hedef.{u['id']}{ch}"] = x["pos"] / 10, x["target"] / 10
        kb = getattr(p.zones, "board", None)
        if kb is not None:
            st, g = kb.status[1] if kb.status else {}, kb.power[1] if kb.power else {}
            o.update({"kopru.tur": st.get("tur_ms"), "kopru.dusen": st.get("dropped"), "kopru.bozuk": (st.get("bad") or 0) + kb.bad if st else None, "kopru.surum": st.get("fw"),
                      "servo_a": sayi(g.get("servo"))})
        if p.koruma:
            k = p.koruma.ozet()
            for ad, i in k["isi"].items():
                o[f"isi.{ad}"], o[f"isi_takili.{ad}"] = sayi(i.get("c"), 1), i.get("durum") != "yok"
            bag = k["bag"]
            o.update({"ag.gecikme": sayi(bag.get("gecikme"), 0), "ag.kayip": sayi(bag.get("kayip"), 1), "ag.sinyal": sayi(bag.get("sinyal"), 0), "ag.kademe": bag.get("kademe")})
        dz = p.dusme.ozet(p)
        for ad in ("on", "arka"):
            o["zemin_st." + ad], o["zemin." + ad] = (dz[ad]["st"], dz[ad]["d"]) if dz else ("takili_degil", None)
        i = self.islemci.oku(now)
        o.update({"pi.c": self.bm.cpu_temp(), "pi.cpu": i["cpu"], "pi.bellek": i["bellek"], "pi.fan": i["fan"], **self.kameralar(now), "isik.a": sayi(p.show.amps),
                  **{f"isik.hat{h['name']}": sayi(h["amps"]) for h in p.show.line_amps or ()}})
        return o

    def kare(self):
        z = self.p.zones
        led = getattr(z, "latest", None)
        k = {"type": "tani", "t": round(time.monotonic(), 3), "o": self.olcumler(), "dtc": z.dtc_list() if z else [], "dtc_gecmis": z.dtc_past() if z else [],
             "led": base64.b64encode(led).decode() if led else None}
        if self.gercek:
            k["g"] = self.gercek()
        return k

    def iste(self, ws, d):
        """Ekranın isteği: yalnız hangi CAN karelerini görmek istediği. Araca giden bir yol yoktur."""
        e = self.ekranlar.get(ws)
        if e is None or d.get("type") != "can":
            return
        suz = d.get("suz")
        e["can"], e["suz"] = d.get("acik") is True, suz if isinstance(suz, int) and not isinstance(suz, bool) and suz in KARE else None
        self._can_bak()

    def _can_bak(self):
        self.can.tak() if any(e["can"] for e in self.ekranlar.values()) else self.can.cikar()

    def ekle(self, ws):
        self.ekranlar[ws] = {"can": False, "suz": None, "no": 0}

    def cikar(self, ws):
        self.ekranlar.pop(ws, None)
        self._can_bak()


def tek_kare(cam):
    """Kameranın bir karesi, yoksa None. Akış açmaz: kaç ekran bakarsa baksın kamera başına saniyede en çok 1/KAMERA_TAZE_S kare istenir."""
    def taze(en_cok):
        f, t = cam.frame, getattr(cam, "kare_t", None)
        return f if f is not None and t is not None and time.monotonic() - t < en_cok else None
    f = taze(KAMERA_TAZE_S)
    if f is None:
        f = (cam.tek if hasattr(cam, "tek") else cam.wait)(1.0)
        if getattr(cam, "kare_t", None) is not None:         # donmuş kare yeni diye gösterilmez
            f = taze(KAMERA_ESKI_S)
    return None if getattr(cam, "gizli", False) else f


def kur(app, pilot, cfg, sim):
    from aiohttp import WSMsgType, web

    from bakim_web import BASLIK, sahip_mi
    from studyo import baslik
    from yetki import Hata
    kapi = app["kapi"]
    k = app["tani"] = Tani(pilot, cfg, sim)
    k.app = app
    ust = baslik((HERE / "static" / "tani.html").read_text(encoding="utf-8"))

    async def sayfa(request):
        ad = "tani.html" if sahip_mi(request) else "bakim-kapali.html"
        return web.FileResponse(HERE / "static" / ad, status=200 if ad == "tani.html" else 403, headers=ust if ad == "tani.html" else BASLIK)

    async def ws_tani(request):
        if not sahip_mi(request):
            raise Hata("yetki", "Bu sayfa yalnız araç sahibine açık.", 403)
        if len(k.ekranlar) >= EN_COK:
            raise Hata("cok", f"Aynı anda en çok {EN_COK} tanı ekranı açılabilir.", 429)
        o = request["oturum"]
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)
        k.ekle(ws)

        async def yolla():
            bozuk = False
            try:
                await ws.send_json(k.selam(app))
            except Exception:
                log.exception("Tanı ekranı açılamadı")
                await ws.close(code=1011)
            while not ws.closed:
                try:
                    d, e = k.kare(), k.ekranlar.get(ws)
                    if e and e["can"]:
                        d["can"] = k.can.ozet(e["suz"], e["no"])
                        e["no"] = d["can"]["no"]
                except Exception:                            # ekran bozulsa da sürüş ve öbür sayfalar sürsün; ekran "veri gelmiyor" der
                    if not bozuk:
                        log.exception("Tanı karesi hazırlanamadı")
                    bozuk, d = True, {"type": "hata"}
                await ws.send_json(d)
                await asyncio.sleep(1 / HZ)
        g = asyncio.ensure_future(yolla())
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    d = json.loads(msg.data)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(d, dict):
                    continue
                if d.get("type") == "stop":
                    kapi.y.dur(o)
                    log.warning("STOP: tanı ekranı")
                else:
                    k.iste(ws, d)
        finally:
            g.cancel()
            k.cikar(ws)
            kapi.ayrildi(bag)
        return ws

    async def kamera(request):
        """GET /tani/kamera/<on|arka|sol|sag>.jpg: tek kare. 404 takılı değil, 423 gizlilik açık, 503 kare gelmedi."""
        if not sahip_mi(request):
            raise Hata("yetki", "Bu sayfa yalnız araç sahibine açık.", 403)
        yan = request.match_info["yan"]
        cam = app["yan"].get(yan) if yan in yan_kamera.YANLAR else app["camera" if yan == "on" else "rear"]
        if cam is None:
            return web.Response(status=404)
        f = None if getattr(cam, "gizli", False) else await asyncio.get_running_loop().run_in_executor(yan_kamera.IS, tek_kare, cam)
        if f is None:
            return web.Response(status=423 if getattr(cam, "gizli", False) else 503)
        return web.Response(body=f, content_type="image/jpeg", headers={"Cache-Control": "no-store"})
    app.router.add_get("/tani", sayfa)
    app.router.add_get("/tani/kamera/{yan:on|arka|sol|sag}.jpg", kamera)
    app.router.add_get("/ws/tani", ws_tani)
    return k
