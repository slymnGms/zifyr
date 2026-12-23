# -*- coding: utf-8 -*-
"""Kare hızı ve veri yolu yükü: gerçek LightShow sahneleri 500 kbit/s CAN'e sığıyor mu?
Ölçüm tablosu için:  python3 -m tests.test_can_yuk   (can_protokol.md § Kare hızı bu çıktıdan)."""
import random
import unittest

from tests.ortak import Kurulum, zifyr, surus

bm = zifyr()


def dongu(k, t):
    if not getattr(k, "_dongu", False):
        u = bm.default_led_user()
        for z in u["zones"].values():
            z["fx"] = "cycle"
        k.show.user, k._dongu = u, True
    return k.show.encode(surus(bm, k.show, t, v=2.0, t=0.4))


_rnd = random.Random(1)
SAHNELER = [
    ("bekleme (duran araç)", lambda k, t: k.show.encode(surus(bm, k.show, t)), {}),
    ("seyir 2,4 m/sn, far açık", lambda k, t: k.show.encode(surus(bm, k.show, t, v=2.4, t=0.5, head=True)), {}),
    ("turbo 4 m/sn", lambda k, t: k.show.encode(surus(bm, k.show, t, v=4.0, t=0.9, boost=True)), {}),
    ("acil fren", lambda k, t: k.show.encode(surus(bm, k.show, t, v=1.5, t=0.3, stage="brake", brake=True)), {}),
    ("park", lambda k, t: k.show.encode(surus(bm, k.show, t, v=-0.3, t=-0.3, park=True, rear_dist=0.2)), {}),
    ("kilitli (kırmızı tarayıcı)", lambda k, t: k.show.encode(surus(bm, k.show, t, locked=True)), {}),
    ("bütün bölgeler renk döngüsü", dongu, {}),
    ("gürültü: her piksel her karede", lambda k, t: bytes(_rnd.randrange(256) for _ in range(864)), {}),
    ("gürültü, bütçe %70", lambda k, t: bytes(_rnd.randrange(256) for _ in range(864)), {"led_budget": 0.7}),
]


def olc(uret, sn=4.0, **can):
    """Pilot döngüsü gibi 50 Hz kare üretir; dönen: (gönderilen kare/sn, CAN kare/sn, veri yolu yükü 0…1, atlanan)."""
    k = Kurulum(**can)
    k.ilerle(1.0)
    s0, t0 = dict(k.link.stats), k.saat.t
    for _ in range(int(sn / 0.02)):
        k.link.show(uret(k, k.saat.t))
        k.ilerle(0.02)
    d, s = k.saat.t - t0, k.link.stats
    return ((s["frames"] - s0["frames"]) / d, (s["tx"] - s0["tx"]) / d, (s["bits"] - s0["bits"]) / d / k.cfg["can"]["bitrate"],
            s["skipped"] - s0["skipped"])


class Yuk(unittest.TestCase):
    def test_ham_akis_hesabi(self):
        """Sıkıştırmasız 30 kare/sn sığmaz: 288 × 3 = 864 bayt, kare başına 7 bayt → 124 veri + 3 başlangıç + 1 gösterim karesi."""
        veri = sum(-(-3 * n // 7) for n in (70, 128, 90))
        self.assertEqual(veri, 124)
        bit = veri * bm.can_frame_bits(8) + 3 * bm.can_frame_bits(7) + bm.can_frame_bits(1)
        self.assertGreater(30 * bit, 500000)                             # en kötü doldurmayla 30 kare/sn > 500 kbit/s
        self.assertGreater(30 * (veri * 111 + 3 * 103 + 55), 0.8 * 500000)   # doldurmasız bile hattın %80'inden fazla
        self.assertAlmostEqual(0.5 * 500000 / bit, 14.3, delta=0.6)      # bandın yarısıyla en kötü durumda ≈ 14 kare/sn

    def test_sahneler(self):
        sonuc = {ad: olc(uret, **can) for ad, uret, can in SAHNELER}
        for ad in ("bekleme (duran araç)", "seyir 2,4 m/sn, far açık", "turbo 4 m/sn", "acil fren", "park", "kilitli (kırmızı tarayıcı)"):
            fps, kare, yuk, atlanan = sonuc[ad]
            self.assertEqual(atlanan, 0, ad)                             # olağan sürüş sahneleri hiç kare atlamaz
            self.assertLess(yuk, 0.5, ad)
        self.assertGreater(sonuc["turbo 4 m/sn"][0], 29)
        for ad in ("bütün bölgeler renk döngüsü", "gürültü: her piksel her karede"):
            fps, kare, yuk, atlanan = sonuc[ad]
            self.assertGreater(fps, 13, ad)                              # en kötü durumda kare hızı düşer, bütçe aşılmaz
            self.assertLess(yuk, 0.54, ad)
        self.assertGreater(sonuc["gürültü, bütçe %70"][0], 19)


if __name__ == "__main__":
    print(f"{'sahne':34s} {'kare/sn':>8s} {'CAN kare/sn':>12s} {'yük':>6s} {'atlanan':>8s}")
    for ad, uret, can in SAHNELER:
        fps, kare, yuk, atlanan = olc(uret, **can)
        print(f"{ad:34s} {fps:8.1f} {kare:12.0f} {yuk:6.1%} {atlanan:8d}")
