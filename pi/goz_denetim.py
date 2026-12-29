#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Göz denemesinin tek komutluk denetimi: kamera, görüntü hızı, güç, sıcaklık, bağlantı (../goz-denemesi.md).

    python3 goz_denetim.py              ≈ 20 saniye
    python3 goz_denetim.py --dakika 10  powerbank ve sıcaklık denemesi

Kamerayı aynı anda tek program açabilir: sunucu servisle çalışıyorsa ölçüm boyunca durdurulur, sonra yeniden açılır.
Motorla ilgili hiçbir şey yapmaz. Okunamayan şey "iyi" sayılmaz. Çıkış kodu: 0 hazır, 1 düzeltilecek bir şey var.
Gerçek Pi'de denenmedi; kurallar tests/test_goz_denetim.py'de örnek çıktılarla sınanır."""
import argparse
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

IYI, DIKKAT, KOTU = "iyi", "dikkat", "kotu"
IM = {IYI: "✓", DIKKAT: "!", KOTU: "✗"}
SERVIS, KAPI = "zifyr", 8080
KARE_IYI, KARE_AZ = 18.0, 8.0                    # hedef 24 kare/sn; USB kamera loş ışıkta kendiliğinden yavaşlar
ISI_DIKKAT, ISI_KOTU = 70.0, 80.0                # Pi 5 80 °C'de yavaşlamaya başlar
AG_ADRESI = "10.42.0.1"                          # zifyr-ag.sh


def calistir(*k, sure=10):
    """Çıktı ya da None (komut yok, hata, süre doldu)."""
    try:
        r = subprocess.run(k, capture_output=True, text=True, timeout=sure)
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


# ---- kurallar: girdi metin ya da sayı, dönüş (düzey, bulgu, ne yapılır) ----
def kamera_sonuc(aygit, bicim):
    if not aygit:
        return KOTU, "Kamera bulunamadı", "Kamerayı çıkar, Pi'nin başka bir USB girişine tak. Yine yoksa: lsusb"
    if not bicim:
        return DIKKAT, f"Kamera takılı ({aygit}), biçim listesi okunamadı", "Alttaki görüntü hızı iyiyse sorun yok."
    if "'MJPG'" in bicim:
        return IYI, f"Kamera takılı ({aygit}), MJPEG veriyor", None
    if "'YUYV'" in bicim:
        return DIKKAT, f"Kamera takılı ({aygit}), MJPEG vermiyor", "Yazılım sıkıştırılmamış 640x480 ile açar. Görüntü hızı iyiyse böyle kullan."
    return KOTU, f"Kamera takılı ({aygit}) ama MJPEG de YUYV de vermiyor", "Bu kamera kullanılamaz, başka kamera gerekir."


def kare_sonuc(adet, sn, en_uzun=0.0):
    hiz = adet / sn if sn > 0 else 0.0
    if adet < 2:
        return KOTU, "Kameradan görüntü gelmedi", "Kamerayı çıkarıp tak, sonra yeniden dene. Başka program kamerayı kullanıyor olabilir."
    m = f"Saniyede {hiz:.0f} kare"
    if en_uzun > 2.0:
        return KOTU, f"{m}, görüntü {en_uzun:.0f} saniye dondu", "USB fişine ve güce bak."
    if hiz >= KARE_IYI:
        return IYI, m, None
    if hiz >= KARE_AZ:
        return DIKKAT, f"{m}, biraz az", "Işığı artır: kamera loş yerde yavaşlar."
    return KOTU, f"{m}, çok az", "Işığı artır. Değişmezse kamerayı mavi USB girişine tak."


def guc_sonuc(once, sonra):
    """vcgencmd get_throttled, ölçümden önce ve sonra. Bit 0 / 16 düşük gerilim, 1–2 / 17–18 yavaşlama, 3 / 19 sıcaklık sınırı (şu an / açılıştan beri)."""
    d = [int(m.group(1), 16) if x and (m := re.search(r"throttled=(0x[0-9a-fA-F]+)", x)) else None for x in (once, sonra)]
    if d[1] is None:
        return DIKKAT, "Güç durumu okunamadı", "Bu denetim yalnız Raspberry Pi'de okur: vcgencmd get_throttled"
    s, kod = d[1], f" ({d[1]:#x})"
    if s & 0x1 or s & 0x10000 and d[0] is not None and not d[0] & 0x10000:
        return KOTU, "Gerilim ölçüm sırasında düştü" + kod, "Güç kaynağı ya da kablo yetmiyor: ../goz-denemesi.md § 5."
    if s & 0x10000:
        return KOTU, "Gerilim bu açılışta en az bir kez düştü" + kod, "Kısa ve kalın kabloyla yeniden başlat, yeniden denetle: ../goz-denemesi.md § 5."
    if s & 0xE000E:
        return DIKKAT, "Güç yetiyor ama Pi yavaşladı" + kod, "Neden sıcaklık: soğutucuyu tak, hava almasını sağla."
    return IYI, "Güç yetiyor" + kod, None


def isi_sonuc(c):
    if c is None:
        return DIKKAT, "Sıcaklık okunamadı", "vcgencmd measure_temp komutunu dene."
    m = f"Pi en çok {c:.0f} °C"
    if c >= ISI_KOTU:
        return KOTU, m + ", çok sıcak", "Kapat, soğut. Soğutucu tak, üstünü örtme."
    if c >= ISI_DIKKAT:
        return DIKKAT, m + ", ısınıyor", "Hava almasını sağla."
    return IYI, m, None


def sunucu_sonuc(cevap):
    if cevap:
        return IYI, "Sürüş ekranı çalışıyor", None
    return KOTU, "Sürüş ekranı cevap vermiyor", f"sudo systemctl restart {SERVIS}   sonra: journalctl -u {SERVIS} -n 30"


def ag_sonuc(adresler, ag, isim):
    """adresler: hostname -I. ag: nmcli -t -f ACTIVE,SIGNAL,SSID device wifi."""
    ipler = [a for a in (adresler or "").split() if re.fullmatch(r"\d+(\.\d+){3}", a) and not a.startswith("127.")]
    if not ipler:
        return KOTU, "Pi hiçbir ağda değil", "Bir dakika bekle: kendi ağını açar. Açmazsa: sudo zifyr-ag ac"
    if AG_ADRESI in ipler:
        return IYI, f"Pi kendi ağını açtı. Telefonu Zifyr ağına bağla, aç: http://{AG_ADRESI}:{KAPI}", None
    m = f"Telefon aynı ağdayken aç: http://{isim}.local:{KAPI} ya da http://{ipler[0]}:{KAPI}"
    guc = next((int(p[1]) for s in (ag or "").splitlines() if (p := s.split(":", 2))[0] == "yes" and len(p) == 3 and p[1].isdigit()), None)
    if guc is not None and guc < 40:
        return DIKKAT, f"{m} (Wi-Fi zayıf: %{guc})", "Modeme yaklaş."
    return IYI, m, None


# ---- okuma ----
def isi_oku(yol="/sys/class/thermal/thermal_zone0/temp"):
    try:
        return int(Path(yol).read_text()) / 1000
    except (OSError, ValueError):
        return None


def sunucu_cevap(adres=f"http://127.0.0.1:{KAPI}/", bekle=0.0, sure=3):
    son = time.monotonic() + bekle
    while True:
        try:
            urllib.request.urlopen(adres, timeout=sure).close()
            return True
        except urllib.error.HTTPError:
            return True                                      # giriş isteyen sunucu da çalışıyordur
        except OSError:
            if time.monotonic() >= son:
                return False
            time.sleep(1)


def olc(kam, sn, saat=time.monotonic, isi=isi_oku):
    """Kareleri sayar. İlk kare gelene kadar geçen süre sayılmaz. Dönüş: (kare aralığı sayısı, süre, en uzun ara, en yüksek sıcaklık)."""
    ilk, son_t, adet, uzun, en = None, 0.0, 0, 0.0, isi()
    bitis, isi_at = saat() + 8.0, saat()
    while saat() < bitis:
        kam.wait(0.5)
        t = kam.kare_t
        if t and t != son_t:
            if ilk is None:
                ilk, bitis = t, saat() + sn
            else:
                adet, uzun = adet + 1, max(uzun, t - son_t)
            son_t = t
        if saat() - isi_at >= 1.0:
            isi_at, c = saat(), isi()
            en = max((x for x in (en, c) if x is not None), default=None)
    if ilk is None:
        return 0, 0.0, 0.0, en
    return adet, saat() - ilk, max(uzun, saat() - son_t), en


def servis_acik():
    return subprocess.run(["systemctl", "is-active", "--quiet", SERVIS]).returncode == 0


def kamera_olc(sn):
    import zifyr as bm
    aygit = next(iter(bm.find_uvcs()), None)
    bicim = calistir("v4l2-ctl", "-d", aygit, "--list-formats") if aygit else None
    sonuc = [("Kamera", *kamera_sonuc(aygit, bicim))]
    if sonuc[0][1] == KOTU:
        return sonuc, isi_oku()
    try:
        kam = bm.UsbCamera(aygit, (640, 480), 24, False, False, ham=True)
    except OSError as exc:
        return sonuc + [("Görüntü", KOTU, f"Kamera açılamadı: {exc}", "./install.sh --goz komutunu yeniden çalıştır.")], isi_oku()
    try:
        adet, sure, uzun, en = olc(kam, sn)
    finally:
        kam.close()
        try:
            kam.proc.wait(5)
        except subprocess.TimeoutExpired:
            kam.proc.kill()
            kam.proc.wait()
    return sonuc + [("Görüntü", *kare_sonuc(adet, sure, uzun))], en


def yaz(L):
    en = max(len(a) for a, *_ in L)
    for ad, duzey, bulgu, ne in L:
        print(f" {IM[duzey]} {ad:<{en}}  {bulgu}")
        if ne:
            print(f"   {'':<{en}}  → {ne}")
    kotu, dikkat = (sum(d == x for _, d, *_ in L) for x in (KOTU, DIKKAT))
    print()
    if kotu:
        print(f"HAZIR DEĞİL: ✗ yazan {kotu} satırı düzelt, yeniden dene.")
    else:
        print("HAZIR" + (f", {dikkat} uyarı var." if dikkat else "."))
    return int(bool(kotu))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Göz denemesi denetimi")
    ap.add_argument("--dakika", type=float, default=0.25, help="görüntü ve güç ne kadar izlensin (varsayılan 15 saniye)")
    a = ap.parse_args(argv)
    if not 0 < a.dakika <= 120:
        ap.error("--dakika 0 ile 120 arasında olmalı")
    sn = 60 * a.dakika
    print(f"Zifyr Göz denetimi: {f'{a.dakika:g} dakika' if a.dakika >= 1 else f'{sn:.0f} saniye'} sürer\n", flush=True)
    acik = servis_acik()
    if acik:
        print("Sürüş ekranı ölçüm boyunca kapalı. Parola sorarsa Pi'nin parolasını yaz.\n", flush=True)
        if subprocess.run(["sudo", "systemctl", "stop", SERVIS]).returncode:
            print("Servis durdurulamadı, denetim yapılmadı.")
            return 1
    try:
        once = calistir("vcgencmd", "get_throttled")
        L, en = kamera_olc(sn)
        L += [("Güç", *guc_sonuc(once, calistir("vcgencmd", "get_throttled"))), ("Sıcaklık", *isi_sonuc(en))]
    finally:
        if acik:
            subprocess.run(["sudo", "systemctl", "start", SERVIS])
    L.append(("Ekran", *sunucu_sonuc(sunucu_cevap(bekle=25 if acik else 0))))
    L.append(("Bağlantı", *ag_sonuc(calistir("hostname", "-I"), calistir("nmcli", "-t", "-f", "ACTIVE,SIGNAL,SSID", "device", "wifi"), (calistir("hostname") or "zifyr").strip())))
    return yaz(L)


if __name__ == "__main__":
    sys.exit(main())
