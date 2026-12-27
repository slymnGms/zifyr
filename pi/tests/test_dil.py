# -*- coding: utf-8 -*-
"""İngilizce arayüz: eksik ve artık çeviri, değişkenler, sayı biçimi, sayfaların dil katmanı (node varsa).
Bir metin buraya takıldıysa: ingilizce.md. Çalıştır:  python3 -m unittest tests.test_dil"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI / "tools"))
sys.path.insert(0, str(PI))
import metin  # noqa: E402

NODE = shutil.which("node")
DEGISKEN = re.compile(r"\{(\d*)=?\}")
SAYFA = [*sorted((PI / "static").glob("*.html")), PI.parent / "surus.html"]


class Tablo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = metin.tablo()

    def test_degiskenler_iki_dilde_ayni(self):
        for tr, en in self.t:
            y = DEGISKEN.findall(en)
            if any(y):
                self.assertEqual(sorted(map(int, y)), list(range(tr.count("{}"))), tr)
            else:
                self.assertEqual(len(y), tr.count("{}"), tr)

    def test_anahtar_bir_kez_yazilir(self):
        k = [tr for tr, _ in self.t]
        self.assertEqual([x for x in set(k) if k.count(x) > 1], [])

    def test_artik_anahtar_yok(self):
        """Kaynaktan kalkan metnin çevirisi tabloda kalmasın."""
        self.assertEqual(metin.artik(), [])

    def test_ingilizcede_turkce_kalmaz(self):
        for tr, en in self.t:
            self.assertNotRegex(en.replace("Türkçe", ""), "[çğıöşüÇĞİÖŞÜ]", tr)
            self.assertTrue(en.strip(), tr)

    def test_adlar_ve_dugmeler_degismez(self):
        """Zifyr, STOP ve START çevrilmez; aracı kapatmak STOP'la karışmaz."""
        for tr, en in self.t:
            for ad in ("STOP", "START"):
                if ad in tr:
                    self.assertIn(ad, en, tr)
        d = dict(self.t)
        self.assertEqual(d["Kapat@arac"], "Shut down")
        self.assertEqual(d["Kapat"], "Close")


@unittest.skipUnless(NODE, "node yok")
class Kapsam(unittest.TestCase):
    def test_cevrilmemis_metin_yok(self):
        e = metin.eksik(metin.metinler())
        self.assertEqual(e, [], "İngilizcesi yok. static/dil-en.js'e ekle; telefonda hiç görünmüyorsa tools/dil-disi.txt'e yaz:\n" + "\n".join(f"  {t!r}  {y[0]}" for t, y in e))

    def test_unutulan_metin_yakalanir(self):
        """Sınamanın kendisi: Python, JS ve HTML'e eklenen yeni yazı bulunur; günlük, belge dizgisi ve yorum bulunmaz."""
        py = 'def f(n):\n    """Belge dizgisi çevrilmez."""\n    log.info("Günlük Türkçe kalır %s", n)\n    return f"Yepyeni bir uyarı: {n} düğme"\n'
        self.assertEqual([t for _, t in metin.py_dizgiler(py) if metin.metin_mi(t)], ["Yepyeni bir uyarı: {} düğme"])
        js = "// yorum: çevrilmez\nel.textContent = `Yepyeni ${n} şerit`; x('Beklenmeyen yazı');"
        self.assertEqual([t for _, t, _ in metin.js_dizgiler(js) if metin.metin_mi(t)], ["Yepyeni {} şerit", "Beklenmeyen yazı"])
        html = '<p>Yepyeni yazı</p><b aria-label="Gizli ad"></b><i translate="no">Dil</i>'
        self.assertEqual([t for _, t in metin.html_dizgiler(html)[0]], ["Yepyeni yazı", "Gizli ad"])
        yeni = {"Yepyeni bir uyarı: {} düğme": ["x.py:1"], "Yepyeni {} şerit": ["x.js:1"], "Beklenmeyen yazı": ["x.js:1"]}
        self.assertEqual([t for t, _ in metin.eksik(yeni)], list(yeni))

    def test_cevrilmeyen_turkce_gorunur(self):
        for t in ("Bu yazının çevirisi yok", "Garaj ile ilgili yepyeni bir şey"):
            self.assertEqual(metin.cevir([t]), [[t, False]])

    def test_sayi_tarih_ve_birim(self):
        d = {"1,5 m": "1.5 m", "%93": "93%", "12,36 V": "12.36 V", "24 Ara 2026": "24 Dec 2026", "14,2 km/sa": "14.2 km/h", "1.400 ile 1.600 µs": "1,400 to 1,600 µs"}
        self.assertEqual([y for y, _ in metin.cevir(list(d))], list(d.values()))

    def test_bilesik_metinler(self):
        """Pi'nin ve sayfanın parçalardan kurduğu metinler parça parça çevrilir."""
        d = {"Araca dokunulursa burada haber verir. Kayıtlar yalnız araçta durur. Pil %30 altına inince kapanır.":
             "If someone touches the car, it alerts you here. Recordings stay on the car. Turns off when the battery drops below 30%.",
             "Motor ve motor sürücüsü sıcaklığı ölçülmüyor: ısınınca güç kendiliğinden kısılmaz": "Motor and ESC temperature isn’t measured: power isn’t reduced by itself when it gets hot",
             "0 / 10 km · 0 / 60 gün. Son: kayıt yok.": "0 / 10 km · 0 / 60 days. Last: no record.",
             "Hız 2": "Speed 2", "Hız 3, en çok 16 km/sa": "Speed 3, top 16 km/h", "Nöbet, 1 yeni olay": "Sentry, 1 new event", "STOP": "STOP", "START": "START"}
        self.assertEqual([y for y, _ in metin.cevir(list(d))], list(d.values()))

    def test_ariza_kodlari(self):
        """Telefon kart adlarını kendi değiştirir (surus-tani.js dil()); değişmiş hâlleri de çevrilmeli."""
        s = (PI / "static/surus-tani.js").read_text(encoding="utf-8")
        f = re.search(r"^(?:export )?const dil = .*?;$|^(?:export )?function dil\(.*?^}$", s, re.S | re.M)
        self.assertIsNotNone(f, "surus-tani.js'te dil() bulunamadı")
        src = (PI / "zifyr.py").read_text(encoding="utf-8")
        import ast
        tablo = next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "DTC_TABLE")
        metinler = sorted({x for v in tablo.values() for x in (v if isinstance(v, (tuple, list)) else [v]) if isinstance(x, str) and len(x) > 3})
        self.assertGreater(len(metinler), 40)
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", encoding="utf-8") as g:
            g.write(f.group().replace("export ", "") + "\nconsole.log(JSON.stringify(" + json.dumps(metinler, ensure_ascii=False) + ".map((x) => dil(x))));")
            g.flush()
            degisen = json.loads(subprocess.run([NODE, g.name], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([t for t, (_, ok) in zip(degisen, metin.cevir(degisen)) if not ok], [])


class Sayfalar(unittest.TestCase):
    def test_her_sayfa_dil_katmanini_once_yukler(self):
        """dil.js eşzamanlı ve modüllerden önce: ekran önce Türkçe görünüp sonra değişmesin."""
        self.assertGreater(len(SAYFA), 8)
        for f in SAYFA:
            s = f.read_text(encoding="utf-8")
            m = re.search(r'<script src="[^"]*dil\.js"></script>', s)
            self.assertIsNotNone(m, f.name)
            self.assertLess(m.start(), s.index("</head>"), f.name)
            self.assertRegex(s, r'<html lang="tr"', f.name)
            ilk = s.find("<script")
            self.assertEqual(ilk, m.start(), f"{f.name}: dil.js ilk betik olmalı")

    def test_giris_yapmadan_da_acilir(self):
        import yetki
        self.assertLessEqual({"dil.js", "dil-en.js", "basma.js"}, yetki.HERKES_DOSYA)

    def test_takvim_iki_dilde(self):
        import koruma_pil
        for ne in ("dolu", "bos"):
            self.assertIn("SUMMARY:Zifyr: pile bak", koruma_pil.takvim(ne, 1798100000))
            en = koruma_pil.takvim(ne, 1798100000, "en")
            self.assertIn("SUMMARY:Zifyr: check the battery", en)
            self.assertNotRegex(en, "[çğıöşüÇĞİÖŞÜ]")
            self.assertTrue(all(len(x.encode()) <= 75 for x in en.split("\r\n")))


class Basma(unittest.TestCase):
    """Basma tepkisi tek yerdedir (basma-tepkisi.md): her sayfa basma.js'i yükler, kimse kendi :active küçülmesini yazmaz."""
    def test_her_sayfa_yukler(self):
        for f in SAYFA:
            self.assertRegex(f.read_text(encoding="utf-8"), r'<script src="[^"]*basma\.js"></script>', f.name)

    def test_ikinci_bir_tepki_yok(self):
        for f in [*(PI / "static").glob("*.css"), *(PI / "static").glob("*.js"), *SAYFA]:
            self.assertNotRegex(f.read_text(encoding="utf-8"), r":active[^{}]*\{[^}]*scale", f.name)

    def test_arac_basili_tutunca_kapanir(self):
        """Kapatma tek dokunuşa düşmesin: tıklama değil "tutuldu" olayı dinlenir."""
        s = (PI / "static/index.html").read_text(encoding="utf-8")
        d = re.findall(r"<button[^>]*ortBas[^>]*>", s)
        self.assertEqual(len(d), 4)                          # dikey ve yatay; Zifyr'in yerleşimi ve öteki araçlarınki (panel/sade_parca.py)
        for x in d:
            self.assertIn('data-basili="800"', x)
            self.assertNotIn("onClick", x)


if __name__ == "__main__":
    unittest.main()
