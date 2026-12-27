#!/usr/bin/env python3
"""Aracın seslerini dinlemek için örnek WAV dosyaları yazar (arac-sesi.md). Araç da sunucu da gerekmez, yalnız numpy.

    python3 -B tools/ses_ornek.py ~/Desktop/zifyr-sesleri

Sesler araçtakiyle aynı koddan çıkar (pi/ses_uretim.py, pi/vites.py); depoya konmaz, her an yeniden üretilir."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pi"))
from ses_uretim import BLOK, HZ, Karistirici, Komut, wav_yaz      # noqa: E402
from vites import PAKET, Vites                                    # noqa: E402
from devir import Devir                                           # noqa: E402
from tests.motor_surus import VMAX as V30, surus as surus30       # noqa: E402
from v8_ses import GENIS, KUCUK, V8Ses, YolSes                    # noqa: E402

DT, VMAX = BLOK / HZ, 4.4                                         # 16 km/sa kipi


def uret(sn, adim):
    """adim(k, t): her blokta komutu değiştirir."""
    k = Komut()
    k.duzey = 0.7
    m = Karistirici(k)
    return np.concatenate([(adim(k, i * DT), m.blok())[1] for i in range(int(sn / DT))])


def gaz(t):
    """2 sn rölanti, 7 sn gaz, 2 sn sabit, sonra bırak."""
    return 0.0 if t < 2 or t > 11 else 0.95 if t < 9 else 0.35


def surus(ad, vitesli):
    vit, d = Vites(), {"v": 0.0, "ilk": True}

    def adim(k, t):
        if d["ilk"]:
            d["ilk"], k.paket = False, ad
            if "oranlar" not in PAKET[ad]:
                k.motor_tek.append(f"kontak:{ad}")
        g = gaz(t) * vit.carpan
        d["v"] = max(0.0, d["v"] + ((g * 5.2 - d["v"]) / 2.2 - (0.8 if g == 0 else 0)) * DT)
        vit.adim(DT, d["v"], g, VMAX, ad, vitesli, True, t > 0.6)
        if vit.gecti and "oranlar" not in PAKET[ad]:
            k.motor_tek.append(f"vites:{ad}")
        k.motor, k.devir, k.yuk, k.ates, k.turbo = t > 0.6, vit.devir, vit.yuk if "oranlar" in PAKET[ad] else g, vit.ates, ad == "turbin" and 6 < t < 9
    return uret(15, adim)


def otuz(ad, cikis=GENIS, motor=0.7, yol=0.4):
    """30 sn'lik ortak sürüş: rölanti, kalkış, vitesler, gaz kesme, kayma, fren, duruş. Dönüş: ses, [(t, devir, yük, vites, gaz, hız)]."""
    d, m, y, parca, kayit = Devir(PAKET[ad]), V8Ses(ad, cikis), YolSes(), [], []
    for t, g, v, kay, fr in surus30(DT):
        d.adim(DT, g, v, V30, True, True, fr)
        parca.append(np.clip(motor * m.al(BLOK, d.devir, d.yuk, d.ates) + yol * y.al(BLOK, v / 8, kay), -0.8, 0.8))
        kayit.append((t, d.devir, d.yuk, d.no, g, v))
    return np.concatenate(parca), np.array(kayit)


def yavas(k, t):
    k.yavas = (0.25 * t, False, 1.0) if t < 5 else (0.6, True, 1.0) if t < 9 else None


def korna(k, t):
    k.korna = 0.3 < t < 0.6 or 0.9 < t < 2.2


def kisa(k, t):
    for i, ad in enumerate(("selam", "nese", "saskin", "hayir", "hazir")):
        if i * 1.5 <= t < i * 1.5 + DT:
            k.kisa.append(ad)


def alarm(k, t):
    k.alarm = 0.7 if t < 5 else 0.0


def oncelik(k, t):
    """Motor ve korna çalarken engel uyarısı, sonunda STOP."""
    k.paket, k.motor, k.devir, k.yuk, k.korna = "v8", t < 5, 3200, 0.7, 1 < t < 5
    if 2.5 <= t < 2.5 + DT:
        k.uyari.append("engel")
    if 5 <= t < 5 + DT:
        k.kes += 1
        k.uyari.append("dur")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    yer = Path(sys.argv[1]).expanduser()
    yer.mkdir(parents=True, exist_ok=True)
    isler = {**{f"motor-{a}": (lambda a=a: surus(a, False)) for a in PAKET},
             **{f"vitesli-{a}": (lambda a=a: surus(a, True)) for a, p in PAKET.items() if p["vites"]},
             "yavas-gidis": lambda: uret(10, yavas), "korna": lambda: uret(3, korna), "kisa-sesler": lambda: uret(8, kisa),
             **{f"surus30-{a}{ek}": (lambda a=a, c=c: otuz(a, c)[0]) for a, p in PAKET.items() if "oranlar" in p for ek, c in (("", GENIS), ("-kucuk-hoparlor", KUCUK))},
             "nobet-alarmi": lambda: uret(6, alarm), "uyari-onceligi-ve-stop": lambda: uret(7, oncelik)}
    for ad, f in isler.items():
        x = f()
        wav_yaz(yer / f"{ad}.wav", x)
        print(f"{ad}.wav  {len(x) / HZ:.1f} sn  tepe {np.abs(x).max():.2f}  ort {np.sqrt((x ** 2).mean()):.3f}")


if __name__ == "__main__":
    main()
