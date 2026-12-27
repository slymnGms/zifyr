# -*- coding: utf-8 -*-
"""Takılı kite göre davranış (../surus-dinamigi.md § 14): Güç, Hız ya da Gizlilik takılınca ışık, karakter, ölçü ve uyarılar birlikte değişir.

Hangi kitin takılı olduğunu Pilot._kit_adim bilir (ayar ya da arka karttaki manyetik anahtarlar); sensörlerin kapanması da oradadır ve
bu dosyayı beklemez. Buradaki değişiklik yalnız araç kilitli ya da kapalı ve dururken olur (notlar/modlar.md).
Kural: kit hiçbir sınırı gevşetmez. Hız kiti en yüksek hızı ve karakteri değiştirmez. Devrilme ve genişlik yalnız güvenli yana kayar.
Sahibin önceki ışığı ve karakteri saklanır, kit çıkınca geri gelir; arada elle değiştirdiyse onun seçimi kalır."""
import logging

log = logging.getLogger("zifyr")

# devrilme: algılama eşiğinden düşülen açı (°); duragan devrilme 66° → 60° (notlar/modlar.md, hesap). yan: yan eğim uyarısından düşülen (°)
# yanal: viraj sınırı kapalı olsa da en çok yanal ivme (m/sn²). genis: yarı genişliğe eklenen (m, TAHMİN; panel basılınca ölçülür)
YOK = {"isik": None, "karakter": None, "devrilme": 0.0, "yan": 0.0, "yanal": None, "genis": 0.0, "uyari": ()}
KIT = {
    "yok": YOK,
    "guc": {**YOK, "isik": "standart", "karakter": "hali", "devrilme": 6.0, "yan": 4.0, "yanal": 5.0, "genis": 0.01,
            "uyari": ("Araç 17 mm yükseldi, virajda daha erken devrilir", "Hava direnci arttı, menzil kısalabilir")},
    "hiz": {**YOK, "isik": "kuyruk", "uyari": ("Hız kiti en yüksek hızı artırmaz", "Arka park sensörleri panelin arkasında: geri giderken engeli görmez")},
    "gizlilik": {**YOK, "isik": "gizli", "karakter": "eco", "uyari": ("Ön ve arka park sensörleri panelin arkasında: araç engelde kendi durmaz", "Işıklar kısık, araç zor görülür")},
}
CAP = (80, 120)                                              # girilebilecek teker çapı (mm)


class KitDavranis:
    ad, oz = "kit", "kit_davranisi"
    EKRAN = {"isik", "karakter", "cap"}

    def __init__(self, d):
        self.d, self.ayar = d, {"isik": True, "karakter": True, "cap": {}, "once": {}, "uygulanan": "yok"}
        h, g = d.p.yardim.h.a, d.p.cfg["geometry"]
        self._asil = (h["devrilme"]["ac_derece"], h["egim"]["yan_ac"], h["egim"]["yan_kapa"], g["half_width_m"], g.get("body_half_m"))
        self.uygulanan, self._cap = "yok", None              # _cap: (kitten önceki çap, kitin yazdığı çap)

    def ayarla(self, a):
        y = {**self.ayar, **{k: x for k, x in a.items() if k in self.ayar}}
        c = y["cap"]
        if not isinstance(y["isik"], bool) or not isinstance(y["karakter"], bool) or not isinstance(c, dict) or not isinstance(y["once"], dict) or y["uygulanan"] not in KIT:
            return "Ayar kabul edilmedi"
        if not all(k in KIT and k != "yok" and type(x) is int and CAP[0] <= x <= CAP[1] for k, x in c.items()):
            return f"Teker çapı {CAP[0]} ile {CAP[1]} mm arasında olmalı"
        once, self.ayar = self.ayar["cap"], y
        if once.get(self.uygulanan) != c.get(self.uygulanan):      # takılı kitin çapı ekrandan değişti
            self._capi(self.uygulanan)

    @property
    def k(self):
        return KIT[self.uygulanan]

    def yanal(self):
        return self.k["yanal"]

    # ---- uygulama ----
    def _durgun(self, p):
        return (p.locked or p.power.dark) and abs(p.v) < 0.05

    def adim(self, p, now, dt):
        if p.kit != self.uygulanan and self._durgun(p):
            self._uygula(p, p.kit)

    def _uygula(self, p, yeni):
        eski, k = self.uygulanan, KIT[yeni]
        self.uygulanan = yeni
        h, g, (dev, yan, yan_k, gen, govde) = p.yardim.h.a, p.cfg["geometry"], self._asil
        h["devrilme"]["ac_derece"] = dev - k["devrilme"]
        h["egim"]["yan_ac"], h["egim"]["yan_kapa"] = yan - k["yan"], yan_k - k["yan"]
        g["half_width_m"] = gen + k["genis"]                 # asistanın yol koridoru (PathAssist aynı sözlüğü okur)
        if govde is not None:
            g["body_half_m"] = govde + k["genis"]
        self._capi(yeni)
        if self.ayar["uygulanan"] != yeni:                   # yeniden başlatınca aynı kit: sahibin sonradan seçtiği ışığı ve karakteri ezme
            self._gorunum(p, self.ayar["uygulanan"], yeni)
            self.ayar = {**self.ayar, "uygulanan": yeni}
            self.d.sakla()
        log.info("Kit davranışı: %s → %s", eski, yeni)

    def _capi(self, kit):
        """Kitin tekeri başka çaptaysa hız ve yol ölçümü onunla yapılır; toplam yol sıçramaz (bakim.py → _canli)."""
        p = self.d.p
        for e in {id(c["esp32"]): c["esp32"] for c in (p.cfg, getattr(p.bakim, "cfg", p.cfg))}.values():
            simdi, istenen = e["wheel_d_m"], self.ayar["cap"].get(kit)
            taban = self._cap[0] if self._cap and simdi == self._cap[1] else simdi      # arada teker çevresi ölçüldüyse o geçerli
            e["wheel_d_m"] = istenen / 1000 if istenen else taban
        self._cap = (taban, e["wheel_d_m"]) if istenen else None
        if p.bakim is not None and hasattr(p.bakim, "_canli"):
            p.bakim._canli()

    def _gorunum(self, p, eski, yeni):
        """once: sahibin kendi seçimi. Şu anki görünüm eski kitin değilse sahip arada değiştirmiştir: onun seçimi yeni taban olur."""
        once, m, e, k = dict(self.ayar["once"]), getattr(p, "isik_merkez", None), KIT[eski], KIT[yeni]
        if m is not None and self.ayar["isik"]:
            bizim = e["isik"] is not None and m.secili_paket() == e["isik"] and "isik" in once
            if not bizim:
                once["isik"] = {"leds": p.show.user, "selam": p.konfor.selam.acik, "sarj": m.v["sarj"]}
            if k["isik"]:
                m.paket_sec(k["isik"])
            elif bizim:
                o = once["isik"]
                m.yay({"type": "leds", "state": p.show.set_user(o["leds"])})
                p.konfor.selam_sec(o["selam"])
                m.v["sarj"] = o["sarj"]
            m._sakla()
        if self.ayar["karakter"] and p.oz["karakter"]["acik"]:
            q = p.karakter
            taban = once["karakter"] if q.secili == e["karakter"] and "karakter" in once else q.secili
            once["karakter"] = taban
            q.sec(k["karakter"] if k["karakter"] and not self._yavas(q, taban, k["karakter"]) else taban, self.d.saat())
        self.ayar = {**self.ayar, "once": once if yeni != "yok" else {}}

    @staticmethod
    def _yavas(q, a, b):
        """a karakteri b'den daha sakin mi? Kit, sahibin seçtiği yavaş karakteri hızlandırmaz."""
        ust = lambda x: q.t[x]["ust"] or 99.0                # noqa: E731
        return ust(a) < ust(b)

    def ozet(self, now):
        p = self.d.p
        return {"kit": p.kit, "uygulanan": self.uygulanan, "bekliyor": p.kit != self.uygulanan, "uyusmaz": p.kit_uyusmaz, "uyari": list(self.k["uyari"])}

    def detay(self, now):
        p, h = self.d.p, self.d.p.yardim.h.a
        return {"isik": self.ayar["isik"], "karakter": self.ayar["karakter"], "cap": self.ayar["cap"], "cap_sinir": list(CAP), "teker": round(p.cfg["esp32"]["wheel_d_m"] * 1000, 1),
                "devrilme": h["devrilme"]["ac_derece"], "genislik": round(200 * p.cfg["geometry"].get("body_half_m", 0.0), 1), "yanal": self.yanal(), "oto": p.cfg["kit"] == "oto"}
