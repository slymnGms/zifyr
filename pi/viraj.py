# -*- coding: utf-8 -*-
"""Viraj hızı sınırlayıcı (../surus-dinamigi.md § 1): direksiyonun istediği yayda yanal ivme sınırı aşılacaksa gazı önceden azaltır.

Yalnız gaz tavanıdır: fren yapmaz, direksiyona dokunmaz, yola bakmaz. Tavan ölçülen hızdan değil direksiyon açısından çıkar
(v = √(a·R)): gaz oranı ulaşılacak hızı belirlediği için araç daha hızlanmadan kısılır, teker sensörü susunca da çalışmayı sürdürür.
Viraj ortasında ani kısma arkayı kaydırabilir: tavan kademeli iner, kademeli açılır. Sayılar TAHMİNDİR, lastikle ölçülecek."""
import math

SEVIYE = {"kapali": None, "sakin": 2.5, "orta": 4.0, "sert": 6.0}      # en çok yanal ivme (m/sn²)
KONUK = "sakin"                                              # çocuk ve misafir sürerken en gevşek seviye
PAY = 0.8                                                    # zeminin tutuşunun bu kadarına izin verilir: kalanı frene
EN_AZ_MPS = 0.8                                              # tavan bunun altına inmez: araç virajda kalmasın


class Kademe:
    """Gaz tavanını ani değil kademeli indirip açar. Çıkışı hiç büyütmez, işaretini değiştirmez."""

    def __init__(self, inis=1.2, cikis=0.8):                 # tam gaz / sn
        self.inis, self.cikis, self.tavan, self.kisiyor = inis, cikis, None, False

    def birak(self):
        self.tavan, self.kisiyor = None, False

    def gaz(self, out, hedef, once, dt):
        """hedef: tavan (0…1); once: araca giden son çıkış. İniş oradan başlar: yeni basılan gaz tavanın üstüne sıçramaz."""
        x = abs(out)
        if self.tavan is None:
            if hedef >= x:
                self.kisiyor = False
                return out
            self.tavan = max(hedef, min(x, abs(once)))
        self.tavan = max(hedef, self.tavan - self.inis * dt) if hedef < self.tavan else min(hedef, self.tavan + self.cikis * dt)
        self.kisiyor = self.tavan < x - 0.005
        y = math.copysign(min(x, self.tavan), out)
        if not self.kisiyor and self.tavan >= hedef:
            self.tavan = None
        return y


def yanal_sinir(seviye, konuk, firm, tutunma):
    """Geçerli yanal ivme sınırı (m/sn²) ya da None. firm: karakterin güvendiği fren ivmesi; tutunma: zemin.py'nin ölçtüğü sınır ya da None."""
    a = SEVIYE[seviye]
    if konuk:
        a = min(SEVIYE[KONUK], a or math.inf)
    if a is None:
        return None
    return min([a, PAY * firm] + ([PAY * tutunma] if tutunma is not None else []))


def tavan_hiz(a, aci, dingil):
    """Bu direksiyon açısında (rad) yanal ivmenin a'yı aşmadığı en yüksek hız (m/sn)."""
    t = abs(math.tan(aci))
    return math.inf if t < 1e-4 else max(EN_AZ_MPS, math.sqrt(a * dingil / t))


class Viraj:
    ad, oz = "viraj", "viraj_siniri"

    def __init__(self, d):
        self.d, self.k, self.ayar = d, Kademe(), {"seviye": "kapali"}

    def ayarla(self, a):
        if a.get("seviye") not in SEVIYE:
            return "Ayar kabul edilmedi"
        self.ayar = {"seviye": a["seviye"]}

    def sinir(self):
        a = yanal_sinir(self.ayar["seviye"], self.d.konuk(), self.d.firm(), self.d.tutunma())
        k = self.d.parca.get("kit")                          # yüksek kit erken devrilir: kapalı seçilse de bir üst sınır (kit_davranis.py)
        b = k.yanal() if k and "kit" not in self.d.bozuk else None
        return min((x for x in (a, b) if x is not None), default=None)

    def aci(self, p):
        """İstenen ve uygulanan direksiyonun büyüğü (rad). Hız ölçülmüyorsa hızın kıstığı açıya güvenilmez: tam açı sayılır."""
        oran = p.dir_oran() if self.d.guvenilir() else 1.0
        x = self.d.expo(p.inp["s"], p.cfg["steer_expo"]) * oran
        return max(abs(x), abs(p.out_s)) * math.radians(p.cfg["geometry"]["max_steer_deg"])

    def gaz(self, out, p, now, dt):
        a = self.sinir()
        if a is None or abs(out) <= 0.02 or out < 0 and p.esc_fwd:       # ileri giderken eksi çıkış frendir
            self.k.birak()
            return out
        g = p.cfg["geometry"]
        return self.k.gaz(out, min(1.0, tavan_hiz(a, self.aci(p), g["wheelbase_m"]) / g["v_full_mps"]), p.out_t, dt)

    def ozet(self, now):
        a, z = self.sinir(), self.d.tutunma()
        return {**self.ayar, "kisiyor": self.k.kisiyor, "konuk": self.d.konuk(), "sinir": a and round(a, 1), "zemin": z and round(z, 1),
                "zeminden": bool(a and a < (yanal_sinir(self.ayar["seviye"], self.d.konuk(), 99.0, None) or 0) - 0.01)}
