# -*- coding: utf-8 -*-
"""Nöbet: araç park hâlindeyken biri ona dokunursa fotoğraf çeker, araçta saklar, sahibin ekranında bildirir. Anlatım: nobet-modu.md

Kurallar:
  · Motor asla dönmez: nöbet açıkken Pilot gazı ve direksiyonu hiç hesaplamaz, çıkış nötrdür. Nöbet kapanınca gaz önce bırakılmalıdır.
  · Yalnız elle açılır; açılışta kendiliğinden başlamaz. Pil düşünce, ölçüm susunca, araç kapatılınca kendini kapatır ve nedenini yazar.
  · Kamera ancak ışığı yanarken çeker. Işık gösterilemiyorsa (kart yok, hat kopuk) o kameradan fotoğraf alınmaz.
  · İnternet yok: olaylar yalnız araçta durur; sayı ve alan sınırı aşılınca en eskisi silinir."""
import asyncio
import json
import logging
import math
import os
import queue
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path

import goruntu
from olaylar import OLAYLAR

log = logging.getLogger("zifyr")

VARSAYILAN = {
    "klasor": "~/.local/share/zifyr/nobet",
    "kurulum_s": 10.0,                   # açtıktan sonra uzaklaşma süresi
    "egim_derece": 3.0, "sarsinti_g": 0.12, "donus_dps": 12.0, "teker_mps": 0.05,
    "ara_s": 20.0,                       # aynı kurcalama bu süre içinde yeni olay sayılmaz
    "foto": 3, "foto_ara_s": 0.7,        # olay başına kare, kamera başına
    "kamera_hareket": False,             # true: araca dokunulmadan, önünde hareket görülünce de olay
    "olay_en_cok": 60, "alan_mb": 100, "bos_birak_mb": 300,
    "pil_yuzde": 30,                     # altında nöbet kapanır
}
ISIK = (0.55, 0.0, 0.0)                  # kamera ışığı: önde ve arkada ortadaki ikişer LED, sabit kırmızı
KAM_AD = {"on": "Ön kamera", "arka": "Arka kamera"}
KAM_KART = {"on": "F", "arka": "R"}
FOTO = re.compile(r"^(on|arka)-\d\.jpg$")
SUSMA_S = 5.0                            # hareket sensörü bu kadar susarsa nöbet kapanır


def ayarla(cfg):
    c = {**VARSAYILAN, **{k: v for k, v in (cfg.get("nobet") or {}).items() if not k.startswith("_")}}
    fazla = set(c) - set(VARSAYILAN)
    if fazla:
        raise ValueError(f"config.json → nobet: bilinmeyen {', '.join(sorted(fazla))}")
    for k, v in c.items():
        if k == "klasor":
            continue
        if k == "kamera_hareket":
            if not isinstance(v, bool):
                raise ValueError("config.json → nobet.kamera_hareket: true ya da false")
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise ValueError(f"config.json → nobet.{k}: sıfırdan büyük sayı")
    if not 1 <= c["foto"] <= 9 or not 10 <= c["pil_yuzde"] <= 90:
        raise ValueError("config.json → nobet: foto 1…9, pil_yuzde 10…90")
    return c


class Depo:
    """<klasör>/<no>/olay.json + on-1.jpg… Yazma ayrı iş parçacığında çağrılır."""

    def __init__(self, kok, c):
        self.kok, self.c, self.kilit = Path(kok).expanduser(), c, threading.Lock()
        self.olaylar, self.hata, self.gorulen = [], None, 0
        try:
            self.gorulen = int((self.kok / "gorulen").read_text())
        except (OSError, ValueError):
            pass
        try:
            dizinler = sorted((d for d in self.kok.iterdir() if d.name.isdigit()), key=lambda d: int(d.name))
        except OSError:
            dizinler = []
        for d in dizinler:
            try:
                o = json.loads((d / "olay.json").read_text(encoding="utf-8"))
                boy = {f.name: f.stat().st_size for f in d.iterdir() if FOTO.match(f.name)}
                self.olaylar.append({"no": int(d.name), "zaman": o.get("zaman"), "neden": str(o["neden"]), "fotosuz": o.get("fotosuz"),
                                     "foto": sorted(boy, key=self._sirala), "boyut": sum(boy.values())})
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                shutil.rmtree(d, ignore_errors=True)         # yarım kalmış yazma: elektrik kesilmiş
        self.son_no = max([o["no"] for o in self.olaylar] + [self.gorulen])

    @staticmethod
    def _sirala(ad):
        return ad.split("-")[1], ad.startswith("arka")

    def yeni(self):
        return sum(o["no"] > self.gorulen for o in list(self.olaylar))

    def yaz(self, zaman, neden, fotolar, fotosuz=None):
        """fotolar: [(ad, jpeg)]. Önce geçici klasöre, sonra tek adımda yerine: yarım olay görünmez."""
        with self.kilit:
            no, self.son_no = self.son_no + 1, self.son_no + 1
            gec, d = self.kok / f".{no}.yeni", self.kok / str(no)
            try:
                self.kok.mkdir(parents=True, exist_ok=True)
                if fotolar and shutil.disk_usage(self.kok).free < self.c["bos_birak_mb"] * 1e6:
                    fotolar, fotosuz = [], "bellekte yer yok"
                shutil.rmtree(gec, ignore_errors=True)
                gec.mkdir()
                for ad, veri in fotolar:
                    (gec / ad).write_bytes(veri)
                with open(gec / "olay.json", "w", encoding="utf-8") as f:
                    json.dump({"zaman": zaman, "neden": neden, "fotosuz": fotosuz}, f, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(gec, d)
                self.hata = None
            except OSError as exc:
                log.error("Nöbet kaydı yazılamadı: %s", exc)
                self.hata = "Fotoğraf saklanamadı, belleği kontrol et"
                shutil.rmtree(gec, ignore_errors=True)
                fotolar = []                                 # olay yine bildirilir, yalnız fotoğrafı yok
                fotosuz = "belleğe yazılamadı"
            self.olaylar.append({"no": no, "zaman": zaman, "neden": neden, "fotosuz": fotosuz,
                                 "foto": sorted((a for a, _ in fotolar), key=self._sirala), "boyut": sum(len(v) for _, v in fotolar)})
            while len(self.olaylar) > 1 and (len(self.olaylar) > self.c["olay_en_cok"] or sum(o["boyut"] for o in self.olaylar) > self.c["alan_mb"] * 1e6):
                shutil.rmtree(self.kok / str(self.olaylar.pop(0)["no"]), ignore_errors=True)
            return no

    def sil(self, no=None):
        """Bir olayı ya da (no None) hepsini siler."""
        with self.kilit:
            kalan = [] if no is None else [o for o in self.olaylar if o["no"] != no]
            for o in self.olaylar:
                if o not in kalan:
                    d = self.kok / str(o["no"])
                    shutil.rmtree(d, ignore_errors=True)
                    if d.exists():
                        raise OSError(f"{d} silinemedi")
            self.olaylar = kalan

    def goruldu(self, no):
        """Yalnız ekranda listelenenler görülmüş sayılır: o sırada gelen yeni olay yeni kalır."""
        with self.kilit:
            no = min(int(no), self.son_no)
            if no <= self.gorulen:
                return
            self.gorulen = no
            try:
                gec = self.kok / ".gorulen"
                gec.write_text(str(no))
                os.replace(gec, self.kok / "gorulen")
            except OSError as exc:
                log.warning("Nöbet: görüldü bilgisi yazılamadı (%s)", exc)

    def foto(self, no, ad):
        if not FOTO.match(ad) or not any(o["no"] == no and ad in o["foto"] for o in list(self.olaylar)):
            raise FileNotFoundError(ad)
        return (self.kok / str(no) / ad).read_bytes()


class Hareket:
    """Duran araçta dokunma: eğilme, sarsıntı, dönme, teker. Sıfır noktası kurulum sırasında alınır ve sakinken yavaşça izlenir."""

    def __init__(self, c):
        self.c = c
        self.sifirla()

    def sifirla(self):
        self.ref = self.lp = None        # duruş vektörü (g) ve yumuşatılmış ivme
        self.gz0, self.t, self.egik, self.don, self.durgun, self.vurus = 0.0, None, 0.0, 0.0, 0.0, []

    def _al(self, d):
        g = tuple(d.get(k) for k in ("ax", "ay", "az"))
        if any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in g):
            return None
        w = d.get("gz")
        return g, w if isinstance(w, (int, float)) and math.isfinite(w) else 0.0

    def ogren(self, t, d):
        """Kurulum süresi: ortalama duruş."""
        s = self._al(d)
        if s:
            k = 1.0 if self.ref is None else 0.05
            self.ref = s[0] if self.ref is None else tuple(a + (b - a) * k for a, b in zip(self.ref, s[0]))
            self.lp, self.gz0, self.t = self.ref, self.gz0 + (s[1] - self.gz0) * k, t

    def adim(self, t, d, v):
        """Yeni ölçüm. Dönüş: neden (metin) ya da None."""
        s, c = self._al(d), self.c
        if s is None:
            return None
        if self.ref is None:
            self.ogren(t, d)
            return None
        dt, self.t = min(0.1, max(0.0, t - self.t)), t
        g, gz = s[0], s[1] - self.gz0
        self.lp = tuple(a + (b - a) * min(1.0, dt / 0.25) for a, b in zip(self.lp, g))
        fark = math.dist(g, self.lp)
        boy = math.hypot(*self.lp) * math.hypot(*self.ref) or 1.0
        aci = math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(self.lp, self.ref)) / boy))))
        self.egik = self.egik + dt if aci > c["egim_derece"] else 0.0
        self.don = self.don + dt if abs(gz) > c["donus_dps"] else 0.0
        if fark > c["sarsinti_g"]:
            self.vurus.append(t)
        self.vurus = [x for x in self.vurus if t - x < 0.5]
        self.durgun = self.durgun + dt if fark < c["sarsinti_g"] / 2 and self.don == 0 else 0.0
        if self.egik > 0 and self.durgun > 10.0:                     # başka bir duruşla bırakıldı: yeni sıfır burası
            self.ref, self.egik = self.lp, 0.0
        if v is not None and abs(v) > c["teker_mps"]:
            return "Araç itildi"
        if self.egik >= 0.3:
            return "Araç kaldırıldı ya da eğildi"
        if self.don >= 0.15:
            return "Araç çevrildi"
        if len(self.vurus) >= 3 or fark > 4 * c["sarsinti_g"]:       # tek küçük tık (kapı çarpması, adım) sayılmaz
            return "Araç sarsıldı"
        if fark < c["sarsinti_g"] / 2 and self.egik == 0:            # ısınma kaymasını izle; saatler içinde yanlış uyarı vermesin
            k = dt / 60.0
            self.ref = tuple(a + (b - a) * k for a, b in zip(self.ref, self.lp))
            self.gz0 += gz * k
        return None


class Nobet:
    def __init__(self, cfg, sim=False, klasor=None):
        self.c, self.sim = ayarla(cfg), sim
        self.depo = Depo(klasor or (Path(tempfile.gettempdir()) / "zifyr-benzetim-nobet" if sim else self.c["klasor"]), self.c)
        self.kam = {}                    # "on" / "arka": .frame ve .wait() olan kamera
        self.acik, self.t0, self.kapanis = False, 0.0, None
        self.isikli = {}                 # kamera → ışığı ne zamandır yanıyor
        self.hareket = Hareket(self.c)
        self._son_olay, self._sakin, self._veri_t, self._ornek_t, self._pil_t = -1e9, -1e9, 0.0, None, None
        self._disari = self._kam_neden = None
        self._is, self._dur, self._gzl = queue.Queue(maxsize=8), threading.Event(), None
        self.cekiyor = False             # olay görüldü, fotoğraf çekilip yazılıyor
        self.sim_ek = (0.0, {})          # yalnız benzetim: (bitiş anı, ivme / dönüş farkı)
        self._abone = OLAYLAR.abone(self._olay)

    # ---- açma / kapama ----
    def engel(self, p):
        """Nöbet neden açılamaz (metin) ya da None."""
        pil = p.battery
        if abs(p.v) > 0.05 or abs(p.inp["t"]) > 0.02:
            return "Önce aracı durdur"
        if p.service:
            return "Önce bakım modunu kapat"
        if p.power.state in ("stopping", "shut"):
            return "Araç kapanıyor, birazdan yeniden dene"
        if pil.pct is None or pil.state == "unknown":
            return "Pil ölçülmüyor, nöbet kendini kapatamaz"
        if pil.state != "ok" or pil.pct <= self.c["pil_yuzde"]:
            return f"Pil %{self.c['pil_yuzde']:.0f} üstünde olmalı"
        if not (p.esp and p.esp.fresh) or not getattr(p.esp, "imu_var", True):
            return "Hareket sensörü ölçmüyor"
        return None

    def ac(self, p, now=None):
        now = time.monotonic() if now is None else now
        if self.acik:
            return None
        neden = self.engel(p)
        if neden:
            return neden
        self.acik, self.t0, self.kapanis = True, now, None
        self.hareket.sifirla()
        self.isikli, self._son_olay, self._sakin = {}, -1e9, -1e9
        self._veri_t, self._ornek_t, self._pil_t, self._disari, self._kam_neden = now, None, None, None, None
        self._dur = threading.Event()
        threading.Thread(target=self._calis, args=(self._dur,), daemon=True, name="nobet").start()
        if self.c["kamera_hareket"] and self.kam and goruntu.var_mi():
            threading.Thread(target=self._izle, args=(self._dur,), daemon=True, name="nobet-kamera").start()
        log.warning("Nöbet açık")
        p.apply()                        # çıkış aynı anda nötr
        return None

    def kapat(self, p, neden=None, now=None):
        """neden None: sahip kapattı."""
        if not self.acik:
            return
        now = time.monotonic() if now is None else now
        self.acik, self.kapanis, self.isikli = False, neden, {}
        self._dur.set()
        p.birak = True                                       # basılı duran gazla kalkmasın
        p.armed_at = max(p.armed_at, now + 2.0)              # motor sürücüsü yeniden nötrde beklesin
        log.warning("Nöbet kapandı%s", f": {neden}" if neden else "")
        if neden:
            p.notice = (f"Nöbet kapandı: {neden}", now)

    # ---- sürüş çevriminden, 50 Hz ----
    def adim(self, now, p):
        if not self.acik:
            return
        if p.power.state in ("stopping", "shut"):
            return self.kapat(p, "araç kapatıldı", now)
        if p.service:
            return self.kapat(p, "bakım modu açıldı", now)
        b = p.battery
        if b.pct is None or b.state != "ok" or b.pct <= self.c["pil_yuzde"]:
            self._pil_t = self._pil_t or now
            if now - self._pil_t > 10:
                return self.kapat(p, "pil ölçülmüyor" if b.pct is None else "pil azaldı", now)
        else:
            self._pil_t = None
        esp, yeni = p.esp, False
        if esp and esp.fresh:
            self._veri_t, yeni, self._ornek_t = now, esp.t != self._ornek_t, esp.t
        elif now - self._veri_t > SUSMA_S:
            return self.kapat(p, "hareket sensörü sustu", now)
        self._isik_bak(now, p)
        neden = None
        if yeni:
            d = esp.d
            if self.sim and now < self.sim_ek[0]:
                d = {**d, **{k: (d.get(k) or 0.0) + v for k, v in self.sim_ek[1].items()}}
            if now - self.t0 < self.c["kurulum_s"]:
                self.hareket.ogren(now, d)
            else:
                neden = self.hareket.adim(now, d, esp.wheel_speed() if not esp.sim else None)
        disari, self._disari = self._disari, None
        kam, self._kam_neden = self._kam_neden, None
        if now - self.t0 < self.c["kurulum_s"]:
            return
        neden = neden or disari or kam
        if neden is None:
            return
        if now - self._son_olay > self.c["ara_s"] and now - self._sakin >= 3.0:
            self._bildir(now, p, neden)
        self._sakin = now                                    # süren kurcalama tek olaydır

    def _bildir(self, now, p, neden):
        self._son_olay = now
        saat = time.time()
        kam = [k for k in self.kam if k in self.isikli and now - self.isikli[k] > 0.3]
        try:
            self._is.put_nowait((saat if saat > 1.7e9 else None, neden, kam))
        except queue.Full:
            log.warning("Nöbet: yazma yetişmiyor, olay fotoğrafsız")
        p.notice = (f"Nöbet: {neden[0].lower()}{neden[1:]}", now)
        log.warning("Nöbet olayı: %s", neden)

    def _olay(self, o):
        """Olay yolu: başka modülün gördüğü kurcalama da olaydır (hareket.py); burada bir kez sayılır."""
        if self.acik and o["ad"] == "kurcalama" and o["evre"] != "bitti":
            self._disari = "Araç hareket ettirildi"

    # ---- ışık ----
    def _isik_bak(self, now, p):
        for k in self.kam:
            if isik_yanar(p.lights, KAM_KART[k]):
                self.isikli.setdefault(k, now)
            else:
                self.isikli.pop(k, None)

    def isik(self, out, px):
        """LED karesi: nöbette bütün ışıklar söner, kamerası olan uçta ortadaki iki LED yanar. Işık ayarı bunu kapatamaz."""
        if not self.acik:
            return out
        yeni = [(0.0, 0.0, 0.0)] * len(out)
        for k, bolge in (("on", "v"), ("arka", "tail")):
            if k in self.kam:
                orta = sorted((i for i, q in enumerate(px) if q[0] == bolge), key=lambda i: abs(px[i][4]))[:2]
                for i in orta:
                    yeni[i] = ISIK
        return yeni

    # ---- fotoğraf ----
    def _kare(self, kam):
        """Bundan sonraki taze kare; kamera donmuşsa None (eski kare yeni diye saklanmaz)."""
        eski, son = kam.frame, time.monotonic() + 1.0
        while time.monotonic() < son:
            y = kam.wait(0.3)
            if y is not None and y is not eski:
                return y
        return None

    def _calis(self, dur):
        while not (dur.is_set() and self._is.empty()):
            try:
                saat, neden, kam = self._is.get(timeout=0.3)
            except queue.Empty:
                continue
            fotolar, self.cekiyor = [], True
            for i in range(int(self.c["foto"])):
                for k in kam:
                    if not dur.is_set() and k in self.isikli and (y := self._kare(self.kam[k])):
                        fotolar.append((f"{k}-{i + 1}.jpg", y))
                if i + 1 < self.c["foto"] and kam:
                    dur.wait(self.c["foto_ara_s"])
            if any(getattr(k, "gizli", False) for k in self.kam.values()):      # çekerken perde indi: hiçbiri yazılmaz
                fotolar = []
            self.depo.yaz(saat, neden, fotolar, None if fotolar else "gizlilik açık" if any(getattr(k, "gizli", False) for k in self.kam.values()) else "kamera takılı değil" if not self.kam else "kamera ışığı yanmıyor" if not kam else "kamera görüntü vermedi")
            self.cekiyor = False

    def _izle(self, dur):
        """İsteğe bağlı: önünde hareket. Saniyede iki kare, 160 × 120 gri, blok ortalaması."""
        eski, art = {}, {}
        while not dur.wait(0.5):
            for k, kam in self.kam.items():
                g = goruntu.gri(kam.frame) if k in self.isikli and kam.frame else None
                if g is None:
                    eski.pop(k, None)
                    continue
                b = goruntu.blok_ort(g)
                oran = goruntu.degisen(eski[k], b) if k in eski else 0.0
                eski[k] = b
                art[k] = art.get(k, 0) + 1 if 0.03 < oran < 0.7 else 0       # karenin tamamı değiştiyse ışık açılmıştır
                if art[k] >= 2 and sum(b) / len(b) >= 30:
                    self._kam_neden = f"{KAM_AD[k]} hareket gördü"

    # ---- panel ----
    def ozet(self, now=None):
        now = time.monotonic() if now is None else now
        kalan = max(0.0, self.c["kurulum_s"] - (now - self.t0)) if self.acik else 0.0
        return {"acik": self.acik, "kalan": math.ceil(kalan), "yeni": self.depo.yeni(), "son": self.depo.son_no, "sayi": len(self.depo.olaylar),
                "kam": list(self.kam), "isik": sorted(self.isikli), "cekiyor": self.cekiyor, "hata": self.depo.hata, "kapanis": self.kapanis}

    def bitir(self):
        self._abone()
        self._dur.set()


def isik_yanar(lights, kart):
    """O uçtaki LED'lere kare gerçekten gidiyor mu? Bölge kartı çevrimiçi ve çalışır durumda, ya da USB ışık denetleyicisi bağlı."""
    z = getattr(lights, "z", None)
    if isinstance(z, dict):
        q = z.get(kart) or {}
        return bool(q.get("online")) and q.get("state") == 2 and not q.get("reject")      # 2: ZS_RUN, kareyi yalnız bu durumda gösterir
    return getattr(lights, "ser", None) is not None


def web_kur(app, n):
    """/nobet/… uçları yetki.py'nin misafir listesinde yok: yalnız sahibe açık."""
    from aiohttp import web
    p = app["pilot"]

    async def is_(f, *a):
        return await asyncio.get_running_loop().run_in_executor(None, f, *a)

    def emir(req):
        if req.headers.get("X-Zifyr") != "1":
            raise web.HTTPForbidden(text="İzin yok")

    def durum():
        r = web.json_response({"durum": n.ozet(), "engel": None if n.acik else n.engel(p), "olaylar": n.depo.olaylar[::-1],
                               "sinir": {"olay": n.c["olay_en_cok"], "mb": n.c["alan_mb"], "pil": n.c["pil_yuzde"], "kurulum": n.c["kurulum_s"]}})
        r.headers["Cache-Control"] = "no-store"
        return r

    async def liste(req):
        return durum()

    async def ac(req):
        emir(req)
        neden = p.yok("nobet") or n.ac(p)
        if neden:
            raise web.HTTPConflict(text=neden)
        return durum()

    async def kapat(req):
        emir(req)
        n.kapat(p)
        return durum()

    async def sil(req):
        emir(req)
        no = req.match_info.get("no")
        try:
            await is_(n.depo.sil, None if no is None else int(no))
        except OSError as exc:
            log.warning("Nöbet: %s", exc)
            raise web.HTTPServiceUnavailable(text="Silinemedi")
        return durum()

    async def goruldu(req):
        emir(req)
        await is_(n.depo.goruldu, int(req.match_info["no"]))
        return durum()

    async def foto(req):
        try:
            v = await is_(n.depo.foto, int(req.match_info["no"]), req.match_info["ad"])
        except OSError:
            raise web.HTTPNotFound(text="Fotoğraf bulunamadı")
        return web.Response(body=v, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    r = app.router
    r.add_get("/nobet/liste", liste)
    r.add_post("/nobet/ac", ac)
    r.add_post("/nobet/kapat", kapat)
    r.add_post("/nobet/sil", sil)
    r.add_post(r"/nobet/{no:\d{1,9}}/sil", sil)
    r.add_post(r"/nobet/{no:\d{1,9}}/goruldu", goruldu)
    r.add_get(r"/nobet/{no:\d{1,9}}/{ad}", foto)
