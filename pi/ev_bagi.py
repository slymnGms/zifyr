# -*- coding: utf-8 -*-
"""Home Assistant bağlantısı (../ev.md): araç ev ağındayken pil, şarj ve nöbet durumunu MQTT sunucusuna bildirir.

Aracın kendi açtığı ilk bağlantıdır; bu yüzden kapalı gelir ve yalnız sahip açar. Kurallar:
  * Yalnız YAYIMLAR. Hiçbir konuya abone olmaz, gelen ileti okunup atılır: buradan araca iş yaptırılamaz.
  * Yalnız yerel ağdaki sunucuya bağlanır; adres internete çıkıyorsa parola gönderilmeden vazgeçilir.
  * Parola yalnız araçta, sahibinden başkasının okuyamadığı dosyada durur. Günlüğe, rapora ve panele yazılmaz.
  * Konum, fotoğraf ve kayıt gitmez. Eski değer canlı sanılmasın: 3 dakika haber gelmezse Home Assistant "kullanılamıyor" der.
MQTT 3.1.1'in gereken kadarı burada yazılıdır, paket istemez. Gerçek Home Assistant ile denenmedi."""
import asyncio
import hashlib
import ipaddress
import json
import logging
import os
import re
import socket
import ssl
import struct
import threading
import time
from pathlib import Path

import yerler

log = logging.getLogger("zifyr")
ARA_S, EN_UZUN_S, NABIZ_S = 5.0, 60.0, 30                    # değişince en sık, değişmese de en seyrek; MQTT nabzı
ESKI_S = 180                                                 # Home Assistant bu kadar haber almazsa değeri geçersiz sayar
BEKLE_S = (5, 15, 60, 300)                                   # bağlanamayınca denemeler arası
_AG = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8", "fc00::/7", "fe80::/10", "::1/128")))
RET = {1: "Sunucu bu MQTT sürümünü tanımıyor", 2: "Sunucu aracın kimliğini kabul etmedi", 3: "MQTT sunucusu şu an hizmet vermiyor",
       4: "Kullanıcı adı ya da parola yanlış", 5: "Bu kullanıcının izni yok"}


class Hata(Exception):
    """Metni sahibin ekranında görünür; parola içermez."""


# ---- MQTT: yalnız yayın ----
def _metin(s):
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _paket(tur, govde):
    n, boy = len(govde), bytearray()
    while True:
        n, k = n >> 7, n & 127
        boy.append(k | (128 if n else 0))
        if not n:
            return bytes([tur]) + bytes(boy) + govde


def baglan_paketi(kimlik, kullanici, parola, vasiyet):
    """vasiyet: (konu, içerik) — bağlantı koparsa sunucu bunu kalıcı yayar."""
    bayrak = 0x02 | 0x04 | 0x20 | (0x80 if kullanici else 0) | (0x40 if kullanici and parola else 0)
    g = _metin("MQTT") + bytes([4, bayrak]) + struct.pack(">H", NABIZ_S * 2) + _metin(kimlik) + _metin(vasiyet[0]) + _metin(vasiyet[1])
    if kullanici:
        g += _metin(kullanici) + (_metin(parola) if parola else b"")
    return _paket(0x10, g)


def yayin_paketi(konu, icerik):
    return _paket(0x31, _metin(konu) + icerik.encode("utf-8"))      # QoS 0, kalıcı


def yerel_adresler(adres, kapi):
    """Adın yerel ağdaki karşılıkları. Çözülen adrese bağlanılır, ad ikinci kez sorulmaz."""
    try:
        q = socket.getaddrinfo(adres, kapi, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise Hata("Sunucu bulunamadı, adresi kontrol et") from None
    y = [(aile, yer) for aile, _t, _p, _a, yer in q if any(ipaddress.ip_address(yer[0].split("%")[0]) in n for n in _AG)]
    if not y:
        raise Hata("Bu adres ev ağında değil. Araç yalnız evdeki sunucuya bağlanır")
    return y


class Istemci:
    def __init__(self, c, kimlik, vasiyet, sure=5.0):
        son, self.s = None, None
        for aile, yer in yerel_adresler(c["adres"], c["kapi"]):
            s = socket.socket(aile, socket.SOCK_STREAM)
            s.settimeout(sure)
            try:
                s.connect(yer)
                self.s = s
                break
            except OSError as exc:
                son = exc
                s.close()
        if self.s is None:
            raise Hata("Sunucu yanıt vermiyor") from son
        try:
            if c["tls"]:
                self.s = ssl.create_default_context().wrap_socket(self.s, server_hostname=c["adres"])
            self.s.sendall(baglan_paketi(kimlik, c["kullanici"], c["parola"], vasiyet))
            tur, g = self._oku()
            if tur != 0x20 or len(g) != 2:
                raise Hata("Bu adresteki sunucu MQTT konuşmuyor")
            if g[1]:
                raise Hata(RET.get(g[1], "Sunucu bağlantıyı kabul etmedi"))
        except ssl.SSLError:
            self.kes()
            raise Hata("Sunucunun şifreleme sertifikası doğrulanamadı") from None
        except OSError:
            self.kes()
            raise Hata("Sunucu yanıt vermiyor") from None
        except Hata:
            self.kes()
            raise

    def _al(self, n):
        b = b""
        while len(b) < n:
            p = self.s.recv(n - len(b))
            if not p:
                raise ConnectionError("sunucu bağlantıyı kapattı")
            b += p
        return b

    def _oku(self):
        tur, n = self._al(1)[0], 0
        for i in range(4):
            b = self._al(1)[0]
            n |= (b & 127) << 7 * i
            if not b & 128:
                break
        else:
            raise ConnectionError("bozuk çerçeve")
        if n > 65536:
            raise ConnectionError("çerçeve çok büyük")
        return tur, self._al(n)

    def yay(self, konu, icerik):
        self.s.sendall(yayin_paketi(konu, icerik))

    def nabiz(self):
        """Sunucu hâlâ orada mı. Araya başka bir ileti girerse okunup atılır."""
        self.s.sendall(b"\xc0\x00")
        for _ in range(20):
            if self._oku()[0] == 0xD0:
                return
        raise ConnectionError("nabız yanıtı gelmedi")

    def birak(self):
        try:
            self.s.sendall(b"\xe0\x00")
        except OSError:
            pass
        self.kes()

    def kes(self):
        try:
            self.s.close()
        except OSError:
            pass


# ---- Home Assistant ----
def durum(p):
    """Giden her şey budur. Yer, fotoğraf, kayıt, ağ bilgisi eklenmez."""
    b, c, n = p.battery, p.charge or {}, p.nobet
    return {"pil": None if b.pct is None else round(b.pct), "sarj": "ON" if c.get("plugged") else "OFF",
            "nobet": "ON" if n and n.acik else "OFF", "olay": n.depo.yeni() if n else 0}


def tanitim(uid, ad, var):
    """[(konu, ayar)]: Home Assistant aracı bunlarla kendiliğinden cihaz olarak gösterir. Hepsi okunur sensördür; düğme ya da anahtar yoktur."""
    kok = f"zifyr/{uid}"
    cihaz = {"identifiers": [uid], "name": ad, "manufacturer": "Zifyr", "model": "1:8"}
    ortak = {"state_topic": kok + "/durum", "availability_topic": kok + "/bagli", "expire_after": ESKI_S, "device": cihaz}
    L = [("sensor", "pil", "Pil", {"device_class": "battery", "unit_of_measurement": "%", "state_class": "measurement"}, "pil"),
         ("binary_sensor", "sarj", "Şarj", {"device_class": "battery_charging"}, "sarj"),
         ("binary_sensor", "nobet", "Nöbet", {}, "nobet"), ("sensor", "olay", "Yeni nöbet olayı", {"icon": "mdi:shield-alert"}, "nobet")]
    return [(f"homeassistant/{tur}/{uid}/{k}/config",
             {**ortak, **ek, "name": isim, "unique_id": f"{uid}_{k}", "object_id": f"{uid}_{k}", "value_template": "{{ value_json.%s }}" % k})
            for tur, k, isim, ek, gerek in L if var.get(gerek, True)]


BOS = {"acik": False, "adres": "", "kapi": 1883, "tls": False, "kullanici": "", "parola": ""}


def denetle(d, eski=None):
    """İstekten ayar. Parola verilmezse eskisi kalır; adres, kapı ya da kullanıcı değiştiyse eski parola yeni yere gönderilmez."""
    eski = eski or BOS
    c = {k: d.get(k, eski[k]) for k in BOS}
    if not isinstance(c["acik"], bool) or not isinstance(c["tls"], bool):
        raise Hata("İstek anlaşılmadı")
    for k, n in (("adres", 253), ("kullanici", 128), ("parola", 256)):
        if not isinstance(c[k], str) or len(c[k]) > n or any(ord(x) < 32 for x in c[k]):
            raise Hata("Adres, kullanıcı adı ya da parola çok uzun ya da geçersiz")
    c["adres"], c["kullanici"] = c["adres"].strip().strip("[]"), c["kullanici"].strip()
    if isinstance(c["kapi"], str) and c["kapi"].strip().isdigit():
        c["kapi"] = int(c["kapi"])
    if not re.fullmatch(r"[A-Za-z0-9.\-:]+", c["adres"]):
        raise Hata("Sunucu adresini yaz, örneğin homeassistant.local")
    if isinstance(c["kapi"], bool) or not isinstance(c["kapi"], int) or not 1 <= c["kapi"] <= 65535:
        raise Hata("Kapı numarası 1 ile 65535 arasında olmalı")
    if "parola" not in d and any(c[k] != eski[k] for k in ("adres", "kapi", "kullanici")):
        if eski["parola"]:
            raise Hata("Sunucu ya da kullanıcı değişti, parolayı yeniden yaz")
    return c


class GizliDosya:
    """Parola ya da kod taşıyan küçük kayıt: yalnız sahibi okur (0600), tek adımda yerine konur, içeriği hiçbir hata metnine girmez."""

    def __init__(self, ad, dizin=None):
        self.yol = Path(dizin or yerler.yol(yerler.KOK)) / ad

    def oku(self):
        try:
            d = json.loads(self.yol.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else None
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            log.error("%s okunamadı: bağlantı kapalı başlıyor", self.yol.name)
            return None

    def yaz(self, d):
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        g = self.yol.with_name(self.yol.name + ".yeni")
        try:
            g.unlink()
        except FileNotFoundError:
            pass
        with os.fdopen(os.open(g, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(g, self.yol)

    def sil(self):
        for y in (self.yol, self.yol.with_name(self.yol.name + ".yeni")):
            try:
                y.unlink()
            except FileNotFoundError:
                pass


class EvBagi:
    def __init__(self, oku, uid, ad, var=None, dizin=None, ara_s=ARA_S):
        """oku(): gönderilecek durum · ad(): aracın şimdiki adı · var: {özellik: takılı mı}."""
        self.oku, self.uid, self.ad, self.var, self.ara_s = oku, uid, ad, var or {}, ara_s
        self.dosya, self.kilit, self.uyan = GizliDosya("ev-bagi.json", dizin), threading.Lock(), threading.Event()
        self.evre, self.neden, self.son = "kapali", None, None
        self.bitti, self.surum, self.is_ = False, 0, None
        self.c = dict(BOS)
        d = self.dosya.oku()
        if d:
            try:
                self.c = denetle({k: d[k] for k in BOS if k in d})
            except Hata:
                log.error("Home Assistant ayarı okunamadı: bağlantı kapalı")
        if self.c["acik"]:
            self._basla()

    def _basla(self):
        if self.is_ is None or not self.is_.is_alive():
            self.is_ = threading.Thread(target=self._calis, daemon=True, name="ev-bagi")
            self.is_.start()

    # ---- sahibin işleri ----
    def kaydet(self, d):
        with self.kilit:
            c = denetle(d, self.c)
            self.dosya.yaz(c)
            self.c, self.surum = c, self.surum + 1
            self.neden, self.evre = None, "baglaniyor" if c["acik"] else "kapali"
        log.warning("Home Assistant bağlantısı %s", "açık" if c["acik"] else "kapalı")
        self.uyan.set()
        if c["acik"]:
            self._basla()

    def sil(self, bekle=4.0):
        """Parola ve ayar silinir; bağlıysa araç Home Assistant'tan da kaldırılır. Dönüş: oradan da kaldırıldı mı."""
        with self.kilit:
            bagli, self.c, self.surum = self.evre == "bagli", {**BOS, "sil": True}, self.surum + 1
            self.dosya.sil()
        self.uyan.set()
        son = time.monotonic() + bekle
        while bagli and self.evre == "bagli" and time.monotonic() < son:
            time.sleep(0.02)
        tamam = bagli and self.evre == "kapali"
        self.c, self.evre, self.neden = dict(BOS), "kapali", None
        log.warning("Home Assistant bağlantısı silindi")
        return tamam

    def ozet(self):
        c = self.c
        return {**{k: c[k] for k in BOS if k != "parola"}, "parolaVar": bool(c["parola"]), "evre": self.evre, "neden": self.neden,
                "once": None if self.son is None else round(time.monotonic() - self.son)}

    def kapat(self):
        self.bitti = True
        self.uyan.set()
        if self.is_:
            self.is_.join(3.0)

    # ---- bağlantı: kendi iş parçacığında, sürüş çevrimine dokunmaz ----
    def _calis(self):
        deneme = 0
        while not self.bitti:
            self.uyan.clear()
            c, surum = self.c, self.surum
            if not c["acik"]:
                self.evre, deneme = "kapali", 0
                self.uyan.wait()
                continue
            try:
                self._tur(c, surum)
                deneme = 0
                continue
            except Hata as h:
                neden = str(h)
            except OSError:
                neden = "Bağlantı koptu, yeniden deneniyor"
            except Exception as exc:                         # yan iş: hata araçta hiçbir şeyi durdurmaz
                neden = "Bağlantı kurulamadı"
                log.error("Home Assistant bağlantısı: %s", type(exc).__name__)
            if surum == self.surum:
                if neden != self.neden:
                    log.warning("Home Assistant: %s", neden)
                self.evre, self.neden = "hata", neden
                self.uyan.wait(BEKLE_S[min(deneme, len(BEKLE_S) - 1)])
                deneme += 1

    def _tur(self, c, surum):
        kok = f"zifyr/{self.uid}"
        m = Istemci(c, self.uid, (kok + "/bagli", "offline"))
        try:
            konular = tanitim(self.uid, self.ad(), self.var)
            for konu, ayar in konular:
                m.yay(konu, json.dumps(ayar, ensure_ascii=False))
            m.yay(kok + "/bagli", "online")
            eski, t_yay, t_nabiz = None, -1e9, time.monotonic()
            while not self.bitti and surum == self.surum:
                now, d = time.monotonic(), self.oku()
                if d != eski or now - t_yay >= EN_UZUN_S:
                    m.yay(kok + "/durum", json.dumps(d))
                    eski, t_yay, t_nabiz = d, now, -1e9      # yanıtı beklenir: kopuk hatta giden durum "yollandı" sayılmasın
                if now - t_nabiz >= NABIZ_S:
                    m.nabiz()
                    t_nabiz = now
                self.evre, self.neden, self.son = "bagli", None, time.monotonic()
                self.uyan.wait(self.ara_s)
            if self.c.get("sil"):                            # kalıcı iletileri boşaltmak cihazı Home Assistant'tan siler
                for konu in [k for k, _ in konular] + [kok + "/durum", kok + "/bagli"]:
                    m.yay(konu, "")
            else:
                m.yay(kok + "/bagli", "offline")
        finally:
            m.birak()


def kur(app, pilot, cfg):
    from bakim_web import _json, _kaynak, sahip_mi
    kapi = app["kapi"]
    uid = "zifyr_" + hashlib.sha256(kapi.y.arac.encode()).hexdigest()[:10]
    oz = pilot.oz
    e = app["ev_bagi"] = EvBagi(lambda: durum(pilot), uid, lambda: cfg["kimlik"]["ad"], {"pil": oz["pil"]["acik"], "sarj": oz["sarj"]["acik"], "nobet": oz["nobet"]["acik"]})

    async def is_(f, *a):
        return await asyncio.get_running_loop().run_in_executor(None, f, *a)

    async def al(request):
        """Sahibin JSON isteği ya da ret yanıtı."""
        if not sahip_mi(request):
            return None, _json({"hata": "yetki", "metin": "Bunun için araç sahibi olman gerekir."}, 403)
        if not _kaynak(request) or request.content_type != "application/json" or not 0 < (request.content_length or 0) <= 2048:
            return None, _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400)
        try:
            d = json.loads(await request.text())
        except (ValueError, RecursionError):
            d = None
        return (d, None) if isinstance(d, dict) else (None, _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400))

    async def oku(request):
        return _json(e.ozet()) if sahip_mi(request) else _json({"hata": "yetki", "metin": "Bunun için araç sahibi olman gerekir."}, 403)

    async def kaydet(request):
        d, ret = await al(request)
        if ret:
            return ret
        try:
            await is_(e.kaydet, d)
        except Hata as h:
            return _json({"hata": "ayar", "metin": str(h)}, 400)
        except OSError:
            return _json({"hata": "disk", "metin": "Ayar saklanamadı, belleği kontrol et."}, 503)
        return _json(e.ozet())

    async def sil(request):
        _d, ret = await al(request)
        if ret:
            return ret
        try:
            tamam = await is_(e.sil)
        except OSError:
            return _json({"hata": "disk", "metin": "Parola silinemedi, yeniden dene."}, 503)
        return _json({**e.ozet(), "kaldirildi": tamam})

    async def bitir(app):
        await is_(e.kapat)
    app.router.add_get("/api/ev", oku)
    app.router.add_post("/api/ev", kaydet)
    app.router.add_post("/api/ev/sil", sil)
    app.on_cleanup.append(bitir)
    return e
