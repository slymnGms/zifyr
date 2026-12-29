# -*- coding: utf-8 -*-
"""Sesli uyarı ve yarış mühendisi kuralları (static/surus-ses-kural.js). Çalıştır:  python3 -m unittest tests.test_ses"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

STATIK = Path(__file__).resolve().parent.parent / "static"
NODE = shutil.which("node")

ON = """
const S = { uyari: true, yaris: true }, k = new ZSES.Kural(), cikti = [];
const temel = () => ({ gear: 'D', speed: 1, throttle: .3, frontDist: 5, rearDist: 5, locked: false, battery: { kademe: 'normal', minLeft: 10 }, power: { state: 'on' }, dusme: { on: { kesik: false }, arka: { kesik: false } },
  koruma: { bag: { kademe: 'iyi', kol: false }, isi: { motor: { durum: 'iyi' }, esc: { durum: 'iyi' } } }, isaret: { tur: { sayi: 0, turlar: [] } } });
/* t0..t1 arası 5 Hz telemetri; f telemetriyi değiştirir */
const ver = (t0, t1, f = () => {}, s = S, konusan = 0) => { for (let t = t0; t < t1 - 1e-6; t += .2) { const d = temel(); f(d); const x = k.oku(d, t, s, konusan); if (x) cikti.push([+t.toFixed(1), x.ad, x.kes, x.parca.join(' ')]); } };
"""


def node(kod):
    r = subprocess.run([NODE, "-e", (STATIK / "surus-ses-kural.js").read_text(encoding="utf-8") + ON + kod + ";console.log(JSON.stringify(cikti))"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node yok")
class Uyari(unittest.TestCase):
    def adlar(self, kod):
        return [x[1] for x in node(kod)]

    def test_sakin_surus_susar(self):
        self.assertEqual(node("ver(0, 20)"), [])

    def test_ayni_uyari_ust_uste_okunmaz(self):
        """Koşul sürdükçe, titreşse de bir kez; gerçekten kalkıp yeniden olunca bir daha."""
        arka = "(d) => { d.gear = 'R'; d.speed = -1; d.rearDist = .4; }"
        self.assertEqual(self.adlar(f"ver(0, 30, {arka})"), ["engel_arka"])
        self.assertEqual(self.adlar(f"let n = 0; ver(0, 30, (d) => {{ if (n++ % 4) ({arka})(d); }})"), ["engel_arka"])
        self.assertEqual(self.adlar(f"ver(0, 2, {arka}); ver(2, 10); ver(10, 12, {arka})"), ["engel_arka"] * 2)

    def test_guvenlik_obur_sozu_keser(self):
        pil = "(d) => { d.battery.kademe = 'don'; }"
        r = node("ver(0, .2, (d) => { d.dusme.on.kesik = true; }, S, 1)")
        self.assertEqual((r[0][1], r[0][2]), ("kenar", True))
        self.assertEqual(node(f"ver(0, 3, {pil}, S, 3)"), [], "bilgi, okunan güvenlik uyarısını kesmez")
        self.assertEqual(node(f"ver(0, 3, {pil}, S, 1)"), [], "bilgi yarış sözünü de kesmez, bekler")

    def test_guvenlik_guvenligi_kesmez(self):
        self.assertEqual(node("ver(0, 3, (d) => { d.dusme.on.kesik = true; }, S, 3)"), [])

    def test_once_guvenlik(self):
        r = self.adlar("ver(0, 1, (d) => { d.battery.kademe = 'don'; d.dusme.on.kesik = true; })")
        self.assertEqual(r, ["kenar", "pil_don"])

    def test_bayat_soz_soylenmez(self):
        """Başka söz okunurken koşul kalktıysa ya da çok beklediyse geçilir."""
        d = "(d) => { d.battery.kademe = 'don'; }"
        self.assertEqual(node(f"ver(0, 1, {d}, S, 3); ver(1, 5)"), [])
        self.assertEqual(node(f"ver(0, 6, {d}, S, 3); ver(6, 9, {d})"), [])

    def test_pil_bitince_yalniz_agiri(self):
        self.assertEqual(self.adlar("ver(0, 9, (d) => { d.battery = { kademe: 'dur', state: 'low' }; })"), ["pil_dur"])

    def test_yon_ve_hareket(self):
        self.assertEqual(node("ver(0, 5, (d) => { d.rearDist = .2; })"), [], "ileri giderken arka engel söylenmez")
        self.assertEqual(node("ver(0, 5, (d) => { d.frontDist = .2; d.speed = 0; d.throttle = 0; })"), [], "duran araçta söylenmez")
        self.assertEqual(node("ver(0, 5, (d) => { d.frontDist = null; })"), [], "ölçmeyen sensör engel sayılmaz")

    def test_garaj_modu(self):
        """Mod açılınca adını söyler; gözün duvarları engel diye okunmaz; bir şey yüzünden durursa söyler, sürücü durdurduysa susar."""
        g = "(d) => { d.gear = 'R'; d.speed = -.2; d.rearDist = .1; d.garaj = { mod: true, durum: 'yanasiyor', kod: null }; }"
        self.assertEqual(self.adlar(f"ver(0, 8, {g})"), ["garaj"])
        bitti = "(d) => {{ d.speed = 0; d.throttle = 0; d.garaj = {{ mod: false, durum: '{}', kod: '{}' }}; }}"
        self.assertEqual(self.adlar(f"ver(0, 8, {g}); ver(8, 12, {bitti.format('durdu', 'engel')})"), ["garaj", "garaj_durdu"])
        for a in (("durdu", "surucu"), ("iceride", "iceride")):
            self.assertEqual(self.adlar(f"ver(0, 8, {g}); ver(8, 12, {bitti.format(*a)})"), ["garaj"])

    def test_surulmeyen_arac_susar(self):
        for f in ("d.locked = true", "d.service = true", "d.nobet = { acik: true }", "d.power.state = 'off'"):
            self.assertEqual(node(f"ver(0, 5, (d) => {{ d.battery.kademe = 'dur'; {f}; }})"), [], f)

    def test_kapaliyken_susar_ve_acinca_dokulmez(self):
        d = "(d) => { d.battery.kademe = 'don'; }"
        self.assertEqual(node(f"ver(0, 5, {d}, {{ uyari: false, yaris: true }}); ver(5, 15, {d})"), [])

    def test_baglanti(self):
        self.assertEqual(self.adlar("ver(0, 5, (d) => { d.koruma.bag.kademe = 'kotu'; })"), ["bag_zayif"])
        self.assertEqual(node("ver(0, 5, (d) => { d.koruma.bag = { kademe: 'kotu', kol: true }; })"), [], "kol araca bağlıyken telefonun bağlantısı önemsizdir")
        k = "const x = k.koptu(5, S, 1); if (x) cikti.push([5, x.ad, x.kes, x.parca[0]])"
        self.assertEqual(node("ver(0, 5);" + k), [[5, "koptu", True, "Bağlantı koptu"]])
        self.assertEqual(node("ver(0, 5, (d) => { d.locked = true; });" + k), [], "sürülmüyorken kopma söylenmez")

    def test_viraj_kocu(self):
        """Öneri sayısı artınca bir kez; virajda, kapalıyken ve araç sürülmezken susar; geç kalan öneri söylenmez."""
        A = "{ uyari: true, yaris: true, koc: true }"
        koc = lambda n, v="false", ek="": f"(d) => {{ d.koc = {{ no: {n}, oneri: 'fren_erken', viraj: {v} }}; {ek} }}"      # noqa: E731
        bas = f"ver(0, 1, {koc(4)}, {A}); "
        self.assertEqual(self.adlar(bas), [], "sayfa açılınca eski öneri okunmaz")
        r = node(bas + f"ver(1, 5, {koc(5)}, {A})")
        self.assertEqual([(x[1], x[2], x[3]) for x in r], [("koc", False, "Daha erken fren yap")])
        self.assertEqual(self.adlar(f"ver(0, 1, {koc(4)}); ver(1, 5, {koc(5)})"), [], "ayrı anahtarı var, kapalı başlar")
        self.assertEqual(self.adlar(bas + f"ver(1, 2, {koc(5, 'true')}, {A}); ver(2, 5, {koc(5)}, {A})"), [])
        self.assertEqual(self.adlar(bas + f"ver(1, 5, {koc(5, ek='d.locked = true')}, {A})"), [])
        self.assertEqual(self.adlar(bas + f"ver(1, 3, {koc(5)}, {A}, 1); ver(3, 5, {koc(5)}, {A})"), [], "tur sözü uzadıysa öneri sonraki viraja kalmaz")

    def test_koc_virajda_ve_uyarida_kesilir(self):
        A = "{ uyari: true, yaris: true, koc: true }"
        bas = f"ver(0, 1, (d) => {{ d.koc = {{ no: 4 }}; }}, {A}); ver(1, 1.2, (d) => {{ d.koc = {{ no: 5, oneri: 'gaz_gec' }}; }}, {A}); "
        r = node(bas + f"ver(1.2, 3, (d) => {{ d.koc = {{ no: 5, viraj: true }}; }}, {A}, 1)")
        self.assertEqual([(x[1], x[2], x[3]) for x in r], [("koc", False, "Gazı daha geç aç"), ("sus", True, "")])
        r = node(bas + f"ver(1.2, 1.4, (d) => {{ d.koc = {{ no: 5 }}; d.dusme.on.kesik = true; }}, {A}, 1)")
        self.assertEqual((r[1][1], r[1][2]), ("kenar", True), "güvenlik uyarısı koçu keser")
        r = node(bas + f"ver(1.2, 3, (d) => {{ d.koc = {{ no: 5, viraj: true }}; }}, {A}, 3)")
        self.assertEqual(len(r), 1, "virajda okunan güvenlik uyarısı susturulmaz")

    def test_koc_sozleri_tam(self):
        import viraj_koc
        self.assertEqual(node("cikti.push(...Object.keys(ZSES.KOC))"), list(viraj_koc.ONERI))

    def test_eksik_alanlar(self):
        self.assertEqual(node("for (const d of [{}, { battery: null, koruma: null, isaret: null }]) k.oku(d, 0, S)"), [])


@unittest.skipUnless(NODE, "node yok")
class Muhendis(unittest.TestCase):
    def soz(self, tur, dk=None, s="S"):
        r = node(f"ver(0, 1); ver(1, 2, (d) => {{ d.isaret.tur = {json.dumps(tur)}; d.battery.minLeft = {json.dumps(dk)}; }}, {s})")
        return [x[3] for x in r]

    def test_cumleler(self):
        self.assertEqual(self.soz({"sayi": 1, "son": 42310, "fark": None, "turlar": [42310]}), ["İlk tur 42,3 saniye."])
        self.assertEqual(self.soz({"sayi": 2, "son": 43110, "fark": 800, "turlar": [42310, 43110]}, 5),
                         ["Tur 43,1 saniye. En iyiden 0,8 saniye yavaş. Pille yaklaşık 7 tur kaldı."])
        self.assertEqual(self.soz({"sayi": 2, "son": 72000, "fark": -400, "turlar": [72400, 72000]}, 1),
                         ["En iyi tur 1 dakika 12,0 saniye. Öncekinden 0,4 saniye hızlı. Pil bir tura daha yetmeyebilir."])
        self.assertEqual(self.soz({"sayi": 2, "son": 59970, "fark": 20, "turlar": [59950, 59970]}), ["Tur 1 dakika 0,0 saniye. En iyi turla aynı."])

    def test_baglaninca_eski_tur_okunmaz_ve_kapanir(self):
        t = "d.isaret.tur = { sayi: 4, son: 40000, fark: 100, turlar: [40000] }"
        self.assertEqual(node(f"ver(0, 5, (d) => {{ {t}; }})"), [])
        self.assertEqual(self.soz({"sayi": 1, "son": 42310, "fark": None, "turlar": [42310]}, None, "{ uyari: true, yaris: false }"), [])


@unittest.skipUnless(NODE, "node yok")
class Konusan(unittest.TestCase):
    def test_yalniz_internetsiz_ses(self):
        kod = (STATIK / "surus-ses.js").read_text(encoding="utf-8")
        i = kod.index("export function sesSec")
        f = kod[i + 7:kod.index("\n}", i) + 2]
        r = subprocess.run([NODE, "-e", f + """
const V = [{ lang: 'tr-TR', localService: false, default: true, n: 1 }, { lang: 'en-US', localService: true, n: 2 }, { lang: 'tr_TR', localService: true, n: 3 }];
console.log(JSON.stringify([sesSec(V, 'tr')?.n, sesSec(V, 'en')?.n, sesSec(V.slice(0, 1), 'tr'), sesSec([], 'tr')]))"""], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), [3, 2, None, None], r.stderr)


if __name__ == "__main__":
    unittest.main()
