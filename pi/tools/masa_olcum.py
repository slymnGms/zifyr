#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Masa denemesi ölçümleri (bolge/masa-denemesi.md). Pi'de, sunucu kapalıyken çalışır; motor ve pil bağlı OLMAMALI.
  python3 tools/masa_olcum.py kopru                Pi ↔ ANA KART gidiş dönüş süresi, bozuk paket, düşen kare
  python3 tools/masa_olcum.py izle                 kartların bağlanma / kopma anları ve arıza kodları (Ctrl+C ile biter)
  python3 tools/masa_olcum.py renk --piksel 8      arka kartın ilk pikselleri: kırmızı, yeşil, mavi, koşan nokta
  python3 tools/masa_olcum.py yuk                  en ağır LED sahnesi: hat yükü, kare/sn, bozuk kare, hata sayacı
  python3 tools/masa_olcum.py gecikme --gpio 5     gaz komutundan darbeye süre + Pi susunca bekçi (ANA KART GPIO 41 → Pi pini)
config.json'ı okur ama değiştirmez: leds.transport ne olursa olsun bu betikte "can" sayılır."""
import argparse
import importlib.util
import os
import random
import sys
import time
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
PERIYOT_MS = 20.0                                            # ESC darbesi 50 Hz (bolge.ino SERVO_HZ)


def zifyr():
    if "zifyr_pi" not in sys.modules:
        spec = importlib.util.spec_from_file_location("zifyr_pi", PI / "zifyr.py")
        mod = sys.modules["zifyr_pi"] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return sys.modules["zifyr_pi"]


def yuzde(xs, p):
    """Sıralı listeden yüzdelik (en yakın sıra)."""
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


def sonuc(ad, deger, gecti=None):
    print(f"  {'·' if gecti is None else '✓' if gecti else '✗'} {ad}: {deger}")
    return gecti is not False


# ---- hesap (donanımsız sınanır: tests/test_masa_olcum.py) ----
def darbeler(kenarlar):
    """[(ns, düzey)] → [(yükselme ns, genişlik µs)]"""
    out, bas = [], None
    for t, lv in kenarlar:
        if lv == 1:
            bas = t
        elif lv == 0 and bas is not None:
            out.append((bas, (t - bas) / 1000))
            bas = None
    return out


def gecikme_hesap(komutlar, darbe, pay_us=30):
    """komutlar: [(ns, µs)]. Her komut için: toplam = yeni genişlikteki ilk darbenin başlangıcı − komut anı (ms).
    kacan = komuttan sonraki ilk darbe hâlâ eski genişlikteyse o darbeye kalan süre (ms): en büyüğü hat + kart işleme süresinin
    alt sınırıdır (kart komutu o kadar sürede yetiştirememiş). Toplamın geri kalanı 50 Hz darbenin sırasını beklemektir."""
    toplam, kacan, kayip, i = [], [], 0, 0
    for k, (t, us) in enumerate(komutlar):
        son = komutlar[k + 1][0] if k + 1 < len(komutlar) else float("inf")
        while i < len(darbe) and darbe[i][0] <= t:
            i += 1
        j = i
        while j < len(darbe) and darbe[j][0] < son and abs(darbe[j][1] - us) > pay_us:
            j += 1
        if j >= len(darbe) or darbe[j][0] >= son:
            kayip += 1
            continue
        toplam.append((darbe[j][0] - t) / 1e6)
        if j > i:
            kacan.append((darbe[j - 1][0] - t) / 1e6)
    return toplam, kacan, kayip


class Olcer:
    """ZoneLink'in _on_frame'ine takılır: arka kartın LED sayaçları ve CAN hata sayaçları (özet bunları göstermiyor)."""

    def __init__(self, bm, link):
        self.bm, self.link, self.asil = bm, link, link._on_frame
        self.hata, self.kare = {}, 0
        link._on_frame = self.kare_geldi

    def kare_geldi(self, cid, d, now):
        self.kare += 1
        if cid & 0x7F8 == self.bm.ID_HEARTBEAT and len(d) >= 8:
            self.hata[cid & 7] = max(self.hata.get(cid & 7, 0), d[6])
        self.asil(cid, d, now)

    def sifirla(self):
        self.hata, self.kare = {}, 0


def yuk_olc(bm, link, sn, rnd=None):
    """sn boyunca her pikselin her karede değiştiği sahne; dönen: ortalama yük (0…1), LED kare/sn, atlanan, bozuk, en yüksek hata sayacı."""
    rnd, o = rnd or random.Random(1), Olcer(bm, link)
    n = 3 * sum(link.map.count.values())
    bozuk = lambda: {z: (link.z[z]["led"] or {}).get("bad", 0) for z in link.z if link.z[z]["online"]}    # noqa: E731
    link.show(bytes(n))
    time.sleep(1.2)                                          # LED_STAT sn'de bir gelir
    b0, s0, t0 = bozuk(), dict(link.stats), time.monotonic()
    o.sifirla()
    bit0, gelen = s0["bits"], 0
    while time.monotonic() - t0 < sn:
        link.show(bytes(rnd.randrange(64) for _ in range(n)))      # en çok %25 parlaklık
        time.sleep(0.02)
    s1, d = dict(link.stats), time.monotonic() - t0
    gelen = o.kare
    link.show(bytes(n))
    time.sleep(1.2)
    b1 = bozuk()
    return {"yuk": (s1["bits"] - bit0) / d / link.cc["bitrate"], "fps": (s1["frames"] - s0["frames"]) / d, "atlanan": s1["skipped"] - s0["skipped"],
            "bozuk": {z: b1[z] - b0.get(z, 0) for z in b1}, "hata": dict(o.hata), "gelen": gelen / d}


# ---- kurulum ----
def ayar(bm, yol):
    cfg = bm.load_config(yol)
    cfg["leds"]["transport"], cfg["can"]["interface"] = "can", "kopru"
    return cfg


def bagla(bm, cfg):
    kopru = bm.EspBridge(cfg)
    if not kopru.wait_ready(8):
        sys.exit(bm.kart_yok_metni(kopru) or "ANA KART USB'de yok: Pi, modülün \"USB\" yazılı girişine mi takılı? Sunucu kapalı mı (sudo systemctl stop zifyr)?")
    print(f"ANA KART {kopru.port}: yazılım {kopru.status[1]['fw']}")
    return kopru


def bolgeler(bm, cfg, kopru, sart=()):
    link = bm.ZoneLink(cfg, [len(c) for c in bm.led_layout(cfg["leds"]["counts"])], bus=kopru)
    link.set_state(locked=True)
    son = time.monotonic() + 6
    while time.monotonic() < son and not all(link.z[z]["live"] for z in sart):
        time.sleep(0.05)
    for z in sart:
        if not link.z[z]["live"]:
            link.close()
            sys.exit(f"{bm.ZONE_NAMES[z]} kart çalışır duruma geçmedi: belgenin CAN adımına dön")
    return link


def sayaclar(kopru):
    return kopru.status[1]["dropped"], kopru.status[1]["bad"], kopru.bad


# ---- komutlar ----
def kopru_komut(bm, cfg, a):
    k, ms, zaman = bagla(bm, cfg), [], []
    asil = k._packet

    def paket(tip, d):
        if tip == bm.KP_DURUM:
            zaman.append(time.monotonic())
        asil(tip, d)
    k._packet = paket
    s0 = sayaclar(k)
    for _ in range(a.adet):
        zaman.clear()
        t = time.monotonic()
        k._write(bm.kp_packet(bm.KP_KIM))
        while not zaman and time.monotonic() - t < 0.3:
            time.sleep(0.0002)
        if zaman:
            ms.append(1000 * (zaman[0] - t))
        time.sleep(random.uniform(0.01, 0.04))
    s1 = sayaclar(k)
    if not ms:
        sys.exit("Kart KIM sorusuna cevap vermedi")
    ok = sonuc("cevap", f"{len(ms)}/{a.adet}", len(ms) == a.adet)
    ok &= sonuc(f"{'seri hat' if k.uart else 'USB'} gidiş dönüş", f"ortanca {yuzde(ms, 50):.1f} ms, %95 {yuzde(ms, 95):.1f} ms, en uzun {max(ms):.1f} ms", yuzde(ms, 95) < 10)
    ok &= sonuc("bozuk paket", f"kartta +{s1[1] - s0[1]}, Pi'de +{s1[2] - s0[2]}", s1[1:] == s0[1:])
    sonuc("düşen CAN karesi", f"+{s1[0] - s0[0]}" + ("" if s1[0] == s0[0] else " (öbür kart bağlı değilse beklenir)"))
    return ok


def izle_komut(bm, cfg, a):
    link, onceki, t0 = bolgeler(bm, cfg, bagla(bm, cfg)), None, time.monotonic()
    try:
        while a.sn is None or time.monotonic() - t0 < a.sn:
            s = link.summary()
            simdi = {f"{z['name']} kart: {z['state'] or 'yanıt yok'}" for z in s["zones"]} | {f"kod {d['code']} ({d['sev']}) {d['text']}" for d in s["dtc"]}
            if simdi != onceki:
                for x in sorted((onceki or set()) - simdi):
                    print(f"{time.monotonic() - t0:7.2f} sn  −  {x}")
                for x in sorted(simdi - (onceki or set())):
                    print(f"{time.monotonic() - t0:7.2f} sn  +  {x}", flush=True)
                onceki = simdi
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    link.close()
    return True


def renk_komut(bm, cfg, a):
    link = bolgeler(bm, cfg, bagla(bm, cfg), sart=("R",))
    n, say = max(1, min(a.piksel, 52)), link.map.count

    def goster(px):
        link.show(link.map.join({z: px + bytes(3 * say[z] - len(px)) if z == "R" else bytes(3 * say[z]) for z in say}))
    for ad, rgb in (("kırmızı", (64, 0, 0)), ("yeşil", (0, 64, 0)), ("mavi", (0, 0, 64))):
        print("  " + ad, flush=True)
        goster(bytes(rgb) * n)
        time.sleep(1.5)
    print("  koşan beyaz nokta, baştan sona iki kez", flush=True)
    for k in list(range(n)) * 2:
        goster(bytes(3 * k) + bytes((40, 40, 40)))
        time.sleep(0.12)
    link.show(bytes(3 * sum(say.values())))
    time.sleep(0.3)
    link.close()
    return True


def yuk_komut(bm, cfg, a):
    k = bagla(bm, cfg)
    link = bolgeler(bm, cfg, k, sart=("R",))
    s0 = sayaclar(k)
    y = yuk_olc(bm, link, a.sn)
    s1 = sayaclar(k)
    link.close()
    ok = sonuc("CAN yükü (hesap, en kötü bit doldurma)", f"%{100 * y['yuk']:.0f}", y["yuk"] < 0.55)
    ok &= sonuc("LED", f"{y['fps']:.1f} kare/sn, atlanan {y['atlanan']}", y["fps"] >= 28)
    ok &= sonuc("bozuk LED karesi", ", ".join(f"{z} +{v}" for z, v in y["bozuk"].items()), not any(y["bozuk"].values()))
    ok &= sonuc("CAN hata sayacı (en yüksek)", ", ".join(f"düğüm {n}: {v}" for n, v in sorted(y["hata"].items())), max(y["hata"].values(), default=0) == 0)
    ok &= sonuc("köprüde düşen kare / bozuk paket", f"+{s1[0] - s0[0]} / kartta +{s1[1] - s0[1]}, Pi'de +{s1[2] - s0[2]}", s1 == s0)
    return ok


def gecikme_komut(bm, cfg, a):
    import lgpio
    h, kenar = bm.open_gpiochip(lgpio), []
    lgpio.gpio_claim_alert(h, a.gpio, lgpio.BOTH_EDGES, lgpio.SET_PULL_DOWN)
    cb = lgpio.callback(h, a.gpio, lgpio.BOTH_EDGES, lambda c, g, lv, t: kenar.append((t, lv)))
    arac = bm.BridgeTool(cfg)                                # nötrü 20 ms'de bir yineler, kart çıkışı açana kadar bekler
    time.sleep(0.3)
    if not darbeler(kenar[-20:]):
        sys.exit(f"Darbe görülmedi: ANA KART GPIO 41 → Pi GPIO {a.gpio} teli ve ortak GND")
    notr, komut = arac.us, []
    n = 3 * sum(arac.link.map.count.values())
    for i in range(a.adet):
        us = notr + (100 if i % 2 == 0 else -100)
        if a.yuk:
            arac.link.show(bytes(random.randrange(64) for _ in range(n)))
        komut.append((time.monotonic_ns(), us))
        arac.us = us
        arac.bridge.pulse_us(arac.esc, us)
        time.sleep(random.uniform(0.050, 0.075))             # 20 ms'lik darbe periyoduna göre rastgele an
    toplam, kacan, kayip = gecikme_hesap(komut, darbeler(sorted(kenar)))
    # Bekçi: paketler kesilir (kalp atışı sürer); 300 ms'de nötr, 600 ms'de darbe yok
    arac.us = notr + 100
    time.sleep(0.2)
    arac.esc, t0 = None, time.monotonic_ns()
    time.sleep(1.2)
    son = [d for d in darbeler(sorted(kenar)) if d[0] > t0 - 100_000_000]
    gazli = [d[0] for d in son if d[1] > notr + 50]
    notr_ms = (gazli[-1] - t0) / 1e6 + PERIYOT_MS if gazli else 0.0
    sus_ms = (son[-1][0] - t0) / 1e6 + PERIYOT_MS if son else 0.0
    cb.cancel()
    arac.link.close()
    lgpio.gpiochip_close(h)
    if not toplam:
        sys.exit("Komut darbede görülmedi")
    isleme = max(kacan, default=0.0)
    ok = sonuc("komut → darbe işleme (hat + kart)", f"≈ {isleme:.1f} ms (en kötü, {len(toplam)} komut)", isleme < 5)
    ok &= sonuc("komut → yeni darbenin başlangıcı", f"ortanca {yuzde(toplam, 50):.1f} ms, en uzun {max(toplam):.1f} ms (50 Hz darbe 0–20 ms bekletir)", max(toplam) < 25)
    ok &= sonuc("darbede görülmeyen komut", kayip, kayip == 0)
    ok &= sonuc("Pi susunca gaz nötr", f"{notr_ms:.0f} ms", 280 <= notr_ms <= 350)
    ok &= sonuc("Pi susunca darbe kesildi", f"{sus_ms:.0f} ms", 580 <= sus_ms <= 650)
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("komut", choices=("kopru", "izle", "renk", "yuk", "gecikme"))
    ap.add_argument("--config", default=str(PI / "config.json"))
    ap.add_argument("--adet", type=int, default=300, help="kopru / gecikme: deneme sayısı")
    ap.add_argument("--sn", type=float, help="yuk (varsayılan 20) / izle (varsayılan sınırsız) süresi")
    ap.add_argument("--piksel", type=int, default=8, help="renk: şeritteki LED sayısı")
    ap.add_argument("--gpio", type=int, default=5, help="gecikme: darbeyi okuyan Pi pini (BCM)")
    ap.add_argument("--yuk", action="store_true", help="gecikme: aynı anda LED yükü de ver")
    a = ap.parse_args()
    if a.komut == "yuk" and a.sn is None:
        a.sn = 20.0
    bm = zifyr()
    ok = globals()[a.komut + "_komut"](bm, ayar(bm, a.config), a)
    if a.komut not in ("izle", "renk"):
        print("GEÇTİ" if ok else "KALDI: ✗ satırları için bolge/masa-denemesi.md → Sorun çıkarsa")
    sys.stdout.flush()
    os._exit(0 if ok else 1)                                 # arka plan iş parçacıkları beklenmesin


if __name__ == "__main__":
    main()
