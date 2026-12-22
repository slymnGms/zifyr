# -*- coding: utf-8 -*-
"""Pi ↔ üç bölge kartı, sahte CAN üzerinde: kare bölünür, taşınır, bölgeler yeniden kurar; piksel piksel aynı mı?
Hat başına akım sınırı CAN yolunda da aynı encode()'dan mı geliyor? Kare kaybında toparlanıyor mu? Bant bütçesi tutuluyor mu?"""
import random
import unittest

from tests.ortak import Kurulum, ayar, zifyr, surus

bm = zifyr()

SAHNELER = [
    {"v": 0.0, "t": 0.0},
    {"v": 2.4, "t": 0.5, "head": True},
    {"v": 4.0, "t": 0.9, "boost": True},
    {"v": 0.6, "t": 0.2, "s": 0.8},
    {"v": 1.5, "t": 0.3, "stage": "brake", "brake": True},
    {"v": -0.3, "t": -0.3, "park": True, "rear_dist": 0.2},
    {"locked": True},
    {"v": 1.0, "t": 0.3, "battery": "low"},
]


class KareTasima(unittest.TestCase):
    def test_bolgeler_kareyi_piksel_piksel_kurar(self):
        k = Kurulum()
        k.ilerle(1.0)                                                    # eşleşme
        self.assertTrue(all(z.state == bm.ZS_RUN for z in k.zones.values()))
        gorulen = 0
        for i, sahne in enumerate(SAHNELER):
            for adim in range(40):                                       # sahne başına 1,3 sn, 30 kare/sn
                now = k.saat.t
                kare = k.show.encode(surus(bm, k.show, now, **sahne))
                self.assertEqual(len(kare), 876)
                k.link.show(kare)
                k.ilerle(1 / 30)
                if k.link.z["F"]["shadow"] is not None and k.link.map.join({z: k.link.z[z]["shadow"] for z in "FMR"}) == kare:
                    self.assertEqual(k.bolge_kare(), kare, f"sahne {i}, adım {adim}")
                    gorulen += 1
            # sahnenin son karesi sabit kalınca bölgeler tam olarak onu gösterir
            k.ilerle(0.3)
            self.assertEqual(k.bolge_kare(), kare, f"sahne {i}")
        self.assertGreater(gorulen, 200)
        for z in k.zones.values():
            self.assertEqual(z.bad, 0)
            self.assertFalse(z.need_key)
        self.assertGreater(k.link.stats["delta"], k.link.stats["key"])   # çoğu aktarım fark karesi

    def test_cikislardaki_serit_sirasi(self):
        """Bölge kartının veri çıkışlarına giden baytlar, ESP32 yolundaki zincirlerin aynı pikselleri."""
        k = Kurulum()
        k.ilerle(1.0)
        rnd = random.Random(11)
        kare = bytes(rnd.randrange(256) for _ in range(876))
        k.link.show(kare)
        k.ilerle(0.3)
        self.assertEqual(k.bolge_kare(), kare)
        px = lambda i: kare[3 * i:3 * i + 3]                             # noqa: E731
        on = k.map.ports("F", k.zones["F"].shown)[0]
        self.assertEqual(on, kare[:210])                                 # zincir 0 olduğu gibi
        orta = k.map.ports("M", k.zones["M"].shown)
        self.assertEqual(orta[0], kare[210:384])                         # zincir 1 (kaput)
        self.assertEqual(orta[1], kare[3 * 128:3 * 163])                 # zincir 2'nin sol başı
        self.assertEqual(orta[2], b"".join(px(i) for i in range(239, 204, -1)))   # sağ etek + solungaç: aralığın sonundan beslenir
        arka = k.map.ports("R", k.zones["R"].shown)
        self.assertEqual(arka[0], kare[3 * 240:])                        # LED0: zincir 3 (stop)
        self.assertEqual(arka[1], kare[3 * 163:3 * 184])                 # LED1: sol yüzgeç
        self.assertEqual(arka[2], b"".join(px(i) for i in range(204, 183, -1)))   # LED2: sağ yüzgeç, sondan beslenir

    def test_kayip_karede_toparlanir(self):
        """Hatta kaybolan veri, BEGIN ya da SYNC karesi görüntüyü bozmaz; en geç bir sonraki anahtar karede düzelir."""
        for hedef in (bm.ID_LED_DATA + 2, bm.ID_LED_BEGIN + 3, bm.ID_LED_SYNC):
            k = Kurulum(keyframe_s=30.0)                                 # düzenli anahtar kare yardım etmesin
            k.ilerle(1.0)
            rnd = random.Random(5)
            sayac = {"n": 0}

            def dusur(cid, data, hedef=hedef, sayac=sayac):
                if cid == hedef:
                    sayac["n"] += 1
                    return sayac["n"] in (3, 4, 11)
                return False

            k.bus.drop = dusur
            kare = None
            for adim in range(60):
                kare = bytes(rnd.randrange(256) for _ in range(876)) if adim % 2 == 0 else kare
                k.link.show(kare)
                k.ilerle(1 / 30)
                for z in k.zones.values():                               # bozuk kare hiç gösterilmez: ya eski ya yeni
                    self.assertEqual(len(z.shown), 3 * z.n)
            k.bus.drop = None
            k.ilerle(0.6)
            self.assertEqual(k.bolge_kare(), kare, hex(hedef))
            self.assertGreaterEqual(sayac["n"], 11)
            self.assertGreaterEqual(k.link.stats["key"], 4)              # kayıptan sonra anahtar kare gönderildi

    def test_sync_kaybi_duragan_sahnede_de_duzelir(self):
        """Son SYNC kaybolur ve sahne artık değişmezse: Pi kalp atışındaki kare numarasından anlar, yeniden yollar."""
        k = Kurulum(keyframe_s=30.0)
        k.ilerle(1.0)
        a, b = bytes([10, 20, 30]) * 292, bytes([40, 50, 60]) * 292
        k.link.show(a)
        k.ilerle(0.2)
        self.assertEqual(k.bolge_kare(), a)
        k.bus.drop = lambda cid, data: cid == bm.ID_LED_SYNC
        k.link.show(b)
        k.ilerle(0.1)
        k.bus.drop = None
        self.assertEqual(k.bolge_kare(), a)                              # SYNC gelmedi: eski kare duruyor
        k.ilerle(0.6)
        self.assertEqual(k.bolge_kare(), b)

    def test_degismeyen_bolgeye_kare_gitmez(self):
        k = Kurulum(keyframe_s=30.0)
        k.ilerle(1.0)
        kare = bytearray(876)
        k.link.show(bytes(kare))
        k.ilerle(0.3)
        k.bus.keep = True
        kare[3 * 250:3 * 250 + 3] = b"\xff\x00\x00"                      # yalnız stop bandında bir piksel
        k.link.show(bytes(kare))
        k.ilerle(0.2)
        led = [(cid, d) for cid, d in k.bus.sent if cid & 0x700 == 0x300]
        self.assertEqual([cid for cid, _ in led], [bm.ID_LED_BEGIN + 3, bm.ID_LED_DATA + 3, bm.ID_LED_SYNC])
        self.assertEqual(led[1][1], bytes([0, 10, 0, 255, 0, 0]))        # sıra 0; bölge içi 10. piksel (stop bandı arka kartın ilk çıkışı), 1 piksel, kırmızı
        self.assertEqual(k.bolge_kare(), bytes(kare))

    def test_bant_butcesi(self):
        """En kötü sahne (her piksel her karede değişir): LED trafiği bütçeyi aşmaz, kare hızı düşer, görüntü tutarlı kalır."""
        k = Kurulum(led_fps=30, led_budget=0.5)
        k.ilerle(1.0)
        rnd = random.Random(1)
        s0 = dict(k.link.stats)
        t0 = k.saat.t
        kare = None
        for _ in range(250):                                             # 5 sn, Pilot döngüsü gibi 50 Hz kare üretir
            kare = bytes(rnd.randrange(256) for _ in range(876))
            k.link.show(kare)
            k.ilerle(0.02)
        sure = k.saat.t - t0
        bit = k.link.stats["bits"] - s0["bits"]
        fps = (k.link.stats["frames"] - s0["frames"]) / sure
        self.assertLess(bit / sure, 0.5 * 500000 * 1.06)                 # bütçe + kalp atışı vb.
        self.assertGreater(fps, 12)                                      # 126 veri karesi: 500 kbit/s'nin yarısıyla ≈ 14 kare/sn
        self.assertLess(fps, 17)
        self.assertGreater(k.link.stats["skipped"], 0)
        k.ilerle(0.5)
        self.assertEqual(k.bolge_kare(), kare)                           # atlanan kareler görüntüyü bozmaz, en yenisi gelir

    def test_olagan_surus_30_kare(self):
        k = Kurulum()
        k.ilerle(1.0)
        s0, t0 = dict(k.link.stats), k.saat.t
        for _ in range(150):                                             # 3 sn seyir: eşikte akan çizgiler, yüzgeçler, hız göstergesi
            k.link.show(k.show.encode(surus(bm, k.show, k.saat.t, v=2.4, t=0.5, head=True)))
            k.ilerle(0.02)
        sure = k.saat.t - t0
        fps = (k.link.stats["frames"] - s0["frames"]) / sure
        yuk = (k.link.stats["bits"] - s0["bits"]) / sure / 500000
        self.assertGreater(fps, 24)                                      # değişmeyen kare gönderilmez: 30'un biraz altı olağan
        self.assertLess(yuk, 0.25)
        self.assertEqual(k.link.stats["skipped"], s0["skipped"])


class AkimSiniri(unittest.TestCase):
    def test_can_yolunda_ayni_encode(self):
        """Taşıma seçimi kareyi değiştirmez: ESP32 yolundaki baytlar ile bölgelerin gösterdiği baytlar aynı."""
        _, cfg_can = ayar()
        _, cfg_esp = ayar()
        cfg_esp["leds"]["transport"] = "esp32"
        a, b = bm.LightShow(cfg_can), bm.LightShow(cfg_esp)
        beyaz = [(1.0, 1.0, 1.0)] * 292
        self.assertEqual(a.encode(beyaz), b.encode(beyaz))
        self.assertEqual(a.line_amps, b.line_amps)

    def test_tam_beyazda_varsayilan_sinirlar(self):
        k = Kurulum()
        k.ilerle(1.0)
        beyaz = [(1.0, 1.0, 1.0)] * 292
        kare = k.show.encode(beyaz)
        hat = {h["name"]: h for h in k.show.line_amps}
        self.assertAlmostEqual(hat["A"]["amps"], 7.68, places=2)         # 128 piksel × 60 mA < 8 A
        self.assertAlmostEqual(hat["B"]["amps"], 9.84, places=2)         # 164 piksel × 60 mA < 12 A
        self.assertFalse(hat["A"]["limited"] or hat["B"]["limited"])
        self.assertEqual(kare, b"\xff" * 876)
        k.link.show(kare)
        k.ilerle(0.3)
        self.assertEqual(k.bolge_kare(), kare)

    def test_bolgelerdeki_akim_hat_sinirini_asmaz(self):
        """Bölgelerin gerçekten gösterdiği baytlardan hat akımı: A = ön + kaput (orta kartın 0. çıkışı), B = yanlar + arka."""
        bm_, cfg = ayar()
        cfg["leds"]["lines"] = [{"name": "A", "chains": [0, 1], "max_amps": 3.0}, {"name": "B", "chains": [2, 3], "max_amps": 5.0}]
        k = Kurulum()
        k.cfg["leds"]["lines"] = cfg["leds"]["lines"]
        k.show = bm.LightShow(k.cfg)
        k.ilerle(1.0)
        kare = k.show.encode([(1.0, 1.0, 1.0)] * 292)
        k.link.show(kare)
        k.ilerle(0.3)
        amp = lambda b: sum(x / 255 * 0.02 for x in b)                   # noqa: E731  (kanal başına 20 mA, doğrusal bayt)
        orta = k.map.ports("M", k.zones["M"].shown)
        arka = k.zones["R"].shown
        a = amp(k.zones["F"].shown) + amp(orta[0])
        b = amp(orta[1]) + amp(orta[2]) + amp(arka)
        # encode sınırı görev oranında (gamma sonrası) uygular; bayt toplamı da aynı oranı verir
        self.assertAlmostEqual(a, 3.0, delta=0.05)
        self.assertAlmostEqual(b, 5.0, delta=0.05)
        self.assertEqual([h["limited"] for h in k.show.line_amps], [True, True])
        self.assertEqual(k.bolge_kare(), kare)


if __name__ == "__main__":
    unittest.main()
