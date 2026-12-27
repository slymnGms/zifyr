# -*- coding: utf-8 -*-
"""Zifyr koruma, ikinci bölüm: direksiyon servosu, soğuk pil, saklama uyarısı. Belge: ../koruma.md § 5–7.

koruma.py ile aynı kural: yalnız KISAR, fren gücüne dokunmaz, ölçülmeyeni tahmin etmez. Saat dışarıdan verilir."""
import logging

log = logging.getLogger("zifyr")

AYAR = {
    # Servonun akımı ve konumu ölçülmüyor: takılan teker ALGILANAMAZ. Yalnız duran araçta tutma süresi sınırlanır (T).
    "direksiyon": {"tut_sn": 3.0},
    # kademe: [°C altında, güç tavanı]. 10 ve 5 °C Tattu Plus 1.0 kılavuzundan, 15 °C Gens ace & Tattu kış yazısından; alınacak
    # pilin (Profuse) belgesi yok, güç payları da seçim: hepsi (T). cokme_v: paket gerilimi bunun altına inince gaz hızla kısılır;
    # GÜÇ KARTI 7,1–7,8 V'ta donanımdan keser (elektrik/guc-karti-sema.md).
    "soguk": {"kademe": [[15, 0.45], [10, 0.30], [5, 0.15]], "histerezis": 2.0, "rampa": 0.4, "cokme_v": 9.0, "acil_v": 9.9},
    # Hücre başına: Gens ace kılavuzu uzun saklama için 3,6–3,9 V, Tattu Plus kılavuzu ≈ 3,8 V ve 5 gün der.
    "saklama": {"acik": True, "bos_v": 3.6, "dolu_v": 3.9},
}


def denetle(a):
    k = a["soguk"]["kademe"]
    if not k or any(x[0] <= y[0] or x[1] <= y[1] for x, y in zip(k, k[1:])) or not all(0 < p <= 1 for _, p in k):
        raise ValueError("config.json → koruma.soguk.kademe: sıcaklık ve güç birlikte azalmalı, güç 0…1")
    if not 8.0 <= a["soguk"]["cokme_v"] < a["soguk"]["acil_v"] or a["soguk"]["rampa"] <= 0:
        raise ValueError("config.json → koruma.soguk: 8,0 ≤ cokme_v < acil_v, rampa > 0 olmalı")
    if not 3.0 < a["saklama"]["bos_v"] < 3.8 < a["saklama"]["dolu_v"] < 4.2:
        raise ValueError("config.json → koruma.saklama: 3,0 < bos_v < 3,8 < dolu_v < 4,2 olmalı")
    if a["direksiyon"]["tut_sn"] < 1:
        raise ValueError("config.json → koruma.direksiyon.tut_sn ≥ 1 olmalı")


class Direksiyon:
    """Duran araçta aynı açıda tut_sn'den uzun tutulan direksiyonu ortaya bırakır. Gaz ya da direksiyon kıpırdayınca açı o anda,
    yumuşatılmadan geri gelir. Araç giderken hiçbir şey yapmaz: kaçınma manevrası kesilmez."""

    def __init__(self, c):
        self.c, self.s0, self.at, self.oran, self.t = c, 0.0, None, 1.0, None

    def uygula(self, now, s, gaz, v):
        dt, self.t = 0.0 if self.t is None else min(0.2, now - self.t), now
        if self.at is None or abs(gaz) > 0.05 or abs(v) > 0.1 or abs(s - self.s0) > 0.05 or abs(s) < 0.1:
            self.s0, self.at, self.oran = s, now, 1.0
        elif now - self.at > self.c["tut_sn"]:
            self.oran = max(0.0, self.oran - 2.0 * dt)
        return s * self.oran


class Soguk:
    """Pil NTC'sine göre kademeli güç tavanı, soğukta yumuşak kalkış, gerilim çökünce hızlı kısma.
    durum: yok (NTC ölçülmüyor) | kopuk (ölçüm kesildi, son kademe kaldı) | iyi | soguk (tavan işliyor) | isit (en alt kademe)."""
    INIS, CIKIS, COKME_INIS, COKME_CIKIS, KALKIS = 0.2, 0.1, 2.0, 0.1, 0.10

    def __init__(self, c):
        self.c, self.derece, self.i, self.t = c, None, -1, None      # i: geçerli kademe, -1: yok
        self.tavan = self.cokme = None                               # güç payı; None: sınır yok
        self._out, self._out_t = 0.0, None

    def tik(self, now, derece, volt, limit, duruyor):
        dt, self.t = 0.0 if self.t is None else min(0.2, now - self.t), now
        k = self.c["kademe"]
        self.derece = derece
        if derece is not None:                                       # NTC susarsa bilinen son kademe kalır
            i = max((j for j, (d, _) in enumerate(k) if derece < d), default=-1)
            while self.i > i and derece < k[self.i][0] + self.c["histerezis"]:
                i = self.i
            if i != self.i:
                log.info("pil %.0f °C: güç tavanı %s", derece, "yok" if i < 0 else f"%{100 * k[i][1]:.0f}")
            self.i = i
        hedef = k[self.i][1] if self.i >= 0 else None
        if hedef is not None:
            bas = limit if self.tavan is None else self.tavan
            self.tavan = hedef if duruyor and hedef < bas else max(hedef, bas - self.INIS * dt) if bas > hedef else min(hedef, bas + self.CIKIS * dt)
        elif self.tavan is not None:
            self.tavan += self.CIKIS * dt
            if self.tavan >= limit:
                self.tavan = None
        if volt is not None and volt < self.c["cokme_v"]:
            if self.cokme is None:
                log.warning("Pil gerilimi yük altında %.1f V'a çöktü: gaz kısılıyor", volt)
            self.cokme = max(0.0, min(limit, self._out if self.cokme is None else self.cokme) - self.COKME_INIS * dt)
        elif self.cokme is not None and volt is not None and volt >= self.c["acil_v"]:
            self.cokme += self.COKME_CIKIS * dt
            if self.cokme >= limit:
                self.cokme = None

    def sinir(self, limit):
        return min([limit] + [x for x in (self.tavan, self.cokme) if x is not None])

    def rampa(self, now, out):
        """Soğuk pilde (ilk kademe dışında) gaz yavaş artar: ani akım gerilimi yazılımın göremeyeceği hızda çökertir.
        Yalnız çekişin artışı sınırlanır; azaltma ve fren buraya gelmez."""
        if self._out_t is None or now - self._out_t > 0.2:           # gaz bırakılmış ya da frenlenmişti: kalkış baştan
            self._out, self._out_t = 0.0, now
        dt, self._out_t = now - self._out_t, now
        if self.i >= 1 or self.cokme is not None:
            en = max(self.KALKIS, self._out) + self.c["rampa"] * dt
            out = max(-en, min(en, out))
        self._out = abs(out)
        return out

    def ozet(self):
        return {"durum": ("yok" if self.i < 0 else "kopuk") if self.derece is None else "iyi" if self.i < 0 else "isit" if self.i == len(self.c["kademe"]) - 1 else "soguk",
                "c": None if self.derece is None else round(self.derece), "guc": None if self.tavan is None else round(100 * self.tavan),
                "coktu": self.cokme is not None}


class Saklama:
    """Araç kapanınca pili bir kez değerlendirir. Kapalıyken ölçüm yoktur; hatırlatma telefonun takvimindedir.
    no her uyarıda artar: ekran yalnız kendi gördüğü kapanışı gösterir."""

    def __init__(self, c):
        self.c, self.once, self.no, self.durum, self.hucre = c, None, 0, None, None

    def tik(self, p):
        st, once, self.once = p.power.state, self.once, p.power.state
        if st in ("on", "boot"):
            self.durum = None
        if not self.c["acik"] or st != "off" or once in (None, "off"):
            return
        b = p.battery
        if (p.charge and p.charge["plugged"]) or b.state == "unknown" or b.v is None:
            return
        h = b.cells or [b.v / p.cfg["battery_cells"]]
        self.hucre = round(sum(h) / len(h), 2)
        self.durum = "bos" if min(h) <= self.c["bos_v"] else "dolu" if self.hucre >= self.c["dolu_v"] else None
        if self.durum:
            self.no += 1
            log.info("Saklama uyarısı: pil %s, hücre %.2f V", self.durum, self.hucre)

    def ozet(self):
        return {"no": self.no, "durum": self.durum, "hucre": self.hucre if self.durum else None}


def takvim(ne, an, dil="tr"):
    """Telefon takvimine eklenecek hatırlatma (.ics), telefonun dilinde (dil: "en" ya da Türkçe). an: telefonun saatiyle hatırlatma anı (epoch sn); Pi'nin saati yanlış olabilir."""
    import time
    z = lambda t: time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(t))   # noqa: E731
    metin = {"dolu": "Zifyr pili dolu bekliyor. Kullanmayacaksan hücre başına 3\\,80 V’a indir: biraz sür ya da şarj cihazının saklama kipini kullan.",
             "bos": "Zifyr pili boş bekliyor. Şarj et\\, uzun duracaksa %55 sınırını seç (hücre ≈ 3\\,8 V)."}[ne]
    ozet = "Zifyr: pile bak"
    if dil == "en":
        ozet = "Zifyr: check the battery"
        metin = {"dolu": "Zifyr’s battery is sitting full. If you won’t use it\\, bring it down to 3.80 V per cell: drive a little or use the charger’s storage mode.",
                 "bos": "Zifyr’s battery is sitting empty. Charge it\\, and for long storage choose the 55% limit (about 3.8 V per cell)."}[ne]
    satir = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Zifyr//Koruma//TR", "BEGIN:VEVENT", f"UID:zifyr-saklama-{an}@zifyr", f"DTSTAMP:{z(an)}",
             f"DTSTART:{z(an)}", f"DTEND:{z(an + 900)}", "SUMMARY:" + ozet, "DESCRIPTION:" + metin,
             "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + ozet, "TRIGGER:PT0M", "END:VALARM", "END:VEVENT", "END:VCALENDAR"]
    out = []
    for s in satir:                                                  # RFC 5545: satır en çok 75 bayt, devamı boşlukla başlar
        parca, n = "", 0
        for ch in s:
            b = len(ch.encode())
            if n + b > 73:
                out.append(parca)
                parca, n = " ", 1
            parca, n = parca + ch, n + b
        out.append(parca)
    return "\r\n".join(out) + "\r\n"
