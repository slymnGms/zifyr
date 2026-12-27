# -*- coding: utf-8 -*-
"""Hız sabitleme (surus-konforu.md § 1). Tuşa basıldığı andaki teker hızını korur.

Kurallar:
  * Yalnız gaz verir, hiç frenlemez: çıkışı 0 ile o an geçerli güç sınırı arasındadır. Asistan ve park sensörleri
    bu çıkıştan SONRA uygulanır (Pilot.apply), yani her zaman üstündür.
  * Bırakma koşulları her çevrimde ve her komutta yeniden sınanır (engel). Bir kez bırakınca kendiliğinden açılmaz.
  * Teker hızı ölçülmüyorsa açılmaz; gazdan tahmin edilen hızla ("model") çalışmaz.
  * mesafe (mesafe_koru.py) açıksa hedef yalnız İNER; asistan gerçekten frenlerse yine bırakır.
  * Sahibi (tuşa basan ekran ya da oyun kolu) yaşam belirtisi vermezse bırakır: öbür açık ekranlar onu ayakta tutamaz."""
import math

DUSUK_EN_AZ = 2.0                   # km/sa: bunun altında teker darbeleri (dönüşte 2) hız ölçmeye yetmez


def ayar_denetle(c):
    if not DUSUK_EN_AZ <= c["en_dusuk_kmsa"] < c["en_yuksek_kmsa"] <= 15.0:
        raise ValueError(f"config.json → konfor.sabit: {DUSUK_EN_AZ} ≤ en_dusuk_kmsa < en_yuksek_kmsa ≤ 15 olmalı")
    for k, alt, ust in (("direksiyon_deg", 1, 15), ("yanal_mps2", 0.5, 5), ("kp", 0, 2), ("ki", 0, 2),
                        ("pay_mps", 0, 1.5), ("artis_s", 0.02, 0.5), ("tazelik_s", 0.1, 0.5)):
        if not alt <= c[k] <= ust:
            raise ValueError(f"config.json → konfor.sabit.{k}: {alt} ile {ust} arasında olmalı")


def hiz_siniri(p, boost=False, asistan=True):
    """İleri giderken o an geçerli en yüksek hız (m/sn) ve onu belirleyen şeyin adı. asistan False: öndeki engel sayılmaz."""
    c, vf = p.cfg, p.cfg["geometry"]["v_full_mps"]
    algisiz = getattr(p, "algisiz", None)                    # araçta algı sensörü yok: tavan düşük
    ad = "ilk deneme kipi" if p.ilk else algisiz or p._garaj_nedeni() or c["modes"][p.mode_i]["name"]
    s = [(p._limit(boost and not p.ilk and not algisiz and not p._garaj_nedeni()) * vf, ad)]
    if p.akim.tavan < 1.0:
        s.append((p.akim.tavan * vf, "güç kartı akımı yüksek"))
    if p.park:
        s.append((c["park"]["forward_limit"] * vf, "park modu"))
    if p.blind:
        s.append((c["modes"][0]["limit"] * vf, "ölçmeyen park sensörü"))
    k = getattr(p, "karakter", None)                         # karakter.py (sürüş karakteri): yalnız okunur
    if k is not None:
        s.append((k.sinir(1.0) * vf, "sürüş karakteri"))
    if (a := getattr(p, "asistan", None)) and a.yasak.kisik:
        s.append((c["modes"][0]["limit"] * vf, "yasak bölge"))
    if asistan and p.assist and p.pa.stage != "off":
        s.append((p.pa.v_safe, "asistan"))
    return min(s, key=lambda x: x[0])


def teker_olculuyor(p, now, tazelik):
    """Teker hızı gerçekten ölçülüyor mu? Benzetimde hız modeli sensörün yerine geçer."""
    e = p.esp
    if e is None:
        return False
    return getattr(e, "teker_var", True) if e.sim else e.wheel_speed() is not None and now - e.t <= tazelik


class HizSabit:
    def __init__(self, c, ws_sure=0.5):
        ayar_denetle(c)
        self.c, self.ws_sure, self.mesafe = c, ws_sure, None      # mesafe: asistan.py takar (mesafe_koru.MesafeKoru)
        self.acik, self.hedef, self.kim = False, None, None
        self.neden = None                                    # son bırakma ya da açılmama nedeni (ekran metni)
        self.nabiz = 0.0
        self.son_t = 0.0                                     # sahibin son gaz komutu
        self.ref_t, self.kalkti = 0.0, False                 # açılırken gazdaki parmak; bir kez kalktı mı
        self.i = self.out = 0.0
        self.t_son = self.t_asim = None
        self.tavan = None                                    # bırakınca parmak hâlâ gazdaysa: gaz sıçramasın

    # ---- koşullar ----
    def engel(self, p, now, s=None):
        """Açılmaya da sürmeye de engel olan ilk neden; yoksa None."""
        pa = p.pa
        if p.locked:
            return "STOP’a basıldı"
        if not p.power.drive_ok:
            return "Araç kapatıldı"
        if p.service:
            return "Bakım modu açık"
        if p.zone_hold:
            return "Sürüş kilitli"
        if now < p.armed_at:
            return "Motor hazırlanıyor"
        if p.battery.state == "cutoff":
            return "Batarya bitti"
        n = p.engel_nedeni(now)                              # Pilot'un öteki gaz engelleri: arıza, ısı, sensörsüz araç…
        if n:
            return n[0].upper() + n[1:]
        if (d := getattr(p, "dusme", None)) and d.kesik[1]:
            return "Önde zemin yok"
        if p.ilk:
            return "İlk deneme kipi açık"
        if p.birak:
            return "Önce gazı bırak"
        if p.akim.kisik:
            return "Güç kartı akımı yüksek"
        k = getattr(p, "koruma", None)
        k = k.kisan() if k else None                         # sıcaklık, soğuk pil, zayıf bağlantı gazı kısıyor
        if k:
            return k[0].upper() + k[1:]
        if getattr(p, "isaret", None) and p.isaret.aktif:
            return "Takip kipi açık"
        if not teker_olculuyor(p, now, self.c["tazelik_s"]):
            return "Teker hızı ölçülemiyor"
        if not p.assist:
            return "Asistan kapalı"
        if pa.stage == "off" or p.blind:
            return "Park sensörleri ölçmüyor"
        if p.park:
            return "Park modu açık"
        if pa.stage in (("brake", "stop") if self.acik and self.mesafeli else ("slow", "brake", "stop")) or pa.brake > 0.02:
            return "Asistan araya girdi"
        if not p.esc_fwd or p.v < 0:
            return "Araç geri gidiyor"
        if self.direksiyon_buyuk(p, p.inp["s"] if s is None else s):
            return "Direksiyon çok açıldı"
        return None

    @property
    def mesafeli(self):
        return self.mesafe is not None and self.mesafe.acik

    def direksiyon_buyuk(self, p, s):
        """Sabit açı sınırı, hızlıyken daha dar: yanal ivme de sınırlı."""
        g, e = p.cfg["geometry"], p.cfg["steer_expo"]
        aci = abs((1 - e) * s + e * s ** 3) * g["max_steer_deg"] * p.dir_oran()
        return aci > self.c["direksiyon_deg"] or p.v * p.v * math.tan(math.radians(aci)) / g["wheelbase_m"] > self.c["yanal_mps2"]

    def _surerken(self, p, now):
        if self.kim != "pad" and now - self.nabiz > self.ws_sure:
            return "Bağlantı koptu"
        m = self.mesafe if self.mesafeli else None
        if m and m.neden:
            return m.neden
        yavas = p.v < 0.6 * (self.hedef if m is None or m.ref is None else m.ref)      # çarpma, takılma ya da susan sensör: gazı artırma, bırak
        if m and yavas:                                      # öndekinin ardından hızlanırken araç hedefin gerisinde kalır: süre tanı
            self.t_kalk = self.t_kalk or now
            yavas = now - self.t_kalk > 1.2
        else:
            self.t_kalk = None
        if yavas:
            return "Teker hızı birden düştü"
        if hiz_siniri(p, asistan=m is None)[0] < 0.97 * self.hedef:
            return "Hız sınırı düştü"
        if p.v > 1.25 * self.hedef + 0.3:                    # yokuş aşağı: sabitleme fren yapmaz
            self.t_asim = now if self.t_asim is None else self.t_asim
            if now - self.t_asim > 0.5:
                return "Araç hedef hızı aştı"
        else:
            self.t_asim = None
        return None

    # ---- aç / bırak ----
    def ac(self, p, kim, now):
        """Dönüş: None (açıldı) ya da açılmama nedeni."""
        c, v = self.c, p.v * 3.6
        n = self.engel(p, now)
        if n is None and p.source != ("pad" if kim == "pad" else "ws"):
            n = "Önce sür, sonra sabitle"
        if n is None and v < c["en_dusuk_kmsa"]:
            n = f"En az {_kmsa(c['en_dusuk_kmsa'])} hızda açılır"
        en_cok = min(c["en_yuksek_kmsa"], 5.0) if self.mesafeli else c["en_yuksek_kmsa"]      # 5: sensör 1,5 m görür
        if n is None and v > en_cok * 1.02:
            n = f"En çok {_kmsa(en_cok)} hızda açılır"
        ust, ad = hiz_siniri(p)
        if n is None and (p.v > 1.1 * ust or ust * 3.6 < c["en_dusuk_kmsa"]):
            n = f"Hız, sınırın üstünde ({ad})"
        self.neden = n
        if n is not None:
            return n
        self.acik, self.kim, self.nabiz = True, kim, now
        self.hedef, self.t_kalk = min(p.v, ust, en_cok / 3.6), None
        if self.mesafe:
            self.mesafe.birak()
        self.son_t = self.ref_t = p.inp["t"]
        self.kalkti = self.son_t <= 0.05
        self.i, self.out, self.t_son, self.t_asim, self.tavan = 0.0, max(0.0, p.out_t), now, None, None
        return None

    def birak(self, neden):
        """Dönüş: açıktı da şimdi mi bıraktı."""
        if not self.acik:
            return False
        self.acik, self.neden, self.hedef, self.kim = False, neden, None, None
        self.tavan = self.out if self.son_t > 0.05 else None
        return True

    # ---- çevrim ----
    def girdi(self, kim, t, s, now):
        """Her sürücü komutunda, uygulanmadan önce. Dönüş: bırakma nedeni ya da None."""
        if not self.acik:
            if t <= 0.05:
                self.tavan = None
            return None
        if kim != self.kim:
            return "Başka bir kumanda sürüşe geçti" if abs(t) + abs(s) > 0.02 else None
        self.nabiz, self.son_t = now, t
        if t < -0.05:
            return "Fren yaptın"
        if t <= 0.05:
            self.kalkti = True
        elif self.kalkti or t > self.ref_t + 0.25:
            self.son_t = 0.0                                 # gazı bilerek aldı: tavan uygulanmaz
            return "Gazı sen aldın"
        return None

    def denetle(self, p, now, s=None):
        return (self.engel(p, now, s) or self._surerken(p, now)) if self.acik else None

    def gaz(self, out, t, boost, p, limit, now):
        """Sınırlar uygulanmış çıkışın yerine sabitlemenin çıkışı. Dönüş: (çıkış, komut, turbo)."""
        if not self.acik:
            return (min(out, self.tavan) if self.tavan is not None else out), t, boost
        c, vf = self.c, p.cfg["geometry"]["v_full_mps"]
        dt = max(0.0, min(0.1, now - self.t_son))
        self.t_son = now
        hedef = self.mesafe.hedef(p, self.hedef, dt, now) if self.mesafeli else self.hedef
        hata = hedef - p.v
        self.i = max(-c["pay_mps"], min(c["pay_mps"], self.i + c["ki"] * hata * dt))
        ist = max(0.0, min(limit, p._limit(False), (hedef + min(c["pay_mps"], c["kp"] * hata + self.i)) / vf)) if hedef > 0.0 else 0.0
        self.out = min(ist, self.out + c["artis_s"] * dt)
        return self.out, 1.0, False

    def ozet(self):
        return {"acik": self.acik, "hedef": round(self.hedef * 3.6, 1) if self.acik else None, "neden": self.neden}


def _kmsa(x):
    return f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " km/sa"
