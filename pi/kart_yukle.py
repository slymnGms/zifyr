#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ESP32 yazılımını Pi'den, kablosuz yükler: UART0 + RESET / BOOT hatları. Beyin kartı (zone_m_beyin) ve Pi şeritli ANA KART (zone_m_serit).
Belge: bolge/beyin-bagi.md. Donanımda DENENMEDİ.

  Bilgisayarda (derledikten sonra)   python3 -B kart_yukle.py --paketle                       → zifyr-beyin-<sürüm>.zip
                                     python3 -B kart_yukle.py --paketle --ortam zone_m_serit  → zifyr-serit-<sürüm>.zip
  Pi'de                              python3 -B kart_yukle.py zifyr-serit-0.6.0.zip
  Pi'de, kart hiç cevap vermiyorsa   ... --kart-sessiz                                        (boş ya da bozuk kart; onay ister)

Hangi yazılımın yükleneceğini araç profili söyler; öbür kartın paketi geri çevrilir.
Sıra: paket denetlenir → araç duruyor mu bakılır → sürüş servisi durur → kart "çıkış kapalı" der → yükleme → doğrulama → kart sıfırlanır →
yeni sürüm okunur → servis açılır. Hata, Ctrl+C ya da kapatma isteğinde de BOOT bırakılır, kart sıfırlanır, servis geri açılır."""
import argparse
import hashlib
import json
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import arac
import beyin_bagi as B

HERE = Path(__file__).resolve().parent
SERVIS = "zifyr"
YUKLE_HIZ = 460800
# ESP32-S3, Arduino çekirdeği bölümleri (pioarduino-build.py): dosya → adres
PARCA = {"bootloader.bin": 0x0, "partitions.bin": 0x8000, "boot_app0.bin": 0xE000, "firmware.bin": 0x10000}
EN_COK = 4 * 1024 * 1024
NOTR_S, TEKER_S = 3.0, 2.0                                   # bu kadardır nötr / teker durgun
SURE_YAZ_S, SURE_BAK_S = 180, 90


class Olmaz(Exception):
    """Kullanıcıya yazılacak cümle."""


# ---------- paket ----------
def surum_oku(kok=HERE):
    m = dict(re.findall(r"\bFW_(MAJOR|MINOR|PATCH) = (\d+)", (kok / "bolge/src/protokol.h").read_text(encoding="utf-8")))
    return ".".join(m[k] for k in ("MAJOR", "MINOR", "PATCH"))


def paketle(cikis=None, derleme=None, app0=None, kart=B.BEYIN):
    d = Path(derleme or HERE / "bolge/.pio/build" / kart.ortam)
    app0 = Path(app0 or Path.home() / ".platformio/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin")
    yol = {ad: app0 if ad == "boot_app0.bin" else d / ad for ad in PARCA}
    if yok := [str(y) for y in yol.values() if not y.is_file()]:
        raise Olmaz(f"Dosya yok: {', '.join(yok)}. Önce derle: ~/.venvs/pio/bin/pio run -d bolge -e {kart.ortam}")
    veri = {ad: y.read_bytes() for ad, y in yol.items()}
    _damga(veri["firmware.bin"], kart)
    s = surum_oku()
    out = Path(cikis or f"{kart.paket}-{s}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("paket.json", json.dumps({"ortam": kart.ortam, "surum": s, "parca": {ad: {"adres": PARCA[ad], "sha256": hashlib.sha256(v).hexdigest()} for ad, v in veri.items()}}, indent=1))
        for ad, v in veri.items():
            z.writestr(ad, v)
    return out


def _damga(fw, kart):
    """Yazılım dosyası bu kartın mı? Paketin üstündeki ada değil, derlenmiş dosyanın içindeki damgaya bakılır."""
    olan = [k for k in B.KARTLAR if k.damga in fw]
    if fw[:1] != b"\xe9" or olan != [kart]:
        raise Olmaz(f"Yazılım bu kartın değil: {kart.ortam} olmalı, dosyada {' ve '.join(k.ortam for k in olan) or 'seri hat yazılımı olmayan bir dosya'} var. "
                    "Yüklenmedi.")


def paket_ac(yol, hedef, kart):
    """Paketi denetler, dosyaları hedef klasöre yazar. Dönüş: sürüm. Paketteki ad ve adrese güvenilmez: ikisi de PARCA'dakiyle aynı olmalı."""
    try:
        with zipfile.ZipFile(yol) as z:
            if any(i.file_size > EN_COK for i in z.infolist()):
                raise Olmaz("Paket bozuk: dosya çok büyük.")
            p = json.loads(z.read("paket.json"))
            veri = {ad: z.read(ad) for ad in PARCA}
        if p["ortam"] != kart.ortam:
            raise Olmaz(f"Paket bu araç için değil: seçili araç {kart.ortam} ister, pakette {str(p['ortam'])[:40]} var. Yüklenmedi.")
        if set(p["parca"]) != set(PARCA) or not re.fullmatch(r"\d+\.\d+\.\d+", p["surum"]):
            raise Olmaz("Paket bozuk: içindekiler eksik.")
        for ad, v in veri.items():
            if p["parca"][ad]["adres"] != PARCA[ad] or hashlib.sha256(v).hexdigest() != p["parca"][ad]["sha256"]:
                raise Olmaz(f"Paket bozuk: {ad} özeti tutmuyor. Yeniden kopyala.")
    except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile) as exc:
        raise Olmaz(f"Paket okunamadı: {exc}") from None
    _damga(veri["firmware.bin"], kart)
    for ad, v in veri.items():
        (Path(hedef) / ad).write_bytes(v)
    return p["surum"]


# ---------- güvenli durum ----------
def duruyor_mu(d):
    """Sunucunun bıraktığı durum (beyin_bagi.durum_oku) → engel cümlesi ya da None."""
    if d is None:
        return "Sürüş servisi çalışıyor ama aracın durumu okunamıyor. Aracı telefondan kapat; olmazsa: sudo systemctl stop zifyr"
    if not d.get("bagli"):
        return None                                          # kart zaten susmuş: motoru o keser; aşağıda --kart-sessiz istenir
    if d.get("kapali") is not True:
        return "Araç açık. Telefondan aracı kapat ya da STOP'a bas, sonra yeniden dene."
    if not isinstance(d.get("notr_s"), (int, float)) or d["notr_s"] < NOTR_S:
        return "Gaz daha yeni bırakıldı. Birkaç saniye sonra yeniden dene."
    if d.get("teker_s") is not None and d["teker_s"] < TEKER_S:
        return "Tekerler dönüyor. Araç tam durunca yeniden dene."
    return None


def dinle(ac, sure, clock=time.monotonic):
    """Servis durduktan sonra karta sorar. Dönüş: son DURUM + hall sayaçları + kart Pi'yi duyuyor mu, cevap yoksa None. Sürüş paketi göndermez."""
    from zifyr import KP_KIM, EspBridge, kp_packet
    cfg = {"can": {"hat": "uart"}, "donanim": {"kartlar": ["M"]}, "pca_channels": {}, "esc_neutral_us": 1500, "steer_center_us": 1500, "shunt_ohm": 1.0}
    b, hall = EspBridge(cfg, clock=clock, thread=False), []
    b.on_nav = lambda imu, h, now: hall.append(h[0])
    with ac() as ser:
        ser.reset_input_buffer()
        ser.write(b"\0" + kp_packet(KP_KIM))
        son = clock() + sure
        while clock() < son:
            b.feed(ser.read(max(1, ser.in_waiting)))
            b._yokla(ser.write)
    return {**b.status[1], "duydu": b.duydu, "hall": hall[-1] - hall[0] if hall else 0} if b.status else None


# ---------- hatlar ----------
class Hatlar:
    """RESET ve BOOT. Pi'de yüksek = ESP32'de basılı. Her çıkışta ikisi de bırakılır."""

    def __init__(self, lg=None, chip=None):
        if lg is None:
            import lgpio as lg
            from zifyr import open_gpiochip as chip
        self.lg = lg
        self.h = chip(lg)
        try:
            for p in (B.PIN_BOOT, B.PIN_RESET):
                lg.gpio_claim_output(self.h, p, 0)
        except Exception:
            lg.gpiochip_close(self.h)
            raise

    def yaz(self, pin, v):
        self.lg.gpio_write(self.h, pin, v)

    def yukleme_kipi(self):
        """BOOT basılıyken sıfırla: ESP32 ROM yükleyicisi açılır."""
        self.yaz(B.PIN_BOOT, 1)
        self.yaz(B.PIN_RESET, 1)
        time.sleep(0.1)
        self.yaz(B.PIN_RESET, 0)
        time.sleep(0.2)
        self.yaz(B.PIN_BOOT, 0)

    def sifirla(self):
        """BOOT serbestken sıfırla: kart yazılımı açılır."""
        self.yaz(B.PIN_BOOT, 0)
        self.yaz(B.PIN_RESET, 1)
        time.sleep(0.1)
        self.yaz(B.PIN_RESET, 0)

    def birak(self):
        for p in (B.PIN_BOOT, B.PIN_RESET):
            for is_ in (lambda: self.lg.gpio_write(self.h, p, 0), lambda: self.lg.gpio_free(self.h, p)):
                try:
                    is_()
                except Exception:
                    pass
        self.lg.gpiochip_close(self.h)


# ---------- yükleme ----------
def esptool_bul():
    if e := shutil.which("esptool") or shutil.which("esptool.py"):
        return [e]
    raise Olmaz("esptool yok: sudo apt install esptool")


def esptool(on, kapi, is_, klasor, sure):
    """--no-stub: Debian'ın esptool paketinde ESP32-S3 yardımcı programı yoktur; ROM yükleyicisiyle çalışılır. BOOT / RESET'i biz süreriz."""
    c = [*on, "--chip", "esp32s3", "--port", kapi, "--baud", str(YUKLE_HIZ), "--before", "no_reset", "--after", "no_reset", "--no-stub", is_]
    for ad, adres in PARCA.items():
        c += [hex(adres), str(Path(klasor) / ad)]
    p = subprocess.Popen(c)
    try:
        if p.wait(sure):
            raise Olmaz(f"esptool {is_} başarısız.")
    except subprocess.TimeoutExpired:
        raise Olmaz(f"esptool {is_} {sure} saniyede bitmedi.") from None
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


class Servis:
    def acik(self):
        return subprocess.run(["systemctl", "is-active", "--quiet", SERVIS]).returncode == 0

    def durdur(self):
        if subprocess.run(["sudo", "systemctl", "stop", SERVIS]).returncode:
            raise Olmaz("Sürüş servisi durdurulamadı.")

    def baslat(self):
        return subprocess.run(["sudo", "systemctl", "start", SERVIS]).returncode == 0


def _kes(sig, _f):
    raise KeyboardInterrupt(signal.Signals(sig).name)


def yukle(cfg_can, paket, kart, sessiz=False, servis=None, hatlar=Hatlar, port_ac=None, on=None, sor=input, yaz=print):
    """kart: beyin_bagi.BEYIN ya da SERIT, araç profilinden. Dönüş: yüklenen sürüm. Olmaz: yüklenmedi ya da doğrulanmadı (hatlar bırakılmış, kart sıfırlanmış, servis eski hâlinde)."""
    servis, kapi = servis or Servis(), B.kapi({"can": cfg_can})
    if port_ac is None:
        import serial

        def port_ac():
            return serial.Serial(kapi, B.HIZ, timeout=0.05, write_timeout=0.5, exclusive=True)
    on = on or esptool_bul()
    durdu, h, acildi = False, None, False
    eski = {s: signal.signal(s, _kes) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    with tempfile.TemporaryDirectory(prefix="zifyr-kart-") as klasor:
        try:
            surum = paket_ac(paket, klasor, kart)
            yaz(f"Paket: {kart.ortam} {surum}")
            if servis.acik():
                if m := duruyor_mu(B.durum_oku()):
                    raise Olmaz(m)
                durdu = True                                 # önce işaretle: durdurma yarıda kesilirse de geri açılsın
                servis.durdur()
                yaz("Sürüş servisi durdu")
                time.sleep(1.0)                              # kart 0,6 sn'de sürüş çıkışını kendisi kapatır
            try:
                d = dinle(port_ac, 1.5)
            except (OSError, ValueError) as exc:
                k = B.acma_sorunu(exc, kapi)
                raise Olmaz(f"{kart.sorun[k]} ({kapi}): {kart.ne[k]}") from None
            if d is None:
                if not sessiz:
                    raise Olmaz(f"Kart cevap vermiyor, sürüş çıkışının kapalı olduğu görülemedi. Önce bak: {kart.ne['sessiz']}. Kart boşsa ya da yazılımı "
                                f"bozuksa: tekerleri havaya al, {kart.guc[0]}, sonra --kart-sessiz ile yeniden çalıştır.")
                if sor(f"Kart sessiz. Tekerler havada ve {kart.guc[1]} mı? Evet ise HAVADA yaz: ").strip() != "HAVADA":
                    raise Olmaz("Onay verilmedi, yüklenmedi.")
            elif d["drive"] != 0 or d["hall"]:
                raise Olmaz("Kart sürüş çıkışını kapatmadı." if d["drive"] else "Teker dönüyor. Araç tam durunca yeniden dene.")
            elif not d["duydu"]:                             # kart → Pi yönü çalışıyor, Pi → kart yönü kopuk: esptool da konuşamazdı
                raise Olmaz(f"{kart.sorun['sagir']}: kart konuşuyor ama sorulara cevap vermiyor, yazılım bu hattan yüklenemez. {kart.ne['sagir']}")
            else:
                yaz(f"Kart: yazılım {d['fw']}, sürüş çıkışı kapalı")
            h = hatlar()
            for is_, sure in (("write_flash", SURE_YAZ_S), ("verify_flash", SURE_BAK_S)):
                h.yukleme_kipi()                             # her adımda yeniden: ROM, önceki adımın hızında kalır
                try:
                    esptool(on, kapi, is_, klasor, sure)
                except Olmaz as exc:                         # yazma hiç başlayamadıysa en olası neden kartın Pi'yi duymaması
                    raise Olmaz(f"{exc} Kart yükleme kipinde cevap vermediyse: {kart.ne['sagir']}" if is_ == "write_flash" else str(exc)) from None
            h.sifirla()
            time.sleep(1.0)
            d = dinle(port_ac, 3.0)
            if d is None or d["fw"] != surum:
                raise Olmaz("Yazıldı ve doğrulandı ama kart yeni sürümle açılmadı" + (f" (okunan {d['fw']})" if d else "") + ". Aracı sürme, yeniden yükle.")
            acildi = True
            yaz(f"Tamam: kartta {surum}. Durma sınamalarını yeniden yap (araç kurulumu ekranı).")
            return surum
        except KeyboardInterrupt:
            raise Olmaz("Yarıda kesildi. Kart yazılımı eksik olabilir: aracı sürme, yeniden yükle." if h else "Yarıda kesildi, karta dokunulmadı.") from None
        finally:
            for s in eski:                                   # toparlanma ikinci Ctrl+C ile bölünmesin
                signal.signal(s, signal.SIG_IGN)
            try:
                if h is not None:
                    try:
                        if not acildi:
                            h.sifirla()
                    except Exception as exc:
                        yaz(f"! Kart sıfırlanamadı ({exc}). Karttaki RST düğmesine bas.")
                    h.birak()
                if durdu and not servis.baslat():
                    yaz(f"! Servis açılamadı: sudo systemctl start {SERVIS}")
            finally:
                for s, e in eski.items():
                    signal.signal(s, e)


def secili(config, ad=None):
    """Seçili araçtan (can ayarı, kart). Kart yalnız profildeki kart listesinden seçilir; tahmin edilmez."""
    if arac.deger("can.hat", config, ad) != "uart":
        raise Olmaz("Seçili araçta ESP32 USB'ye bağlı (can.hat uart değil). USB'li karta yazılım bilgisayardan yüklenir: ilk-acilis.md")
    kartlar = arac.deger("donanim.kartlar", config, ad)
    kart = B.tur(kartlar) if isinstance(kartlar, list) else None
    if kart is None:
        raise Olmaz("Seçili araçta hangi kartın olduğu belli değil: profilde donanim.kartlar [\"M\"] ya da [\"F\", \"M\", \"R\"] olmalı.")
    return {"bridge_port": arac.deger("can.bridge_port", config, ad)}, kart


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paket", nargs="?")
    ap.add_argument("--paketle", action="store_true", help="derlenmiş yazılımı tek dosyaya koyar (bilgisayarda)")
    ap.add_argument("--ortam", choices=[k.ortam for k in B.KARTLAR], default=B.BEYIN.ortam, help="--paketle: hangi kartın yazılımı (varsayılan %(default)s)")
    ap.add_argument("--kart-sessiz", action="store_true", help="kart cevap vermiyorsa da yükle (tekerler havada, motor güçsüz)")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--arac", metavar="AD")
    a = ap.parse_args()
    try:
        if a.paketle:
            print("Yazıldı:", paketle(a.paket, kart=next(k for k in B.KARTLAR if k.ortam == a.ortam)))
            return 0
        if not a.paket:
            ap.error("paket dosyası gerekli")
        can, kart = secili(a.config, a.arac)
        yukle(can, a.paket, kart, a.kart_sessiz)
        return 0
    except (Olmaz, ValueError) as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
