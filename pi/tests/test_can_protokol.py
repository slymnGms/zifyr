# -*- coding: utf-8 -*-
"""CAN protokolü: kimlik planı, CRC, arıza kodu kodlaması, segment haritası, koşu kodlaması.
Pi tarafındaki sabitler aygıt yazılımının başlıklarıyla (bolge/src/protokol.h, harita.h) satır satır karşılaştırılır."""
import os
import random
import re
import unittest

from tests.ortak import BOLGE, PI, zifyr

bm = zifyr()


def baslik(ad):
    with open(os.path.join(BOLGE, "src", ad), encoding="utf-8") as f:
        return f.read()


class KimlikPlani(unittest.TestCase):
    def test_kimlik_alanlari(self):
        self.assertEqual(bm.can_id(0, 0, 0), 0x000)
        self.assertEqual(bm.can_id(1, 0, 3), 0x103)
        self.assertEqual(bm.can_id(3, 1, 2), 0x30A)
        self.assertEqual(bm.can_id(7, 31, 7), 0x7FF)                    # 11 bit sınırı

    def test_oncelik_sirasi(self):
        """Küçük kimlik hatta kazanır: güvenlik > sürüş aktüatörleri > LED kareleri > telemetri > teşhis."""
        guvenlik = [bm.ID_ESTOP, bm.ID_MODE_CMD, bm.ID_DRIVE_LOCK]
        kontrol = [bm.ID_HEARTBEAT, bm.ID_SERVO_CMD, bm.ID_SERVO_CFG, bm.ID_OUTPUT_CMD]
        led = [bm.ID_LED_BEGIN, bm.ID_LED_DATA, bm.ID_LED_SYNC, bm.ID_LED_FX]
        telemetri = [bm.ID_THERMAL, bm.ID_CHARGE, bm.ID_SERVO_STATE, bm.ID_INPUT_STATE, bm.ID_LED_STAT]
        teshis = [bm.ID_DTC_EVT, bm.ID_DTC_CMD, bm.ID_DISP_LINE, bm.ID_HELLO, bm.ID_CAPS, bm.ID_PAIR]
        siniflar = [guvenlik, kontrol, [bm.ID_INPUT_EVT], led, telemetri, teshis]
        for once, sonra in zip(siniflar, siniflar[1:]):
            self.assertLess(max(once) + 7, min(sonra))                  # en yüksek düğüm numarasıyla bile
        hepsi = [i for s in siniflar for i in s]
        self.assertEqual(len(hepsi), len(set(hepsi)))
        for i in hepsi:
            self.assertEqual(i & 7, 0)                                  # düğüm bitleri boş
            self.assertLess(i + 7, 0x800)

    def test_basliktaki_kimliklerle_ayni(self):
        metin = baslik("protokol.h")
        c = dict(re.findall(r"constexpr uint16_t (ID_\w+)\s*=\s*(0x[0-9A-Fa-f]+);", metin))
        self.assertGreaterEqual(len(c), 20)
        for ad, deger in c.items():
            if ad in ("ID_DIAG_REQ", "ID_DIAG_RESP"):                    # ayrılmış, Pi kullanmıyor
                continue
            self.assertEqual(getattr(bm, ad), int(deger, 16), ad)
        surum = re.search(r"PROTO_MAJOR = (\d+), PROTO_MINOR = (\d+)", metin)
        self.assertEqual(bm.CAN_PROTO, (int(surum.group(1)), int(surum.group(2))))
        durum = re.search(r"enum ZoneState[^{]*\{([^}]*)\}", metin).group(1)
        adlar = re.findall(r"(ZS_\w+) = (\d+)", durum)
        self.assertEqual(len(adlar), 7)
        for ad, n in adlar:
            self.assertEqual(getattr(bm, ad), int(n))
        ms = dict(re.findall(r"(\w+_MS) = (\d+)", metin))
        self.assertEqual(int(ms["PI_HB_MS"]), bm.CAN_PI_HB_S * 1000)
        self.assertEqual(int(ms["ZONE_HB_MS"]), bm.CAN_ZONE_HB_S * 1000)
        self.assertEqual(int(ms["PI_TIMEOUT_MS"]), bm.CAN_PI_TIMEOUT_S * 1000)
        self.assertEqual(int(ms["ZONE_TIMEOUT_MS"]), bm.CAN_ZONE_TIMEOUT_S * 1000)
        girisler = re.search(r"enum Input[^{]*\{([^}]*)\}", metin, re.S).group(1)
        for ad, n in re.findall(r"IN_(\w+) = (\d+)", girisler):
            if ad != "COUNT":
                self.assertEqual(bm.INPUT_NAMES[int(n)], ad.lower())

    def test_crc(self):
        self.assertEqual(bm.crc16(b"123456789"), 0x29B1)                 # CRC-16/CCITT-FALSE denetim değeri
        self.assertEqual(bm.crc16(b""), 0xFFFF)

    def test_kare_uzunlugu(self):
        self.assertEqual(bm.can_frame_bits(8), 135)                      # 111 bit + en çok 24 doldurma
        self.assertEqual(bm.can_frame_bits(0), 55)
        self.assertEqual(bm.can_frame_bits(1), 65)


class ArizaKodlari(unittest.TestCase):
    def test_kodlama(self):
        self.assertEqual(bm.dtc_encode("P-010"), 10)
        self.assertEqual(bm.dtc_encode("C-021"), 1 << 10 | 21)
        self.assertEqual(bm.dtc_encode("B-060"), 2 << 10 | 60)
        self.assertEqual(bm.dtc_encode("U-022"), 3 << 10 | 22)
        for kod in bm.DTC_TABLE:
            self.assertEqual(bm.dtc_decode(bm.dtc_encode(kod)), kod)
            self.assertLess(bm.dtc_encode(kod), 1 << 12)
            self.assertIn(bm.DTC_TABLE[kod][1], "KUB")
        for bozuk in ("X-001", "P-01", "P010", "U-1000"):
            with self.assertRaises(ValueError):
                bm.dtc_encode(bozuk)

    def test_kapaklar_md_taslagi_tabloda(self):
        """kapaklar.md § 6'daki bütün kodlar aynı önemle tabloda (aralıklar açılmış)."""
        yol = os.path.join(PI, "..", "kapaklar.md")
        with open(yol, encoding="utf-8") as f:
            bolum = f.read().split("## 6. Arıza kodu taslağı")[1].split("\n## ")[0]
        satirlar = [s for s in bolum.splitlines() if re.match(r"^\| [PCBU]-\d{3}", s)]
        self.assertEqual(len(satirlar), 27)
        for s in satirlar:
            hucre = [h.strip() for h in s.strip("|").split("|")]
            kodlar, onem = hucre[0], hucre[2]
            m = re.match(r"^([PCBU])-(\d{3})(?:(…| / )[PCBU]-(\d{3}))?$", kodlar)
            self.assertIsNotNone(m, kodlar)
            ilk, son = int(m.group(2)), int(m.group(4) or m.group(2))
            for n in range(ilk, son + 1):
                kod = f"{m.group(1)}-{n:03d}"
                self.assertIn(kod, bm.DTC_TABLE)
                self.assertEqual(bm.DTC_TABLE[kod][1], onem, kod)

    def test_bolge_kodlari_baslikla_ayni(self):
        metin = baslik("protokol.h")
        sabit = {ad: (harf, int(no)) for ad, harf, no in re.findall(r"constexpr uint16_t (DTC_\w+) = dtc\('(\w)', (\d+)\);", metin)}
        self.assertEqual(sabit["DTC_PI_SILENT"], ("U", 22))
        for ad, (harf, no) in sabit.items():
            self.assertIn(f"{harf}-{no:03d}", bm.DTC_TABLE, ad)
        for ad, harf, no in re.findall(r"constexpr uint16_t (dtc\w+)\(uint8_t k\) \{ return dtc\('(\w)', (\d+) \+ k\); \}", metin):
            for k in range(3):
                self.assertIn(f"{harf}-{int(no) + k:03d}", bm.DTC_TABLE, ad)


class Harita(unittest.TestCase):
    def test_baslikla_ayni(self):
        metin = baslik("harita.h")
        tablo = metin.split("constexpr Segment SEGMENTS[] = {")[1].split("};")[0]
        satirlar = re.findall(r"\{N_(\w), (\d+), (\d+), (\d+), (\d+), (true|false), R_(\w+)\}", tablo)
        beklenen = [(z, int(p), int(o), int(g), int(n), r == "true", rol.lower()) for z, p, o, g, n, r, rol in satirlar]
        self.assertEqual(beklenen, [tuple(s) for s in bm.CAN_SEGMENTS])
        servolar = re.findall(r'\{N_(\w), (\d+), \d+, \d+, \d+, \d+, (?:true|false), (true|false), OPT_(\w+), "(\w+)"\}', metin)
        self.assertEqual(len(servolar), 5)
        ad = {"shield": "shield", "airbrake": "airbrake", "fin_l": "fin", "fin_r": "fin", "charge_flap": "charge_flap"}
        self.assertEqual({(z, int(ch)) for z, ch, tut, _, _ in servolar if tut == "true"}, bm.CAN_SERVO_HOLD)
        self.assertEqual({(ad[isim], ops.lower()) for _, _, _, ops, isim in servolar}, set(bm.CAN_SERVO_OPT.items()))
        servolar = [(z, ch, isim) for z, ch, _, _, isim in servolar]
        pi = {(z, ch, hedef) for hedef, yerler in bm.CAN_SERVOS.items() for z, ch in yerler}
        self.assertEqual({(z, int(ch), ad[isim]) for z, ch, isim in servolar}, pi)
        girisler = re.findall(r"\{N_(\w), IN_(\w+), IK_\w+, (\w+)\}", metin)
        self.assertEqual({g.lower(): o[4:].lower() for _, g, o in girisler if o != "0"}, bm.CAN_INPUT_OPT)
        girisler = [(z, g) for z, g, _ in girisler]
        bitler = {ad.lower(): int(v) for ad, v in re.findall(r"OPT_(\w+) = (\d+)", baslik("protokol.h"))}
        self.assertEqual(bitler.pop("hepsi"), 255)
        self.assertEqual(bitler, {ad: 1 << i for i, ad in enumerate(bm.OPSIYONLAR)})
        self.assertEqual({(z, g.lower()) for z, g in girisler}, {(z, g) for z, hepsi in bm.CAN_INPUTS.items() for g in hepsi})

    def test_model_tablosuyla_ayni(self):
        """kablo-demeti.md → Bölge kartları: LED çıkışları ve servo kanalları yazılımdaki tabloyla aynı mı?"""
        yol = os.path.join(os.path.dirname(PI), "kablo-demeti.md")
        if not os.path.exists(yol):
            self.skipTest("kablo-demeti.md yok")
        with open(yol, encoding="utf-8") as f:
            metin = f.read()
        satirlar = re.findall(r"\| `ZONE_(\w)` \| `LED(\d)` \| (\d) \| (\d+)–(\d+) \| (\d+)–(\d+) \| (\d+) \| ([01]) \|", metin)
        if not satirlar:
            self.skipTest("kablo-demeti.md'de bölge LED tablosu yok")
        tablo = set()
        for z, port, _zincir, _a, _b, g0, g1, n, rev in satirlar:
            self.assertEqual(int(g1) - int(g0) + 1, int(n), f"ZONE_{z} LED{port}")
            tablo.add((z, int(port), int(g0), int(n), rev == "1"))
        pi = {}
        for z, port, _off, g, n, rev, _rol in bm.CAN_SEGMENTS:           # aynı çıkıştaki ardışık bölümler tabloda tek satırdır
            k = (z, port)
            pi[k] = (min(pi[k][0], g), pi[k][1] + n, rev) if k in pi else (g, n, rev)
        self.assertEqual({(z, port, g, n, rev) for (z, port), (g, n, rev) in pi.items()}, tablo)
        for desen, ad, yer in ((r"`ZONE_F` \| `SRV0` \|[^|]*\| burun kalkanı \(`shield`", "shield", (("F", 0),)),
                               (r"`ZONE_R` \| `SRV0` \|[^|]*\| hava freni \(`airbrake`\)", "airbrake", (("R", 0),)),
                               (r"`ZONE_R` \| `SRV1`, `SRV2` \|[^|]*\| sol / sağ yüzgeç \(`fin`\)", "fin", (("R", 1), ("R", 2)))):
            self.assertTrue(re.search(desen, metin), f"tabloda {ad} satırı değişmiş")
            self.assertEqual(bm.CAN_SERVOS[ad], yer)

    def test_kaplama_ve_roller(self):
        cfg = bm.DEFAULTS
        zincir = bm.led_layout(cfg["leds"]["counts"])
        duz = [p for c in zincir for p in c]
        self.assertEqual(len(duz), 292)
        m = bm.ZoneMap()
        self.assertEqual(m.count, {"F": 70, "M": 128, "R": 94})
        rol = {"v": {"v"}, "intake": {"intake"}, "hood": {"hood"}, "side": {"gill", "sill"}, "fin": {"fin"}, "tail": {"tail"}}
        gorulen = set()
        for z, port, off, start, n, rev, r in bm.CAN_SEGMENTS:
            for i in range(start, start + n):
                self.assertIn(duz[i][0], rol[r], f"piksel {i}")           # segmentin rolü led_layout bölgesiyle tutuyor
                self.assertNotIn(i, gorulen)
                gorulen.add(i)
        self.assertEqual(len(gorulen), 292)
        # Sol / sağ ayrımı: orta kartın iki yan çıkışı ve arka kartın iki yüzgeç çıkışı karşı taraflarda
        self.assertTrue(all(duz[i][1] == -1 for i in range(128, 163)) and all(duz[i][1] == 1 for i in range(205, 240)))
        self.assertTrue(all(duz[i][1] == -1 for i in range(163, 184)) and all(duz[i][1] == 1 for i in range(184, 205)))

    def test_eksik_ya_da_cakisan_harita_reddedilir(self):
        with self.assertRaises(ValueError):
            bm.ZoneMap(bm.CAN_SEGMENTS[:-1])
        with self.assertRaises(ValueError):
            bm.ZoneMap(bm.CAN_SEGMENTS + (("R", 2, 52, 0, 4, False, "tail"),))

    def test_bol_birlestir(self):
        rnd = random.Random(7)
        m = bm.ZoneMap()
        kare = bytes(rnd.randrange(256) for _ in range(876))
        parca = m.split(kare)
        self.assertEqual({z: len(p) for z, p in parca.items()}, {"F": 210, "M": 384, "R": 282})
        self.assertEqual(m.join(parca), kare)
        self.assertEqual(parca["F"], kare[:210])
        self.assertEqual(parca["M"][:174], kare[210:384])                # kaput
        self.assertEqual(parca["R"][:156], kare[720:])                   # stop bandı arka kartın ilk çıkışı
        self.assertEqual(parca["R"][156:], kare[3 * 163:3 * 205])        # sol + sağ yüzgeç

    def test_ters_beslenen_serit(self):
        m = bm.ZoneMap()
        yerel = b"".join(bytes([i, 0, 0]) for i in range(94))
        port = m.ports("R", yerel)
        self.assertEqual([len(port[p]) // 3 for p in (0, 1, 2)], [52, 21, 21])
        self.assertEqual(port[0][0], 0)
        self.assertEqual(port[1][0], 52)
        self.assertEqual(port[2][0], 93)                                 # sağ yüzgeç: mantıksal son piksel şeridin başında
        self.assertEqual(port[2][3 * 20], 73)
        orta = m.ports("M", b"".join(bytes([i, 0, 0]) for i in range(128)))
        self.assertEqual((orta[1][0], orta[2][0], orta[2][3 * 34]), (58, 127, 93))   # sağ etek + solungaç da sondan beslenir
        self.assertEqual(len(m.ports("F", bytes(210))[0]), 210)          # V bandı + hava girişi tek şerit


class Kosular(unittest.TestCase):
    def test_gidis_donus(self):
        rnd = random.Random(3)
        for n in (1, 2, 70, 94, 128):
            onceki = bytes(3 * n)
            for tur in range(60):
                simdi = bytearray(onceki)
                secim = rnd.random()
                for i in range(n):
                    if secim < 0.3 and rnd.random() < 0.1:               # seyrek değişim
                        simdi[3 * i:3 * i + 3] = bytes(rnd.randrange(256) for _ in range(3))
                    elif 0.3 <= secim < 0.6 and i >= n // 3:             # uzun tek renk
                        simdi[3 * i:3 * i + 3] = bytes([tur, 2, 3])
                    elif secim >= 0.6:                                   # her piksel farklı
                        simdi[3 * i:3 * i + 3] = bytes(rnd.randrange(256) for _ in range(3))
                simdi = bytes(simdi)
                fark = bm.led_runs(onceki, simdi)
                self.assertEqual(bm.led_runs_apply(onceki, fark), simdi)
                anahtar = bm.led_runs(None, simdi)
                self.assertEqual(bm.led_runs_apply(bytes(3 * n), anahtar), simdi)
                self.assertLessEqual(len(anahtar), 2 * ((n + 127) // 128) + 3 * n)   # en kötü: düz veri + başlık
                onceki = simdi

    def test_kisa_durumlar(self):
        siyah = bytes(3 * 128)
        self.assertEqual(bm.led_runs(None, siyah), b"")                  # siyah anahtar kare: yük yok
        self.assertEqual(bm.led_runs(siyah, siyah), b"")
        tek_renk = bytes([9, 8, 7]) * 128
        self.assertEqual(bm.led_runs(None, tek_renk), bytes([0, 0x80 | 127, 9, 8, 7]))
        bir = bytearray(siyah)
        bir[30:33] = b"\x01\x02\x03"
        self.assertEqual(bm.led_runs(siyah, bytes(bir)), bytes([10, 0, 1, 2, 3]))

    def test_bozuk_yuk(self):
        self.assertIsNone(bm.led_runs_apply(bytes(30), bytes([9, 1, 1, 2, 3, 4, 5, 6])))    # sınır dışı
        self.assertIsNone(bm.led_runs_apply(bytes(30), bytes([0, 1, 1, 2, 3])))             # yarım
        self.assertIsNone(bm.led_runs_apply(bytes(30), bytes([0])))

    def test_aktarim_kareleri(self):
        yuk = bytes(range(20))
        kareler = bm.led_transfer(2, 17, False, 16, yuk)
        self.assertEqual(kareler[0], (bm.ID_LED_BEGIN + 2, bytes([17, 0, 16, 20, 0]) + bm.crc16(yuk).to_bytes(2, "little")))
        self.assertEqual([k[0] for k in kareler[1:]], [bm.ID_LED_DATA + 2] * 3)
        self.assertEqual(kareler[1][1], bytes([0]) + yuk[:7])
        self.assertEqual(kareler[3][1], bytes([2]) + yuk[14:])
        self.assertTrue(all(len(k[1]) <= 8 for k in kareler))
        self.assertEqual(len(bm.led_transfer(1, 1, True, 0, b"")), 1)    # boş anahtar kare: yalnız BEGIN


if __name__ == "__main__":
    unittest.main()
