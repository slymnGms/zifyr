#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr masa bilgisayarının grafik paneli (laptop/README.md): tam ekran tarayıcıda 3B araç, canlı göstergeler, klavye ve oyun koluyla kullanım.
Kurallar masaustu.py'dedir (hangi iş ne zaman açılır, onay, STOP); burası onları sayfaya taşır. Sayfa: panel/.

  python3 laptop/panel.py               tarayıcıyı tam ekran açar
  python3 laptop/panel.py --yalniz-adres   tarayıcı açmaz, adresi yazar (deneme)

Yalnız bu bilgisayardan açılır (127.0.0.1) ve her açılışta değişen anahtar ister: sayfa iş başlatabildiği için başka site ya da ağdaki cihaz ulaşamamalı."""
import argparse
import asyncio
import hmac
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import masaustu as m

BURASI = Path(__file__).resolve().parent
UC = m.KOK / "pi" / "static" / "uc"
SURUS_SN = 0.2                                               # sayfadan bu süre komut gelmezse araca da gitmez; araç 0,5 sn sessizlikte kendi durur
SURULEN = ("Benzetim", "Mac’teki oyun", "Gerçek kartlar")


class Masa(m.Panel):
    """Ekransız panel: menü, onay ve iletiler metin sürümüyle aynı kod."""
    def __init__(self):
        self.isi, self.bag = m.Is(), m.Baglanti()
        self.sekme, self.sira = 0, [0, 0, 0, 0]
        self.alan = self.yazilim = 0
        self.mesaj, self.mesaj_t, self.mesaj_r, self.mesaj_no = "", 0, "k", 0
        self.pencere, self.cik = None, False
        self.surus, self.surus_t = None, 0.0
        self.denetim_no = 0
        self.menu_, self.menu_t = None, 0.0

    def bildir(self, s, r="k"):
        super().bildir(s, r)
        self.mesaj_no += 1

    def acilis(self):
        self.denetim_no += 1

    def menuler(self):
        """Menü her çağrıda dosya sistemine bakar (takılı kart, kurulu araç): saniyede dört kez yeter."""
        if self.menu_ is None or time.monotonic() - self.menu_t > 0.25:
            self.menu_, self.menu_t = self.menu(), time.monotonic()
        return self.menu_

    def bekle(self, t):
        n = m.bekleten(t)
        return "oyun bekleniyor" if n and "CAN bağlantısı" in n and self.isi.ad == "Mac’teki oyun" else n     # kartlar oyunun içinde: hat oyunla birlikte gelir

    def surulur(self):
        return self.isi.surer and self.isi.ad in SURULEN and self.bag.canli is not None

    def islem(self, d):
        """Sayfadan gelen istek. Bilinmeyen ya da kapalı iş yapılmaz; sonuç durumla birlikte döner."""
        ne = d.get("is")
        if ne == "stop":
            self.surus = None
            return self.stop()
        if ne == "sur":
            t, s = d.get("t"), d.get("s")
            if self.surulur() and not self.pencere and all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= 1 for v in (t, s)):
                self.surus, self.surus_t = (t, s), time.monotonic()
            return None
        if ne == "basla-surus":
            if self.surulur() and (self.bag.canli or {}).get("locked"):
                self.bag.yolla({"type": "lock"})
            return None
        if ne == "pencere":
            p, self.pencere = self.pencere, None
            if d.get("yanit") == "evet" and p and p[0] == "sor":
                p[2]()
        elif self.pencere:
            return None
        elif ne in ("calistir", "degistir"):
            m_, i, j = self.menuler(), d.get("sekme"), d.get("oge")
            if type(i) is not int or type(j) is not int or not (0 <= i < len(m_) and 0 <= j < len(m_[i][1])):
                return None
            _, _, _, is_, kapali = m_[i][1][j]
            if ne == "degistir" and isinstance(is_, tuple):
                setattr(self, is_[0], (getattr(self, is_[0]) + (1 if d.get("yon") == 1 else -1)) % is_[1])
            elif ne == "calistir" and kapali:
                self.bildir(kapali)
            elif ne == "calistir" and callable(is_):
                is_()
        elif ne == "dur" and self.isi.surer:
            self.bag.stop()
            self.isi.dur()
        elif ne == "cik":
            self.cikis()
        self.menu_ = None
        return None

    def _kapat(self):                                        # sayfanın son hâli görülsün diye beklemeden
        self.bag.stop()
        self.cik = True

    def durum(self):
        t = self.bag.canli
        i = self.isi
        p = None
        if self.pencere and self.pencere[0] == "sor":
            p = {"tur": "sor", "metin": self.pencere[1]}
        elif self.pencere:
            p = {"tur": "tel", "adres": self.pencere[1], "kod": self.pencere[2], "kare": self._kare(self.pencere[1])}
        d = {"tip": "durum", "pencere": p, "cik": self.cik, "denetim": self.denetim_no, "surulur": self.surulur(),
             "menu": [{"ad": ad, "oge": [{"ad": o[0], "deger": o[1], "acik": o[2], "tur": "sec" if isinstance(o[3], tuple) else "is", "kapali": o[4],
                                         "surer": i.surer and i.ad in m.ISLER.get(o[0], ())} for o in l]} for ad, l in self.menuler()],
             "is": {"ad": i.ad, "surer": i.surer, "kod": i.kod, "sn": int(time.monotonic() - i.bas) if i.ad else 0, "satir": list(i.satir)[-60:]},
             "mesaj": {"no": self.mesaj_no, "metin": self.mesaj, "iyi": self.mesaj_r != "k"}, "not": self.bag.son, "tel": None}
        if t:
            b = t.get("battery") or {}
            d["tel"] = {"kilit": bool(t.get("locked")), "bekle": self.bekle(t), "hiz": t.get("speed"), "gaz": t.get("throttle"), "dir": t.get("steerDeg"), "direksiyon": t.get("steer"), "vites": t.get("gear"), "blok": t.get("block"),
                        "pil": {"yuzde": b.get("pct"), "durum": b.get("state"), "a": b.get("a"), "v": b.get("v")}, "far": bool(t.get("head")), "isik": t.get("lights") or {}, "led": t.get("ledAmps"), "g": [(t.get("nav") or {}).get("ax"), (t.get("nav") or {}).get("ay")],
                        "park": {o.get("id"): [o.get("d"), o.get("st")] for o in t.get("sonars") or []}, "hat": "benzetim" if i.surer and i.ad in SURULEN[:2] else (t.get("zones") or {}).get("bus")}
        return d

    @staticmethod
    def _kare(adres):
        yol = str(m.KOK / "pi")
        if yol not in sys.path:
            sys.path.insert(0, yol)
        import karekod
        return ["".join("1" if x else "0" for x in s) for s in karekod.kare(adres)]


class Sistem:
    """Bilgisayarın kendi ölçümleri; okunamayan None kalır."""
    def __init__(self):
        self.once = None

    def olc(self):
        v = [int(x) for x in m.oku("/proc/stat").split("\n", 1)[0].split()[1:9]]
        yuk = None
        if v:
            bos, hep = v[3] + v[4], sum(v)
            if self.once and hep > self.once[1]:
                yuk = 1 - (bos - self.once[0]) / (hep - self.once[1])
            self.once = (bos, hep)
        b, p = m.bellek(), m.pil()
        return {"tip": "sistem", "yuk": yuk, "bellek": 1 - b[0] / b[1] if b else None, "isi": m.sicaklik(), "pil": p and {"yuzde": p[0], "sarj": p[1]}, "kart": [m.kart_adi(k) for k in m.kartlar()], "ag": m.ev_adresi()}


def uygulama(masa, anahtar):
    from aiohttp import WSMsgType, web
    baglar = set()
    app = web.Application()
    app["bagli"] = lambda: len(baglar)
    app["isler"] = set()
    sira = asyncio.Lock()

    async def sirali(d):
        async with sira:
            await asyncio.to_thread(masa.islem, d)

    @web.middleware
    async def kapi(request, handler):
        if request.host.rsplit(":", 1)[0] != "127.0.0.1":    # başka adla gelen istek (DNS üstünden dolanma) kabul edilmez
            raise web.HTTPForbidden()
        y = await handler(request)
        if not y.prepared:
            y.headers["Cache-Control"] = "no-store"
            y.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval' 'unsafe-inline' blob:; worker-src blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:; frame-ancestors 'none'"
        return y
    app.middlewares.append(kapi)

    async def sayfa(request):
        return web.FileResponse(BURASI / "panel" / "index.html")

    async def ws(request):
        if request.headers.get("Origin") != f"http://{request.host}" or not hmac.compare_digest(request.query.get("k", "").encode(), anahtar.encode()):
            raise web.HTTPForbidden()
        w = web.WebSocketResponse(heartbeat=5, max_msg_size=4096)
        await w.prepare(request)
        baglar.add(w)
        try:
            async for x in w:
                if x.type != WSMsgType.TEXT:
                    continue
                try:
                    d = json.loads(x.data)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                if d.get("is") == "denetim":
                    for ad, sonuc, hal in await asyncio.to_thread(lambda: list(m.denetim())):
                        await w.send_json({"tip": "denetim", "ad": ad, "sonuc": sonuc, "hal": hal})
                    await w.send_json({"tip": "denetim-bitti"})
                elif d.get("is") == "sur":
                    masa.islem(d)
                elif d.get("is") == "stop":                  # başka isteğin bitmesini beklemez
                    masa.surus = None
                    g = asyncio.ensure_future(asyncio.to_thread(masa.islem, d))
                    app["isler"].add(g)
                    g.add_done_callback(app["isler"].discard)
                else:
                    g = asyncio.ensure_future(sirali(d))
                    app["isler"].add(g)
                    g.add_done_callback(app["isler"].discard)
        finally:
            baglar.discard(w)
            masa.surus = None
        return w

    async def yay(app):
        async def dongu():
            sis, n = Sistem(), 0
            while True:
                if baglar:
                    try:
                        L = [masa.durum()] + ([await asyncio.to_thread(sis.olc)] if n % 10 == 0 else [])
                        for w in list(baglar):
                            for x in L:
                                await w.send_json(x)
                    except (ConnectionError, RuntimeError):
                        pass
                n += 1
                await asyncio.sleep(0.1)

        async def sur():
            while True:
                if masa.surus and time.monotonic() - masa.surus_t < SURUS_SN:
                    masa.bag.yolla({"type": "drive", "t": masa.surus[0], "s": masa.surus[1]})
                await asyncio.sleep(0.05)
        g = [asyncio.ensure_future(dongu()), asyncio.ensure_future(sur())]
        yield
        for x in g:
            x.cancel()
    app.cleanup_ctx.append(yay)
    app.router.add_get("/", sayfa)
    app.router.add_get("/ws", ws)
    app.router.add_static("/uc/", UC)
    app.router.add_static("/p/", BURASI / "panel")
    return app


def profil(ad):
    """Panelin kendi tarayıcı profili; kullanıcının tarayıcısına dokunmaz. Kalıcıdır: tarayıcının ilk açılış penceresi bir kez çıkar.
    Snap paketi gizli klasörleri okuyamaz, ona kendi klasörü verilir."""
    snap = Path("/snap/bin") / ad
    k = Path.home() / "snap" / ad / "common" / "zifyr-panel" if snap.exists() else m.AYAR / f"tarayici-{ad}"
    k.mkdir(parents=True, exist_ok=True)
    return k


def tarayici(adres):
    """Tam ekran komutu; tarayıcı yoksa None."""
    for ad in ("chromium", "chromium-browser", "google-chrome"):
        if y := shutil.which(ad):
            return [y, "--kiosk", "--no-default-browser-check", "--disable-features=Translate", f"--user-data-dir={profil('chromium' if ad.startswith('chromium') else ad)}", adres]
    if y := shutil.which("firefox"):
        k = profil("firefox")
        (k / "user.js").write_text('user_pref("browser.shell.checkDefaultBrowser", false);\nuser_pref("browser.sessionstore.resume_from_crash", false);\n', encoding="utf-8")
        return [y, "--no-remote", "--profile", str(k), "--kiosk", adres]
    return None


async def calis(masa, a):
    from aiohttp import web
    anahtar = secrets.token_urlsafe(24)
    app = uygulama(masa, anahtar)
    r = web.AppRunner(app, access_log=None)
    await r.setup()
    s = web.TCPSite(r, "127.0.0.1", a.kapi)
    await s.start()
    adres = f"http://127.0.0.1:{r.addresses[0][1]}/#k={anahtar}"
    p = None
    try:
        if a.yalniz_adres:
            print(adres, flush=True)
        else:
            k = tarayici(adres)
            if not k:
                return 3
            m.tam_ekran_kurali()
            p = subprocess.Popen(k, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        bas, gordu = time.monotonic(), False
        while not masa.cik:
            await asyncio.sleep(0.2)
            gordu = gordu or app["bagli"]() > 0
            if p and p.poll() is not None:
                return 0 if gordu else 3                     # tarayıcı hiç bağlanmadan kapandı: metin paneline düş
            if p and not gordu and time.monotonic() - bas > 90:
                return 3
        await asyncio.sleep(0.8)
        return 0
    finally:
        if p and p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
        await r.cleanup()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--yalniz-adres", action="store_true", help="tarayıcı açma, adresi yaz")
    ap.add_argument("--kapi", type=int, default=0, help="panelin kendi kapısı (varsayılan: boş olan)")
    a = ap.parse_args()
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(0))
    masa = Masa()
    try:
        return asyncio.run(calis(masa, a))
    except KeyboardInterrupt:
        return 0
    finally:                                                 # pencere nasıl kapanırsa kapansın araç durur, iş ortada kalmaz
        if masa.isi.surer:
            masa.bag.stop()
            masa.isi.dur(6)
        masa.bag.kapan = True


if __name__ == "__main__":
    sys.exit(main())
