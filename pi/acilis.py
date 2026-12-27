# -*- coding: utf-8 -*-
"""Zifyr açılış kontrolü: START'tan önce eldeki ölçümlere bakar, tek satır sonuç verir. Belge: bakim.md.

Hiçbir çıkışı sürmez: motor dönmez, direksiyon oynamaz. Sürüşü yalnız var olan kilitler engeller ("engel"); buradaki öbür
bulgular "uyari"dır. Ölçülemeyen şey "olculmez" yazılır ve sonucu ne iyi ne kötü sayar.

Madde durumları: tamam | bekliyor (ölçüm daha gelmedi) | bilgi | olculmez | uyari | engel"""
SURE_SN = 3.0                            # ölçümlerin oturması için en çok bu kadar beklenir
KART = {"F": ("Ön kart", "X1 fişine bak"), "M": ("Ana kart", "USB kablosuna bak"), "R": ("Arka kart", "X2 fişine bak")}
SERI_KART = {"beyin": ("Beyin kartı", "Karta güç geldiğine bak"), "serit": ("Ana kart", "K_BEYIN kablosuna bak")}      # can.hat uart: USB kablosu yok
YON = {"ön": "F", "orta": "M", "arka": "R"}
# Bu kodları başka maddeler zaten söylüyor (kartlar, park sensörleri, pil, şarj fişi)
KAPSANAN = {"U-031", "U-032", "U-033", "U-035", "U-036", "U-037", "P-010", "P-011", "P-071", "C-010"} | {f"C-0{n}" for n in range(61, 73)}
NE = {"şarj kablosu takılı": "Fişi çek", "acil durdurma": "Tanılama, Arızalar’dan kaldır", "kaput": "Kaputu kapat", "çok sıcak": "Soğumasını bekle",
      "uyumsuz": "Kart yazılımını güncelle"}


def _tr(n, k=1):
    return f"{n:.{k}f}".replace(".", ",")


class Acilis:
    def __init__(self, pilot, kullanim, kameralar, kumanda_acik=True, sim=False, donanim_yok=False, hucre_fark_v=0.15):
        """kameralar: [(ad, nesne ya da None, "var" | "kapali")] (kapali: sunucu kamerasız başlatıldı)"""
        self.p, self.k, self.kam, self.kumanda_acik = pilot, kullanim, kameralar, kumanda_acik
        self.sim, self.donanim_yok, self.fark = sim, donanim_yok, hucre_fark_v
        self.t0, self._guc, self._kare = None, pilot.power.state, {}
        self.liste, self.sonuc, self._at = [], {"durum": "bakiliyor", "yazi": "Kontrol ediliyor", "ne": "", "diger": 0, "sim": sim}, None

    def tik(self, now):
        g = self.p.power.state
        if self.t0 is None or (self._guc in ("off", "shut") and g not in ("off", "shut")):    # sunucu açıldı ya da START: baştan bak
            self.t0, self._at = now, None
        self._guc = g
        if self._at is not None and now - self._at < 0.5:
            return
        self._at = now
        self.liste = self._bak(now)
        self.sonuc = self._sonuc(now)

    def _sonuc(self, now):
        engel, uyari = ([x for x in self.liste if x["durum"] == d] for d in ("engel", "uyari"))
        bekliyor = any(x["durum"] == "bekliyor" for x in self.liste)
        if bekliyor and not (engel or uyari) or (engel or uyari) and now - self.t0 < SURE_SN:
            return {"durum": "bakiliyor", "yazi": "Kontrol ediliyor", "ne": "", "diger": 0, "sim": self.sim}
        if engel or uyari:
            x = (engel + uyari)[0]
            return {"durum": "engel" if engel else "uyari", "yazi": f"{x['ad']}: {x['de']}", "ne": x["ne"], "diger": len(engel) + len(uyari) - 1, "sim": self.sim}
        return {"durum": "hazir", "yazi": "Hazır", "ne": "", "diger": 0, "sim": self.sim}

    # ---- maddeler ----
    def _bak(self, now):
        p, cfg, out = self.p, self.p.cfg, []
        erken = now - self.t0 < SURE_SN

        def ekle(ad, durum, de, ne=""):
            out.append({"ad": ad, "durum": durum, "de": de, "ne": ne})
            return out[-1]

        if self.donanim_yok:
            ekle("Donanım", "engel", "açılamadı, araç kilitli", "Kabloları ve günlüğü kontrol et")
        z, hold = p.zones, list(p.zone_hold)
        s = z.summary() if z else None
        don, surus = cfg["donanim"], cfg["drive"] != "yok"    # takılı olmayan parça listede hiç yer almaz
        if surus:
            self._kartlar(ekle, z, s, hold, erken, don["kartlar"])
        if don["pil_olcumu"]:
            self._pil(ekle, p.battery, cfg, erken)
        elif surus:
            ekle("Pil", "olculmez", "bu araçta ölçülmez", "Doluluğunu kendin takip et")
        if cfg["drive"] == "car":
            kod = s and any(k["code"] == "C-010" for k in s["dtc"])
            ekle("Direksiyon", "uyari" if kod else "olculmez", "servo yanıt vermiyor" if kod else "konumu ölçülmez",
                 "Servo fişine bak" if kod else "Denemek için Bakım ekranını kullan")
        self._sensorler(ekle, p, hold, erken)
        for ad, kam, var_ in self.kam:
            self._kamera(ekle, ad, kam, var_, now, erken)
        kol = getattr(p, "kol", None)
        if not surus:
            ekle("Sürüş", "olculmez", "bu araçta sürüş yok", "Aracı kendi kumandasıyla sür")
            return out
        ekle("Kumanda", "tamam" if kol else "bilgi" if self.kumanda_acik else "olculmez", "bağlı" if kol else "kol bağlı değil" if self.kumanda_acik else "kapalı başlatıldı",
             "" if kol else "Telefonla sürebilirsin")
        kodlar = [k for k in s["dtc"] if k["code"] not in KAPSANAN and k["sev"] in "KU"] if s else []
        if s is None:
            ekle("Hata kodları", "olculmez", "kartlar kullanılmıyor")
        elif kodlar:
            fazla = f" ve {len(kodlar) - 1} kod daha" if len(kodlar) > 1 else ""
            ekle("Hata kodu", "uyari", f"{kodlar[0]['code']} {kodlar[0]['text']}{fazla}", "Tanılama, Arızalar’a bak")
        else:
            ekle("Hata kodları", "tamam", "etkin kod yok")
        self._izin(ekle, p, z, hold, now)
        if cfg["kimlik"]["sinif"] == "tam":
            ekle("Kapaklar", "olculmez", "açık olduğu algılanmaz", "Hepsinin kapalı olduğuna gözle bak")
        return out

    def _kartlar(self, ekle, z, s, hold, erken, takili):
        if z is None:
            ekle("Bölge kartları", "olculmez", "kullanılmıyor", "Araç profilinde leds.transport \"can\" değil")
            return
        if s["error"]:
            for h in list(hold):
                if "CAN" in h:
                    hold.remove(h)
            if s.get("hat") == "uart":
                ekle(SERI_KART[s.get("tur")][0], "bekliyor" if erken else "engel", "yanıt yok", "Tanılama’da nedenine bak")
                return
            ekle("CAN hattı", "bekliyor" if erken else "engel", "kesik", "Ana kartın USB kablosuna bak" if s["kopru"] else "CAN arayüzünü kontrol et")
            return
        acik = 0
        for k in s["zones"]:
            if k["id"] not in takili:
                continue
            ad, ne = SERI_KART[s.get("tur")] if k["id"] == "M" and s.get("hat") == "uart" else KART[k["id"]]
            kilit = [h for h in hold if h.endswith("bölge kartı yok") and YON.get(h.split()[0]) == k["id"]]
            for h in kilit:
                hold.remove(h)
            if not k["online"]:
                ekle(ad, "bekliyor" if erken else "engel" if kilit else "uyari", "yanıt vermiyor", ne)
            elif k["state"] in ("hazır", "servis"):
                acik += 1
                ekle(ad, "tamam", "hazır")
            else:
                ekle(ad, "bekliyor" if erken else "uyari", k["state"] or "durumu bilinmiyor", "Tanılama’ya bak")
        ekle("CAN hattı", "tamam" if acik else "bekliyor" if erken else "uyari", f"{acik}/{len(takili)} kart, %{s['load']} dolu" if acik else "kart duyulmuyor", "" if acik else "Kart fişlerine bak")

    def _pil(self, ekle, b, cfg, erken):
        if b.v is None:
            ekle("Pil", "bekliyor" if erken else "uyari", "gerilim ölçülmüyor", "Güç kartının kablosuna bak")
            return
        de = f"{_tr(b.v)} V, %{b.pct}"
        fark = max(b.cells) - min(b.cells) if b.cells else 0
        if b.state == "cutoff":
            ekle("Pil", "uyari", f"kritik ({de}), güç sınırlı", "Şarj et")
        elif b.state == "low":
            ekle("Pil", "uyari", f"zayıf ({de})", "Şarj et")
        elif fark > self.fark:
            ekle("Pil", "uyari", f"hücre farkı {round(fark * 1000)} mV", "Dengeli şarj et")
        else:
            ekle("Pil", "tamam", de)

    def _sensorler(self, ekle, p, hold, erken):
        kilit = [h for h in hold if h.startswith("park sensörü verisi yok")]
        for h in kilit:
            hold.remove(h)
        u, don = list(p.sonar.units.values()), p.cfg["donanim"]
        if not u:
            pass
        elif not p.sonar.available:
            ekle("Park sensörleri", "uyari", "ölçüm yok, asistan kapalı", "Kendin frenle; kart bağlantısına bak")
        elif p.sonar.link is None:
            ekle("Park sensörleri", "tamam", "benzetim")
        else:
            kotu = [x["id"] for x in u if x["st"] in p.sonar.UNKNOWN]
            if kotu:
                ad = ", ".join(kotu[:3]) + (f" ve {len(kotu) - 3} sensör" if len(kotu) > 3 else "")
                ekle("Park sensörleri", "bekliyor" if erken else "engel" if kilit else "uyari", f"{ad} ölçmüyor", "Panel fişlerine bak")
            else:
                ekle("Park sensörleri", "tamam", f"{len(u)}/{len(u)} ölçüyor")
        n = p.esp.d if p.esp is not None and p.esp.fresh else {}
        egim = isinstance(n.get("pitch"), (int, float))
        if don["imu"]:
            ekle("Eğim sensörü", "tamam" if egim else "bekliyor" if erken else "uyari", "ölçüyor" if egim else "veri yok", "" if egim else "Ana kart kablosuna bak")
        t = self.k.teker()
        if don["teker_hizi"]:
            ekle("Teker sensörü", *{"olcuyor": ("tamam", "darbe geliyor"), "bekliyor": ("olculmez", "araç dururken ölçülmez", "Yürüyünce sınanır"),
                                    "supheli": ("uyari", "gaz var, darbe yok", "Orta diferansiyeldeki sensöre bak"),
                                    "yok": ("bekliyor" if erken else "uyari", "veri yok, hız tahmini", "Teker sensörünün fişine bak")}[t])
        if don["gps"]:
            ekle("GPS", "bilgi", "konum var" if n.get("fix") else "aranıyor" if "fix" in n or "sats" in n else "veri yok", "Sürmek için gerekmez")

    def _kamera(self, ekle, ad, kam, var_, now, erken):
        if var_ == "kapali":
            ekle(ad, "olculmez", "kapalı başlatıldı")
            return
        kare = getattr(kam, "frame", None)
        if kam is None or kare is None:
            ekle(ad, "bekliyor" if erken else "uyari", "görüntü yok", "Kablosuna bak")
            return
        eski = self._kare.get(ad)
        if eski is None or eski[0] is not kare:
            self._kare[ad] = eski = (kare, now)
        donuk = now - eski[1] > 3
        ekle(ad, "uyari" if donuk else "tamam", "görüntü donuk" if donuk else "görüntü geliyor", "Kablosuna bak" if donuk else "")

    def _izin(self, ekle, p, z, hold, now):
        ad = "Sürüş izni"
        if hold:                                             # var olan kilitlerden kalanlar (şarj fişi, acil durdurma, kaput, sıcaklık…)
            ne = next((v for k, v in NE.items() if k in hold[0]), "Tanılama, Arızalar’a bak")
            ekle(ad, "engel", ", ".join(hold).replace("(orta)", "(ana kart)"), ne)
        elif p.service:
            ekle(ad, "engel", "bakım modu açık, gaz kapalı", "Bakım ekranından bitir")
        elif not p.power.drive_ok:
            ekle(ad, "bilgi", "START bekliyor")
        elif p.locked:
            ekle(ad, "bilgi", "motor durduruldu, START açar")
        elif now < p.armed_at:
            ekle(ad, "bekliyor", "motor sürücüsü hazırlanıyor")
        elif z is not None and p.cfg["drive"] == "car" and not z.drive_enabled():
            ekle(ad, "bekliyor" if now < p.armed_at + 3 else "uyari", "sürüş çıkışı açılmadı", "Ana kartı yeniden başlat")
        elif not p.hazir(now):                               # kart ESC açıldıktan sonraki nötr beklemesinde
            ekle(ad, "bekliyor", "motor sürücüsü hazırlanıyor")
        else:
            ekle(ad, "tamam", "açık")
