# -*- coding: utf-8 -*-
"""Araç kendini aynı ağa adıyla tanıtır: telefondaki uygulama onu listeler (../sesli-uyarilar.md § Ağda bulma).

Raspberry Pi OS'ta avahi-publish-service (avahi-utils, install.sh kurar), macOS'ta dns-sd kullanılır; ikisi de yoksa araç yine çalışır,
adres elle yazılır. Duyuruda yalnız araç adı ile adres vardır, güven vermez: bağlanmak yine eşleştirme kodu ister.
config.json → "duyuru": {"acik": false} kapatır. Benzetimde susar (çok araçlı benzetim kendi duyurusunu yapar, coklu.py).
Pi'de (avahi) sahada denenmedi."""
import asyncio
import ipaddress
import logging
import shutil
import socket
import subprocess
import threading

log = logging.getLogger("zifyr")
TUR, BAK_S = "_zifyr._tcp", 10.0                             # adres ve ad bu aralıkla yeniden bakılır
_AG = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")))      # uygulama da yalnız bunları kabul eder


def yerel_mi(a):
    try:
        ip = ipaddress.ip_address(a)
    except ValueError:
        return False
    return ip.version == 4 and any(ip in n for n in _AG)


def adres():
    """Aracın yerel ağ adresi ya da None. UDP connect hiçbir şey yollamaz; çıkışı olmayan ağda (aracın kendi Wi-Fi'si) hostname -I'ye bakılır."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            a = s.getsockname()[0]
            if yerel_mi(a):
                return a
        except OSError:
            pass
    try:
        cikti = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return next((a for a in cikti.split() if yerel_mi(a)), None)


def komut(ad, ip, kapi):
    """Duyuruyu sürdüren komut ya da None (araç yok). Kabuk kullanılmaz; ad tek bir değişkendir."""
    ad = ("Zifyr " + ad if ad.startswith("-") else ad)[:40] or "Zifyr"      # "-x" seçenek sanılmasın
    if y := shutil.which("avahi-publish-service"):
        return [y, ad, TUR, str(kapi), f"adres={ip}:{kapi}"]
    if y := shutil.which("dns-sd"):
        return [y, "-R", ad, TUR, "local", str(kapi), f"adres={ip}:{kapi}"]
    return None


class Duyuru:
    def __init__(self, ad, kapi, adres=adres, ac=None):
        self.ad, self.kapi, self.adres = ad, kapi, adres     # ad: çağrılınca aracın şimdiki adı
        self.ac = ac or (lambda k: subprocess.Popen(k, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        self.surec, self.simdi, self.bitti, self.kilit = None, None, False, threading.Lock()

    def bak(self):
        """Ad ya da adres değiştiyse, süreç öldüyse yeniden duyurur. Engelleyebilir: iş parçacığında çağrılır."""
        ip = self.adres()
        with self.kilit:
            if not self.bitti:
                self._bak(ip)

    def _bak(self, ip):
        yeni = ip and (self.ad(), ip)
        if yeni == self.simdi and (self.surec is None or self.surec.poll() is None):
            return
        self._kapat()
        self.simdi = yeni
        k = yeni and komut(*yeni, self.kapi)
        if k:
            try:
                self.surec = self.ac(k)
                log.info("Ağda tanıtılıyor: %s", yeni[0])
            except OSError as exc:
                log.warning("Ağda tanıtılamadı: %s", exc)

    def kapat(self):
        with self.kilit:
            self.bitti = True
            self._kapat()

    def _kapat(self):
        s, self.surec, self.simdi = self.surec, None, None
        if s is not None and s.poll() is None:
            s.terminate()
            try:
                s.wait(2)
            except subprocess.TimeoutExpired:
                s.kill()


def kur(app, cfg, args):
    if args.sim or getattr(args, "yetkisiz", False) or not (cfg.get("duyuru") or {}).get("acik", True):
        return None
    if getattr(args, "cert", None):                          # uygulama araca http ile bağlanır; https'li aracı listelemek boşa çıkardı
        log.info("Ağda tanıtma kapalı: https açık, adres elle yazılır")
        return None
    d = app["duyuru"] = Duyuru(lambda: cfg["kimlik"]["ad"], getattr(args, "port", 8080))

    async def yasam(app):
        d_ = asyncio.get_running_loop()

        async def dongu():
            while True:
                try:
                    await d_.run_in_executor(None, d.bak)
                except Exception:
                    log.exception("Ağda tanıtma hata verdi")
                await asyncio.sleep(BAK_S)
        g = asyncio.create_task(dongu())
        yield
        g.cancel()
        await d_.run_in_executor(None, d.kapat)
    app.cleanup_ctx.append(yasam)
    return d
