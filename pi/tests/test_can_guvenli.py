# -*- coding: utf-8 -*-
"""Zaman aşımı → güvenli durum, eşleşme / sürüm, arıza kodları, sürüş kilidi, servolar, ekran, kapanış.
Pi tarafı (ZoneLink, Pilot) + benzetilmiş üç bölge kartı; saat elle ilerler."""
import unittest

from tests.ortak import Kurulum, zifyr

bm = zifyr()


def kodlar(k):
    return {d["code"] for d in k.link.dtc_list()}


class Eslesme(unittest.TestCase):
    def test_eslesince_ilk_atis_gelmeden_u022_yazilmaz(self):
        """Pi önce eşleşme, sonra kalp atışı yollar: arada geçen süre "Pi yanıt vermiyor" arızası değildir; atış hiç gelmezse arızadır."""
        z = bm.SimZone("F", bm.ZoneMap())
        z.tick(1.0)
        z.on_frame(bm.ID_PAIR + z.node, bytes([*bm.CAN_PROTO, 7, 0, 0]), 1.0)
        z.tick(1.3)
        self.assertEqual(z.state, bm.ZS_SAFE)
        self.assertFalse(z.dtc.get("U-022", [0, False])[1])
        z.tick(1.7)
        self.assertTrue(z.dtc["U-022"][1])

    def test_acilis_ve_eslesme(self):
        k = Kurulum()
        self.assertTrue(all(z.state == bm.ZS_WAIT for z in k.zones.values()))
        self.assertTrue(k.link.drive_lock())                             # kartlar görünene kadar sürüş kilitli
        k.ilerle(1.0)
        for zl, z in k.zones.items():
            self.assertEqual(z.state, bm.ZS_RUN, zl)
            self.assertTrue(z.paired)
            self.assertEqual(z.session, k.link.session)
            self.assertTrue(k.link.z[zl]["online"] and k.link.z[zl]["paired"])
            self.assertEqual(k.link.z[zl]["fw"], "0.6.0")
            self.assertEqual(k.link.z[zl]["caps"]["px"], {"F": 70, "M": 128, "R": 90}[zl])
        self.assertEqual(k.link.drive_lock(), [])
        self.assertTrue(k.link.drive_enabled())
        self.assertEqual(kodlar(k), set())
        s = k.link.summary()
        self.assertEqual([z["online"] for z in s["zones"]], [True, True, True])
        self.assertEqual([z["name"] for z in s["zones"]], ["Ön", "Orta", "Arka"])

    def test_pi_yeniden_baslarsa_yeniden_eslesir(self):
        k = Kurulum()
        k.ilerle(1.0)
        eski = k.link.session
        yeni = bm.ZoneLink(k.cfg, k.show.lens, bus=k.bus, clock=k.saat, thread=False)
        yeni.session = eski % 255 + 1
        k.link = yeni
        k.ilerle(1.0)
        for z in k.zones.values():
            self.assertEqual(z.session, yeni.session)
            self.assertEqual(z.state, bm.ZS_RUN)
        self.assertTrue(all(z["paired"] and z["caps"] for z in yeni.z.values()))

    def test_surum_uyusmazligi(self):
        k = Kurulum()
        eski = bm.CAN_PROTO
        k.zones["R"].on_frame = lambda cid, data, now, z=k.zones["R"], f=bm.SimZone.on_frame: f(z, cid, data, now)
        asil_tick = bm.SimZone.tick

        def eski_surum_tick(now, z=k.zones["R"]):                        # arka kart eski protokolle konuşuyor
            asil_tick(z, now)
            z.tx = [(cid, bytes([eski[0] + 1]) + d[1:]) if cid == bm.ID_HELLO + 3 else (cid, d) for cid, d in z.tx]
        k.zones["R"].tick = eski_surum_tick
        k.ilerle(1.5)
        self.assertEqual(k.link.z["R"]["reject"], "version")
        self.assertFalse(k.zones["R"].paired)
        self.assertEqual(k.zones["R"].state, bm.ZS_WAIT)
        self.assertIn("U-035", kodlar(k))
        self.assertTrue(any("uyumsuz" in s for s in k.link.drive_lock()))
        self.assertEqual(k.zones["F"].state, bm.ZS_RUN)                  # diğer kartlar etkilenmez

    def test_harita_uyusmazligi_kare_gondermez(self):
        k = Kurulum()
        baska = list(bm.CAN_SEGMENTS)
        baska[-1] = ("R", 2, 0, 182, 20, False, "fin")                   # karttaki tablo farklı: sağ yüzgeç düz beslenmiş
        k.zones["R"].map = bm.ZoneMap(baska)
        k.ilerle(1.0)
        self.assertEqual(k.link.z["R"]["reject"], "map")
        self.assertIn("U-036", kodlar(k))
        k.bus.keep = True
        k.link.show(bytes([50, 50, 50]) * 288)
        k.ilerle(0.3)
        self.assertFalse(any(cid in (bm.ID_LED_BEGIN + 3, bm.ID_LED_DATA + 3) for cid, _ in k.bus.sent))
        self.assertEqual(k.zones["R"].shown, bytes(270))
        self.assertEqual(k.zones["F"].shown, bytes([50, 50, 50]) * 70)   # uyumlu kartlar çalışır


class GuvenliDurum(unittest.TestCase):
    def test_pi_susunca_bolgeler_guvenli_duruma_gecer(self):
        k = Kurulum()
        k.ilerle(1.0)
        k.link.show(bytes([200, 0, 0]) * 288)
        k.link.servo("fin", 0.8)
        k.link.servo("airbrake", 1.0)
        k.link.servo("shield", 1.0)
        k.ilerle(1.0)
        arka, on, orta = k.zones["R"], k.zones["F"], k.zones["M"]
        self.assertEqual(arka.servo[0]["pos"], 1000)                     # SRV0 hava freni
        self.assertEqual(arka.servo[1]["pos"], 800)                      # SRV1, SRV2 yüzgeçler
        self.assertEqual(arka.servo[2]["pos"], 800)
        self.assertEqual(on.servo[0]["pos"], 1000)
        self.assertTrue(orta.drive_en)
        k.pi_sus(0.55)                                                   # 600 ms dolmadan değişmez
        self.assertTrue(all(z.state == bm.ZS_RUN for z in k.zones.values()))
        k.pi_sus(0.15)
        for zl, z in k.zones.items():
            self.assertEqual(z.state, bm.ZS_SAFE, zl)
            self.assertEqual(z.led_mode, "safe")                         # park / uyarı deseni (pikselleri: bolge/src/efekt.h)
            self.assertIn("U-022", z.dtc)
            self.assertTrue(z.dtc["U-022"][1])
        self.assertFalse(orta.drive_en)                                  # servo kartının çıkışları kapanır: ESC sinyalsiz kalır
        k.pi_sus(1.5)
        self.assertEqual([s["pos"] for s in arka.servo.values()], [0, 0, 0, 0])   # yüzgeçler park, hava freni kapalı; şarj kapağı yerinde
        self.assertEqual(on.servo[0]["pos"], 0)                          # kalkan yukarıda: kamera açık
        # Pi döner: aynı oturum, kartlar RUN'a geçer, anahtar kare ister, görüntü yenilenir
        k.ilerle(0.5)
        for z in k.zones.values():
            self.assertEqual(z.state, bm.ZS_RUN)
            self.assertFalse(z.dtc["U-022"][1])
        self.assertEqual(k.bolge_kare(), bytes([200, 0, 0]) * 288)
        self.assertTrue(orta.drive_en)
        self.assertEqual(arka.servo[0]["target"], 1000)                  # hedefler yeniden gönderildi

    def test_guvenli_durumda_komut_uygulanmaz(self):
        k = Kurulum()
        k.ilerle(1.0)
        k.pi_sus(1.0)
        arka = k.zones["R"]
        self.assertEqual(arka.state, bm.ZS_SAFE)
        k.bus.send(bm.ID_SERVO_CMD + 3, bytes([0, 0xE8, 0x03, 0]))       # kalp atışı olmadan gelen tek komut
        k.bus.send(bm.ID_LED_BEGIN + 3, bytes([9, 1, 0, 0, 0, 0xFF, 0xFF]))
        k.bus.send(bm.ID_LED_SYNC, bytes([9]))
        k.pi_sus(0.2)
        self.assertEqual(arka.servo[0]["target"], 0)
        self.assertEqual(arka.shown_no, 0)

    def test_bayat_servo_komutu_atilir(self):
        k = Kurulum()
        k.ilerle(1.0)
        arka = k.zones["R"]
        eski = (int((k.saat.t - k.link.t0) * 1000) - 800) & 0xFFFF       # 800 ms önce damgalanmış
        k.bus.send(bm.ID_SERVO_CMD + 3, bytes([0, 0xE8, 0x03, 0]) + eski.to_bytes(2, "little"))
        k.ilerle(0.1)
        self.assertEqual(arka.stale, 1)
        self.assertEqual(arka.servo[0]["target"], 0)

    def test_bir_kart_susarsa_pi_gorur(self):
        k = Kurulum()
        k.ilerle(1.0)
        susan = k.zones["R"]
        k.bus.zones.remove(susan)                                        # arka kartın kablosu çıktı
        k.ilerle(0.7)
        self.assertTrue(k.link.z["R"]["online"])                         # son kalp atışından beri 1 sn dolmadı
        k.ilerle(0.6)
        self.assertFalse(k.link.z["R"]["online"])
        self.assertIn("U-033", kodlar(k))
        self.assertEqual(k.link.dtc_list()[0]["sev"], "K")
        self.assertTrue(any("arka bölge kartı yok" in s for s in k.link.drive_lock()))
        s = k.link.summary()
        self.assertEqual([z["online"] for z in s["zones"]], [True, True, False])
        # öbür kartlara kare gitmeye devam eder
        k.link.show(bytes([7, 7, 7]) * 288)
        k.ilerle(0.2)
        self.assertEqual(k.zones["F"].shown, bytes([7, 7, 7]) * 70)
        # kart geri gelir: yeniden eşleşir, kilit kalkar
        k.bus.zones.append(susan)
        k.ilerle(1.5)
        self.assertTrue(k.link.z["R"]["online"] and k.link.z["R"]["paired"])
        self.assertEqual(k.link.drive_lock(), [])
        self.assertNotIn("U-033", kodlar(k))
        self.assertEqual(susan.shown, bytes([7, 7, 7]) * 90)

    def test_cevrimdisi_kart_kilidi_kapatilabilir(self):
        k = Kurulum(offline_locks_drive=False)
        k.ilerle(1.0)
        k.bus.zones.remove(k.zones["F"])
        k.ilerle(1.5)
        self.assertIn("U-031", kodlar(k))
        self.assertEqual(k.link.drive_lock(), [])

    def test_duzgun_kapanis_karartir(self):
        k = Kurulum()
        k.ilerle(1.0)
        k.link.show(bytes([100, 100, 100]) * 288)
        k.ilerle(0.3)
        k.link.close()
        k.pi_sus(2.0)
        for z in k.zones.values():
            self.assertEqual(z.state, bm.ZS_BLACKOUT)                    # güvenli desene geçmez, sönük bekler
            self.assertEqual(z.shown, bytes(3 * z.n))                    # son gönderilen kare: tam siyah (0,5 sn'de söndü)
            self.assertFalse(z.dtc.get("U-022", [0, False])[1])          # düzgün kapanış arıza değil
        self.assertFalse(k.zones["M"].drive_en)

    def test_acil_durdurma(self):
        k = Kurulum()
        k.ilerle(1.0)
        k.zones["F"]._send(bm.ID_ESTOP, bytes([1, 0]))                   # ön karttan acil durdurma
        k.ilerle(0.3)
        self.assertTrue(k.link.estop)
        for z in k.zones.values():
            self.assertEqual(z.state, bm.ZS_ESTOP)
        self.assertFalse(k.zones["M"].drive_en)
        self.assertIn("acil durdurma", k.link.drive_lock())
        self.assertTrue(any(e["input"] == "estop" for e in k.link.pop_events()))
        k.link.clear_estop()
        k.ilerle(0.3)
        self.assertTrue(all(z.state == bm.ZS_RUN for z in k.zones.values()))
        self.assertEqual(k.link.drive_lock(), [])
        # Pi'den acil durdurma
        k.link.emergency_stop(2)
        k.ilerle(0.2)
        self.assertTrue(all(z.state == bm.ZS_ESTOP for z in k.zones.values()))

    def test_can_acilamazsa_zarifce_kapanir(self):
        _, cfg = (k := Kurulum()).bm, k.cfg
        cfg["can"].update(interface="socketcan", channel="yok0")
        link = bm.ZoneLink(cfg, k.show.lens, thread=False)               # Mac'te SocketCAN yok; Pi'de arayüz yoksa aynı yol
        self.assertIsNotNone(link.error)
        link.show(bytes(864))
        link.step(1.0)                                                   # çökmez
        link.servo("fin", 1.0)
        s = link.summary()
        self.assertFalse(s["ok"])
        self.assertEqual([d["code"] for d in s["dtc"]], ["U-037"])
        self.assertTrue(link.drive_lock())
        link.close()


class TelemetriVeKodlar(unittest.TestCase):
    def test_sicaklik_fan(self):
        k = Kurulum()
        k.ilerle(2.5)
        s = k.link.summary()
        on, orta, arka = s["zones"]
        self.assertEqual((on["temp"], orta["temp"], arka["temp"]), (36.0, 48.0, 39.0))
        self.assertEqual((on.get("air"), orta["air"], arka["air"]), (None, 27.0, 31.0))   # giriş havası orta kartta (2. tur), çıkış arkada
        self.assertEqual(on["fan"], 0)
        self.assertGreater(orta["fan"], 30)
        self.assertEqual((len(on["rpm"]), len(orta["rpm"]), len(arka["rpm"])), (0, 1, 1))   # ön kartta fan yok
        self.assertFalse(orta["fan_fault"])
        self.assertIsNone(s["charge"])                                   # şarj pinleri tanımlı değil: durum bilinmiyor, kilit yok
        self.assertEqual(s["led_ceiling"], 100)
        self.assertEqual(s["dtc"], [])
        self.assertLess(s["load"], 5)                                    # boşta veri yolu yükü: kalp atışı + telemetri

    def test_asiri_isinma_kilitler(self):
        k = Kurulum()
        k.ilerle(1.0)
        k.zones["M"].temp = 63.0
        k.ilerle(1.5)
        self.assertIn("P-062", kodlar(k))
        self.assertEqual(k.link.drive_lock(), [])                        # uyarı: sürüş serbest
        k.zones["M"].temp = 78.0
        k.ilerle(1.5)
        self.assertIn("P-065", kodlar(k))
        self.assertNotIn("P-062", kodlar(k))
        self.assertTrue(any("çok sıcak" in s for s in k.link.drive_lock()))
        d = [d for d in k.link.dtc_list() if d["code"] == "P-065"][0]
        self.assertEqual((d["sev"], d["zone"]), ("K", "M"))
        k.zones["M"].temp = 50.0
        k.ilerle(1.5)
        self.assertEqual(kodlar(k), set())
        self.assertEqual(k.link.drive_lock(), [])

    def test_sarjda_surus_kilidi(self):
        """Fişin "takılı" pimi şaside, Pi GPIO'sundan okunur; evre INA226'dan. Kablo takılıyken sürüş kilitli."""
        k = Kurulum()
        k.ilerle(1.0)
        self.assertIsNone(k.link.charge())
        k.link.charge_sense.sim = {"present": False}
        ch = k.link.summary()["charge"]
        self.assertEqual((ch["state"], ch["text"], ch["plugged"]), ("none", "takılı değil", False))
        self.assertEqual(k.link.drive_lock(), [])
        k.link.charge_sense.sim = {"present": True}
        k.link.feed_power(11.6, -2.0)                                    # şarj akımı ana hat şöntünde eksi okunur
        s = k.link.summary()
        self.assertEqual(s["charge"]["text"], "şarj oluyor · sabit akım")
        self.assertEqual(s["lock"], ["şarj kablosu takılı"])
        self.assertEqual([(d["code"], d["sev"]) for d in s["dtc"]], [("P-071", "B")])
        k.link.feed_power(12.58, -0.04)
        k.ilerle(2.5)                                                    # durum 2 sn sürünce geçerli
        self.assertEqual(k.link.summary()["charge"]["text"], "doldu")
        self.assertTrue(k.link.drive_lock())                             # kablo takılıyken dolu olsa da kilitli
        k.link.charge_sense.sim = {"present": False}
        self.assertEqual(k.link.drive_lock(), [])
        self.assertNotIn("P-071", kodlar(k))

    def test_sarj_pini_okunamazsa_zarifce(self):
        k = Kurulum()
        k.cfg["can"]["charge"] = {"present_pin": 22, "active_low": True}
        cs = bm.ChargeSense(k.cfg["can"])                                # bu makinede lgpio / gpiochip yok
        self.assertIsNotNone(cs.error)
        self.assertIsNone(cs.read())
        cs.close()

    def test_cikis_havasi_sicaksa_led_kisilir(self):
        """Arka karttaki çıkış havası 45 °C'yi geçince parlaklık tavanı her 1 °C için %10 iner, en az %40."""
        k = Kurulum()
        k.ilerle(1.5)
        kare = bytes([200, 100, 50]) * 288
        k.link.show(kare)
        k.ilerle(0.3)
        self.assertEqual(k.bolge_kare(), kare)
        k.zones["R"].air = 48.0
        k.ilerle(1.5)
        self.assertEqual(k.link.led_ceiling(), 0.7)
        self.assertEqual(k.bolge_kare(), bytes([140, 70, 35]) * 288)
        self.assertIn("P-072", kodlar(k))
        self.assertEqual(k.link.summary()["led_ceiling"], 70)
        k.zones["R"].air = 60.0
        k.ilerle(1.5)
        self.assertEqual(k.link.led_ceiling(), 0.4)
        k.zones["R"].air = 40.0
        k.ilerle(1.5)
        self.assertEqual(k.bolge_kare(), kare)
        self.assertNotIn("P-072", kodlar(k))

    def test_fan_durmasi_ve_pi_sicakken_tam_guc(self):
        k = Kurulum()
        k.ilerle(1.5)
        k.zones["M"].stalled = 1                                         # emiş fanı (orta kart) dönmüyor
        k.ilerle(1.5)
        self.assertIn("P-068", kodlar(k))
        orta = k.link.summary()["zones"][1]
        self.assertTrue(orta["fan_fault"])
        self.assertEqual(orta["rpm"], [0])
        k.zones["M"].stalled = 0
        k.link.fan_boost = True                                          # Pi > 70 °C
        k.ilerle(1.5)
        self.assertTrue(all(z.fan == 255 for z in k.zones.values() if z.fans))
        self.assertEqual(k.zones["F"].fan, 0)                            # ön kartta fan yok
        k.link.fan_boost = False
        k.ilerle(4.0)                                                    # komut 3 sn ömürlü
        self.assertEqual(k.zones["R"].fan, 0)

    def test_kaput_acik_ve_kod_silme(self):
        k = Kurulum()
        k.ilerle(1.0)
        k.zones["F"].set_input("nose_hood", True)
        k.zones["M"].set_input("deck", True)
        k.ilerle(1.2)
        self.assertEqual(kodlar(k), {"B-062", "B-061"})
        self.assertEqual([s for s in k.link.drive_lock()], ["burun kaputu açık (ön)"])   # güverte yalnız uyarı
        k.zones["M"].set_input("deck", False)
        k.ilerle(1.2)
        self.assertEqual(kodlar(k), {"B-062"})
        self.assertIn("B-061", k.zones["M"].dtc)                         # kartta kayıtlı duruyor
        self.assertEqual([(q["code"], q["zone"]) for q in k.link.summary()["dtc_past"]], [("B-061", "M")])   # panelde "Geçmiş"
        k.link.clear_dtcs()
        self.assertEqual(k.link.summary()["dtc_past"], [])
        k.ilerle(1.2)
        self.assertNotIn("B-061", k.zones["M"].dtc)                      # kayıtlı silindi
        self.assertEqual(kodlar(k), {"B-062"})                           # nedeni süren kod silinmez

    def test_ekran_satirlari(self):
        k = Kurulum()
        k.ilerle(1.0)
        satirlar = ["11,4 V  %78", "SÜRÜŞ KİLİTLİ", "ŞARJ KABLOSU TAKILI (ARKA) UZUN SATIR", "U-033 Arka bölge kartı yanıt vermiyor"]
        k.link.display(satirlar)
        k.ilerle(0.3)
        on = k.zones["F"].lines
        self.assertEqual(on[0], "11,4 V  %78")
        self.assertEqual(on[1], "SÜRÜŞ KİLİTLİ")
        for i in (2, 3):
            self.assertLessEqual(len(on[i].encode("utf-8")), 28)
            self.assertTrue(satirlar[i].startswith(on[i]))               # 28 bayta kesilir, yarım harf kalmaz
        k.link.display(["12,0 V  %91", "", "", "KOD YOK"])
        k.ilerle(0.3)
        self.assertEqual((on[0], on[1], on[3]), ("12,0 V  %91", "", "KOD YOK"))


class PilotBaglantisi(unittest.TestCase):
    """Pilot (sürüş mantığı) bölge kartlarından gelen kilidi ve olayları uyguluyor mu?"""

    def kur(self):
        k = Kurulum()
        b = k.bm
        pilot = b.Pilot(k.cfg, b.SimDrive(), k.link, b.ParkArray(k.cfg, link=k.link, sim=True), b.Battery(None, k.cfg, True),
                        b.Turbine(k.cfg, enabled=False))
        pilot.armed_at = 0.0
        pilot.assist = False
        return k, pilot

    def adim(self, k, pilot, sn):
        k.ilerle(sn, her_adim=lambda t: pilot.update_zones(t))

    def test_kilit_gazi_keser(self):
        k, pilot = self.kur()
        self.adim(k, pilot, 0.2)
        pilot.command("ws", 1.0, 0.3, False)
        self.assertEqual(pilot.out_t, 0.0)                               # kartlar eşleşmeden gaz yok
        self.adim(k, pilot, 1.0)
        pilot.armed_at = 0.0                                             # sürüş izni açılınca ESC yeniden beklemişti
        pilot.command("ws", 0.0, 0.0, False)                             # engel kalktı: önce gaz bırakılır
        pilot.command("ws", 1.0, 0.3, False)
        self.assertGreater(pilot.out_t, 0.1)
        k.link.charge_sense.sim = {"present": True}                       # şarj kablosu takıldı
        self.adim(k, pilot, 0.1)
        pilot.command("ws", 1.0, 0.3, False)
        self.assertEqual(pilot.out_t, 0.0)
        self.assertNotEqual(pilot.out_s, 0.0)                            # direksiyon serbest
        self.assertTrue(pilot.telemetry()["zones"]["lock"])
        k.link.charge_sense.sim = {"present": False}
        self.adim(k, pilot, 0.1)
        pilot.command("ws", 1.0, 0.0, False)
        self.assertEqual(pilot.out_t, 0.0)                               # basılı kalmış gazla fırlamaz
        pilot.command("ws", 0.0, 0.0, False)                             # engel kalktı: önce gaz bırakılır
        pilot.command("ws", 1.0, 0.0, False)
        self.assertGreater(pilot.out_t, 0.1)

    def test_surus_izni_acilinca_esc_yeniden_bekler(self):
        k, pilot = self.kur()
        self.adim(k, pilot, 1.0)
        self.assertGreater(pilot.armed_at, k.saat.t + 1.0)               # OE yeni açıldı: ESC 2 sn nötrde bekler

    def test_servis_modu_ve_ana_anahtar(self):
        k, pilot = self.kur()
        self.adim(k, pilot, 1.0)
        pilot.armed_at = 0.0
        pilot.toggle("service")                                          # panelden
        self.adim(k, pilot, 0.3)
        self.assertTrue(all(z.state == bm.ZS_SERVICE for z in k.zones.values()))
        self.assertTrue(k.zones["M"].drive_en)                           # direksiyon ve eklentiler serbest
        pilot.command("ws", 1.0, 0.0, False)
        self.assertEqual(pilot.out_t, 0.0)                               # servis modunda gaz gitmez
        self.assertTrue(pilot.telemetry()["service"])
        pilot.toggle("service")
        self.adim(k, pilot, 0.3)
        self.assertTrue(all(z.state == bm.ZS_RUN for z in k.zones.values()))
        k.zones["F"].press("master", long=False)                         # kısa basış kilitlemez: Başlat / Durdur
        self.adim(k, pilot, 0.3)
        self.assertFalse(pilot.locked)
        self.assertEqual(pilot.power.state, "shut")
        pilot.power_press()                                              # panelden yeniden başlat, açılışı atla
        pilot.power_press()
        self.assertEqual(pilot.power.state, "on")
        k.zones["F"].press("master", long=True)                          # 2 sn basılı: araç kilitlenir
        self.adim(k, pilot, 0.3)
        self.assertTrue(pilot.locked)
        k.zones["F"].press("master", long=True)                          # düğme kilidi açmaz
        self.adim(k, pilot, 0.3)
        self.assertTrue(pilot.locked)

    def test_eklenti_servolari_ve_ekran(self):
        k, pilot = self.kur()
        self.adim(k, pilot, 1.0)
        pilot.v = 4.0                                                    # v_full 8 m/sn'nin yarısı
        pilot.out_t = 0.5
        self.adim(k, pilot, 0.7)
        arka, on = k.zones["R"], k.zones["F"]
        self.assertEqual(arka.servo[1]["target"], 500)                   # yüzgeçler
        self.assertEqual(arka.servo[2]["target"], 500)
        self.assertEqual(arka.servo[0]["target"], 0)                     # hava freni
        self.assertEqual(on.servo[0]["target"], 0)
        pilot.out_t = 0.0                                                # gaz bırakıldı: hava freni açılmaz (yalnız sert frende)
        self.adim(k, pilot, 0.3)
        self.assertEqual(arka.servo[0]["target"], 0)
        pilot.inp["t"] = -0.8                                            # 3 m/sn üstünde sert fren: açılır
        self.adim(k, pilot, 0.3)
        self.assertEqual(arka.servo[0]["target"], 1000)
        pilot.inp["t"] = 0.0
        pilot.v = 0.0
        pilot.locked = True                                              # kilitli: kalkan iner, fren kapanır
        self.adim(k, pilot, 0.7)
        self.assertEqual(arka.servo[0]["target"], 0)
        self.assertEqual(on.servo[0]["target"], 1000)
        self.assertEqual(on.lines[1], "KİLİTLİ")
        self.assertEqual(on.lines[3], "KOD YOK")
        self.assertIn("V", on.lines[0])


if __name__ == "__main__":
    unittest.main()
