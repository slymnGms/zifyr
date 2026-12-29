# -*- coding: utf-8 -*-
"""Sürüş konforu: hız sabitleme, otomatik far, performans ölçümü, fotoğraf, dönüş sinyali ve karşılama ışığının sürüş döngüsüne bağlandığı tek yer
(surus-konforu.md). Eğerek direksiyon yalnız telefondadır (static/surus-konfor.js).

zifyr.py yalnız şunları çağırır: Konfor(cfg, pilot), girdi, gaz, koptu, far_elle, adim, isik, hello,
baglandi, ozet, mesaj ve kur(app, pilot, kamera)."""
import asyncio
import copy
import json
import logging
import os
import time

import disk
import foto
import hiz_sabit
import isik_ek
import kor_nokta
import oto_far
import performans
import yerler

log = logging.getLogger("zifyr")

VARSAYILAN = {
    # Hız sabitleme. direksiyon_deg / yanal_mps2: aşılınca bırakır. pay_mps: yokuş ve zayıf pil için hedefin üstüne en çok
    # eklenen gaz (m/sn karşılığı). artis_s: gazın en hızlı artışı (çıkış / sn). tazelik_s: teker verisi bundan eskiyse bırakır.
    "sabit": {"en_dusuk_kmsa": 3.0, "en_yuksek_kmsa": 12.0, "direksiyon_deg": 12.0, "yanal_mps2": 4.0,
              "kp": 0.6, "ki": 0.5, "pay_mps": 1.2, "artis_s": 0.15, "tazelik_s": 0.3},
    # Otomatik far. poz: durak (CSI pozlaması), ort: 0–255 (USB parlaklığı). Eşikler TAHMİNDİR, araçta ölçülecek.
    "far": {"poz": {"karanlik": 2.0, "aydinlik": 3.5, "pay": 1.0, "tavan": 8.0},
            "ort": {"karanlik": 45, "aydinlik": 80, "pay": 25, "tavan": 150},
            "yanma_s": 1.5, "sonme_s": 6.0, "oturma_s": 2.5, "en_az_yanik_s": 10.0, "yanlis_s": 20.0, "unut_s": 300.0},
    # Performans. olcek: teker çapındaki belirsizlik payı. kayma_mps2: lastiğin veremeyeceği ivme (patinaj belirtisi).
    "olcum": {"hedef_kmsa": 20.0, "fren_en_az_kmsa": 7.0, "egim_deg": 2.0, "olcek": 0.03, "kayma_mps2": 9.0,
              "sure_s": 15.0, "bekleme_s": 120.0, "gecmis": 50, "dosya": "~/.config/zifyr/olcumler.json"},
    "foto": {"klasor": "~/.local/share/zifyr/foto", "en_cok": 300, "kota_mb": 500, "bos_mb": 1000, "geri_al_s": 30.0},
    # Kamerada yol çizgisi. Yer 3D modelden: y yerden yükseklik, z tekerlek açıklığının ortasından öne (+) / arkaya (−), egim aşağı
    # bakış, fov yatay görüş. Merceğin fov'u ve yer araçta ölçülene kadar kalibre false: ekranda "yaklaşık" yazar.
    # ayna: kamera görüntüyü kendisi aynalıyorsa true (çoğu geri görüş kamerası); false ise ekran aynalar.
    "cizgi": {"kalibre": False, "on": {"y": 0.135, "z": 0.27, "egim": 7.0, "fov": 92.0},
              "arka": {"y": 0.15, "z": -0.235, "egim": 13.0, "fov": 100.0, "ayna": False}},
    # Karşılama ışığı: son telefon ayrılalı bekleme_s geçmeden yinelenmez. Ekrandaki anahtar acik'ı ezer ve dosyada saklanır.
    "selam": {"acik": True, "bekleme_s": 600.0, "dosya": "~/.config/zifyr/konfor.json"},
}


# Gerçek sürüş kipi: acik ana anahtar, ötekiler tek tek kapatılır. ses ve ayna yalnız ekranı ilgilendirir.
GERCEK = {"acik": False, "sinyal": True, "ses": True, "ayna": True, "kor": True}


BASILI_S = 0.35                                              # tuş bundan uzun basılıysa selektördür; ekranlarda da aynı


def ayar(cfg):
    c = copy.deepcopy(VARSAYILAN)

    def kat(a, b, yer):
        for k, v in b.items():
            if k.startswith("_"):
                continue
            if k not in a:
                raise ValueError(f"config.json → {yer}: bilinmeyen {k!r}")
            if isinstance(a[k], dict) and isinstance(v, dict):
                kat(a[k], v, f"{yer}.{k}")
            elif isinstance(a[k], bool) != isinstance(v, bool) or isinstance(a[k], str) != isinstance(v, str) or not isinstance(v, (str, int, float)):
                raise ValueError(f"config.json → {yer}.{k}: değer türü yanlış")
            else:
                a[k] = v
    kat(c, cfg.get("konfor") or {}, "konfor")
    for ad in ("on", "arka"):
        x = c["cizgi"][ad]
        if not (0.02 <= x["y"] <= 0.5 and -1 <= x["z"] <= 1 and -10 <= x["egim"] <= 60 and 30 <= x["fov"] <= 150):
            raise ValueError(f"config.json → konfor.cizgi.{ad}: y 0,02–0,5 · z −1–1 · egim −10–60 · fov 30–150 olmalı")
    return c


class Konfor:
    def __init__(self, cfg, pilot):
        self.c, self.p = ayar(cfg), pilot
        self.sabit = hiz_sabit.HizSabit(self.c["sabit"])
        self.far = oto_far.OtoFar(self.c["far"])
        self.olcer = oto_far.IsikOlcer(None)
        e = cfg["esp32"]
        self.olcum = performans.Performans(self.c["olcum"], e["wheel_d_m"], e["pulses_per_rev"])
        self.foto = foto.Fotograf(self.c["foto"])
        self.cekiyor = False
        self.sinyal, self.elle, self.yon = isik_ek.Sinyal(), isik_ek.ElleSinyal(), 0
        self.gercek = dict(GERCEK)
        self.kor, self.kor_son, self.selektor = kor_nokta.KorNokta(), None, isik_ek.Selektor()
        self._sinyal_tus = set()                             # basılı duran sinyal düğmeleri
        self._far_t, self._korna_kol = None, False           # oyun kolunda basılı duran Far ve Korna tuşu
        self.selam = isik_ek.Selam(self.c["selam"]["acik"], self.c["selam"]["bekleme_s"])
        self.bul = isik_ek.Bul()
        self.dosya, self.oran, self.ekranlar = None, 4 / 3, ()
        self._mesaj = (0, "")
        self._isler = set()

    def soyle(self, yazi):
        self._mesaj = (self._mesaj[0] + 1, yazi)

    # ---- sürüş döngüsü (Pilot) ----
    def _birak(self, neden):
        if neden and self.sabit.birak(neden):
            log.warning("hız sabitleme bıraktı: %s", neden)
            self.soyle(f"Hız sabitleme kapandı: {neden}")

    def girdi(self, kim, t, s):
        """Sürücü komutu uygulanmadan önce."""
        now = time.monotonic()
        self._birak(self.sabit.girdi(kim, t, s, now) or self.sabit.denetle(self.p, now, s))

    def denetle(self, now):
        self._birak(self.sabit.denetle(self.p, now))

    def gaz(self, out, t, boost, limit, now):
        self.denetle(now)
        return self.sabit.gaz(out, t, boost, self.p, limit, now)

    def koptu(self):
        """Pilot.release: tarayıcı sustu, ekran kapandı ya da oyun kolu koptu."""
        self.sabit.son_t = 0.0
        self._birak("Bağlantı koptu")
        self.olcum.iptal("Bağlantı koptu")
        self.elle.sondur()
        self._sinyal_tus.clear()
        self.selektor.tut(0.0, False)
        self._far_t = None
        self.korna_kol(False)

    def sabitle(self, acik, kim):
        """acik None: değiştir (oyun kolu düğmesi)."""
        acik = not self.sabit.acik if acik is None else acik
        if not acik:
            self._birak("STOP’a basıldı" if self.p.locked else "Sen kapattın")
        elif not self.sabit.acik:
            neden = self.sabit.ac(self.p, kim, time.monotonic())
            if neden:
                self.soyle(f"Hız sabitlenemedi: {neden}")
            else:
                log.info("hız sabitleme: %.1f km/sa", self.sabit.hedef * 3.6)

    # ---- far ----
    def far_elle(self):
        """Far düğmesi (panel, oyun kolu): elle seçim otomatiği kapatır."""
        if self.far.acik:
            self._far_oto(False)

    def far_tus(self, basili):
        """Oyun kolunun Far tuşu: kısa basış farı açar ya da kapatır, basılı tutmak selektördür."""
        now = time.monotonic()
        if basili:
            self._far_t = now
        elif self._far_t is not None:
            kisa, self._far_t = now - self._far_t < BASILI_S, None
            self.selektor.tut(now, False)
            if kisa:
                self.p.toggle("head")

    def korna_kol(self, basili):
        """Oyun kolunun Korna tuşu: basılı tutuldukça çalar; en uzun süre ve dinlenme arac_sesi.py'dedir."""
        if self.p.arac_sesi and basili != self._korna_kol:
            self.p.arac_sesi.korna("kol", "sahip", basili, time.monotonic())
        self._korna_kol = basili

    def _tus_adim(self, now):
        if self._far_t is not None and now - self._far_t >= BASILI_S and self.selektor.t0 is None:
            self.selektor.tut(now, True)
        if self._korna_kol and self.p.arac_sesi:
            self.p.arac_sesi.korna("kol", "sahip", True, now)

    def _far_oto(self, acik):
        neden = self.olcer.neden if acik else None
        if neden:
            return self.soyle(neden)
        self.far.sec(acik, self.p.head)
        self.olcer.ac(acik)

    def _far_adim(self, now):
        if not self.far.acik:
            return
        if now - self.olcer.t > 4.0:
            self._far_oto(False)
            self.soyle("Kamera durdu, otomatik far kapandı")
        elif self.olcer.deger is not None:
            self.p.head = self.far.adim(now, self.olcer.deger, self.olcer.tur)

    # ---- ışık ve kamera çizgisi ----
    def selam_engeli(self, now):
        """Sürüş, uyarı ya da başka bir ışık gösterisi varken selam verilmez."""
        p = self.p
        return bool(p.locked or p.ariza or p.service or p.park or p.isi_kilit or p.pi_sicak or p.zone_hold or p.sensorsuz
                    or p.battery.stop or p.battery.state in ("low", "cutoff") or p._shown != "free" or p.akim.kisik
                    or p.yardim.dortlu.neden
                    or (p.zones and any(d["sev"] != "B" for d in p.zones.dtc_list()))
                    or abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or p.inp["t"] or p.power.state not in ("on", "off")
                    or now - p.show.wake_at < p.show.WAKE_S)

    # ---- gerçek sürüş kipi (gercek-surus.md) ----
    def gercek_etkin(self):
        """Kip araçta saklanır; misafir ve çocuk sürerken, araç kendi giderken uygulanmaz: o zaman sinyali araç verir."""
        y, m = self.p.yetki, self.p.isik_merkez
        return self.gercek["acik"] and not (y and y.misafir_durum() == "suruyor") and not (m and m.kendi_mi())

    def gercek_sec(self, ne, acik):
        self.gercek[ne] = acik
        if not (self.gercek["acik"] and self.gercek["sinyal"]):
            self.elle.sondur()
        self._yaz()

    def sinyal_elle(self, yon, basili):
        """Sinyal düğmesi ya da kolun tuşu. Kip kapalıyken etkisizdir."""
        now = time.monotonic()
        if not basili:
            self._sinyal_tus.discard(yon)
            self.elle.birak(now)
            return
        self._sinyal_tus.add(yon)
        if len(self._sinyal_tus) == 2:                       # iki yan birden: dörtlü (gercek-surus.md)
            self.elle.sondur()
            self.dortlu_elle()
        elif self.gercek_etkin() and self.gercek["sinyal"] and not self.p.locked and not self.p.power.dark:
            self.elle.bas(now, yon)

    def dortlu_elle(self, acik=None):
        """Sürücünün dörtlüsü: kipten bağımsızdır, kilitli araçta da yanar."""
        if not self.p.yok("konfor", {"ne": "dortlu"}) and not self.p.power.dark:
            self.p.yardim.dortlu.elle(time.monotonic(), acik)

    def _kor(self, now):
        acik = self.gercek_etkin() and self.gercek["sinyal"] and self.gercek["kor"] and not self.p.locked and not self.p.yardim.dortlu.neden
        a = getattr(self.p, "arka_goz", None)
        k = self.kor.adim(now, self.yon if acik else 0, self.p.clearance, ((a.ozet() or {}).get("n") or ()) if a and acik and self.yon else ())
        if k and not self.kor_son and self.p.titresim:
            self.p.titresim.bildir("kor", now, yazi="Solda bir şey var" if k["yon"] < 0 else "Sağda bir şey var")
        self.kor_son = k

    def _sinyal(self, now, s):
        """Kip kapalıyken direksiyondan, kipte yalnız elle. Direksiyon kuralı kipte de sayar: sinyalsiz dönüş özete yazılır."""
        p, once = self.p, self.sinyal.yon
        oto = self.sinyal.adim(now, s)
        if not (self.gercek_etkin() and self.gercek["sinyal"]):
            self.elle.sondur()
            return oto, None
        if p.locked or p.power.dark:
            self.elle.sondur()
        yon, t0 = self.elle.adim(now, s), self.elle.t0
        if oto and oto != once and p.v > 0.1 and p.surus:
            p.surus.donus(yon == oto)
        return yon, t0

    def isik(self, now):
        """LightShow.frame'e eklenen alanlar. Direksiyon, hızla kısılmadan önceki hâliyle okunur: kural her hızda aynı kalır."""
        p = self.p
        s = p.out_s / max(0.2, p.dir_oran())
        self.yon, t0 = self._sinyal(now, s)
        return {"head": self.selektor.far(now, p.head), "sinyal": self.yon, "sinyal_t0": t0, "selam": self.selam.an(now, self.selam_engeli(now)), "bul": self.bul.an(now, self.bul_engeli())}

    def bul_engeli(self):
        """Aracı bul yalnız duran araçta çakar: sürerken fren ve sinyal ışıkları karışmasın."""
        p = self.p
        return bool(abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or p.inp["t"])

    def baglandi(self, sahip=True):
        """Yeni bir sürüş ekranı bağlandı. sahip: misafir ekranına selam verilmez."""
        now = time.monotonic()
        if sahip and self.selam.baglandi(now, self.selam_engeli(now)):
            log.info("karşılama ışığı")

    def hello(self):
        """Ekranın yol çizgisi için bir kez aldığı değerler."""
        c = self.p.cfg
        return {"cizgi": {**self.c["cizgi"], "oran": self.oran}, "expo": c["steer_expo"], "azalt": c["steer_speed_reduction"]}

    def selam_sec(self, acik):
        self.selam.acik = acik
        self._yaz()

    def _yaz(self):
        if self.dosya:
            def hata(exc):
                log.warning("Konfor seçimi yazılamadı: %s", exc)
                self.soyle("Seçim aracın diskine yazılamadı, yeniden açılınca eskiye döner")
            disk.arkada(self.dosya, json.dumps({"selam": self.selam.acik, "gercek": self.gercek}), hata)

    def dosya_ac(self, yol):
        self.dosya = yerler.yol(yol)
        try:
            with open(self.dosya, encoding="utf-8") as f:
                d = json.load(f)
            v, g = d.get("selam"), d.get("gercek")
            if isinstance(v, bool):
                self.selam.acik = v
            if isinstance(g, dict):
                self.gercek.update({k: x for k, x in g.items() if k in GERCEK and isinstance(x, bool)})
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as exc:
            log.warning("konfor.json okunamadı: %s", exc)

    # ---- çevrim ----
    def adim(self, now):
        if self.ekranlar:
            self.selam.bagli(now)
        try:                                                 # buradaki bir hata sürüş çevrimini durdurmasın
            self._far_adim(now)
            self._tus_adim(now)
            self._kor(now)
            self.foto.adim(now)
            self.olcum.adim(now, self.p)
        except Exception:
            log.exception("konfor adımı")
            self.olcum.iptal("Ölçüm hatası")
            if self.far.acik:
                self._far_oto(False)

    def ozet(self):
        n, m = self._mesaj
        return {"sabit": self.sabit.ozet(), "far": {"oto": self.far.acik, "neden": self.olcer.neden}, "olcum": self.olcum.ozet(),
                "foto": {"var": self.foto.cam is not None, "cekiyor": self.cekiyor, "dolu": self.foto.dolu, "sayi": self.foto.sayi},
                "selam": self.selam.acik, "sinyal": self.yon, "kor": self.kor_son, "selektor": self.selektor.acik(time.monotonic()), "gercek": {**self.gercek, "etkin": self.gercek_etkin()}, "mesaj": {"no": n, "yazi": m}}

    # ---- websocket: {"type": "konfor", "ne": ..., ...} ----
    async def mesaj(self, d, kim, yolla):
        ne, is_, p, now = d.get("ne"), d.get("is"), self.p, time.monotonic()
        if ne == "sabit" and isinstance(d.get("on"), bool):
            self.sabitle(d["on"], kim)
        elif ne == "far" and isinstance(d.get("oto"), bool):
            self._far_oto(d["oto"])
        elif ne == "selam" and isinstance(d.get("on"), bool):
            self.selam_sec(d["on"])
        elif ne == "gercek" and isinstance(is_, str) and is_ in GERCEK and isinstance(d.get("on"), bool):
            self.gercek_sec(is_, d["on"])
        elif ne == "sinyal" and d.get("yon") in (-1, 1) and not isinstance(d["yon"], bool) and isinstance(d.get("on"), bool):
            self.sinyal_elle(d["yon"], d["on"])
        elif ne == "dortlu" and isinstance(d.get("on"), bool):
            self.dortlu_elle(d["on"])
        elif ne == "selektor" and isinstance(d.get("on"), bool):
            self.selektor.tut(now, d["on"])
        elif ne == "bul":
            if self.bul.baslat(now, self.bul_engeli()):
                log.info("aracı bul ışığı")
        elif ne == "olcum":
            tur = d["tur"] if isinstance(d.get("tur"), str) and d["tur"] in performans.TURLER else "hizlanma"
            cevap = {"type": "konfor", "ne": "olcum"}
            if is_ == "basla":
                cevap["hata"] = self.olcum.basla(tur, p, now)
            elif is_ == "iptal":
                self.olcum.iptal()
            elif is_ == "sil":
                self.olcum.sil()
            elif is_ == "geri":
                self.olcum.geri_al()
            await yolla({**cevap, "is": is_, **self.olcum.liste(tur, p, now)})
        elif ne == "foto" and isinstance(is_, str) and is_ in ("cek", "liste", "sil", "geri"):
            g = asyncio.ensure_future(self._foto(is_, d.get("ad"), yolla))    # disk beklerken sürüş komutları okunmaya devam etsin
            self._isler.add(g)
            g.add_done_callback(self._isler.discard)

    async def _foto(self, is_, ad, yolla):
        F, don = self.foto, asyncio.get_running_loop().run_in_executor
        cevap = {"type": "konfor", "ne": "foto", "is": is_, "ad": ad, "hata": None}
        try:
            if is_ == "cek":
                if self.cekiyor:
                    return
                self.cekiyor = True
                try:
                    cevap["yeni"] = await don(F.is_, F.cek)
                finally:
                    self.cekiyor = False
            elif is_ == "sil" and not await don(F.is_, F.sil, ad):
                cevap["hata"] = "Fotoğraf bulunamadı"
            elif is_ == "geri" and not await don(F.is_, F.geri_al, ad):
                cevap["hata"] = "Geri alma süresi doldu"
            if is_ != "cek":
                cevap.update(await don(F.is_, F.liste))
        except OSError as exc:
            log.warning("fotoğraf: %s", exc)
            cevap["hata"] = str(exc) if exc.errno is None else "Fotoğraf aracın diskine yazılamadı"
        except RuntimeError:                                 # sunucu kapanıyor
            return
        try:
            await yolla(cevap)
        except (ConnectionResetError, RuntimeError):
            pass


def kur(app, pilot, kamera, sim=False, boyut="640x480"):
    """build_app çağırır: kamerayı bağlar, fotoğraf adresini ekler. boyut: canlı görüntünün çözünürlüğü."""
    from aiohttp import web
    k = pilot.konfor
    k.olcer = oto_far.IsikOlcer(kamera)
    k.foto = foto.Fotograf(k.c["foto"], kamera)
    if not sim:                                              # benzetim sonuçları gerçek geçmişe karışmasın
        k.olcum.dosya_ac(k.c["olcum"]["dosya"])
        k.dosya_ac(k.c["selam"]["dosya"])
    w, h = (int(x) for x in boyut.lower().split("x"))
    k.oran, k.ekranlar = w / h, app["clients"]

    async def indir(request):
        F, ad = k.foto, request.match_info["ad"]
        f = await asyncio.get_running_loop().run_in_executor(F.is_, F.kucuk if "kucuk" in request.query else F.yol, ad)
        if f is None:
            raise web.HTTPNotFound(text="Fotoğraf bulunamadı")
        h = {"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff", "Content-Type": "image/jpeg"}
        if "indir" in request.query:
            h["Content-Disposition"] = f'attachment; filename="{ad}"'
        return web.FileResponse(f, headers=h)

    async def kapat(app):
        k.olcer.ac(False)
        k.foto.kapat()
    app.router.add_get("/foto/{ad}", indir)
    app.on_cleanup.append(kapat)
