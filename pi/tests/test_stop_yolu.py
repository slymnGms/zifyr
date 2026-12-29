# -*- coding: utf-8 -*-
"""STOP'un sürüş ekranından araca gidişi (static/surus-dur.js): soket kopukken de POST /api/dur gider, araç doğrulamadan "kilitli" yazmaz,
START'tan sonra eski deneme yinelenmez.  python3 -m unittest tests.test_stop_yolu"""
import asyncio
import json
import re
import shutil
import subprocess
import unittest

from tests.test_misafir_web import PI, Web as _Web
from pathlib import Path

PI = Path(PI)
NODE = shutil.which("node")
S = (PI / "static/surus.js").read_text(encoding="utf-8")
MODUL = (PI / "static/surus-dur.js").as_uri()


def kur():
    """surus.js'in kendi kodu: Durdurma'nın kuruluşu ve aracın kilit, güç, yollama işlevleri."""
    al = lambda d: re.search(d, S, re.M).group(1)                                             # noqa: E731
    yeni, kilit, guc, gonder = al(r"this\.durma = (new Durdurma\(\{.*?setState\(\{\}\) \}\));"), al(r"^  (kilit\(v\) \{ this\.dokundu.*\})$"), al(r"^  (guc\(ac\) \{ this\.dokundu.*\})$"), al(r"^  (gonder\(o\) \{ if \(this\.ws.*\})$")
    return f"""import {{ Durdurma }} from {json.dumps(MODUL)};
      const L = [], uyg = {{ state: {{ dur: false }}, setState(o) {{ Object.assign(this.state, o); }} }};
      const arac = {{ {kilit}, {guc}, {gonder}, bagla() {{ this.durma = {yeni}; }} }};"""


def node(kod):
    r = subprocess.run([NODE, "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


# Sahte saat ve sahte ağ: istekler elle yanıtlanır
SAHTE = """let T = 0; const Q = [], bit = async () => { for (let i = 0; i < 12; i++) await null; };
  globalThis.setTimeout = (f, ms = 0) => { const x = { f, t: T + ms }; Q.push(x); return x; }; globalThis.clearTimeout = (x) => { const i = Q.indexOf(x); if (i >= 0) Q.splice(i, 1); };
  const ilerle = async (ms) => { const son = T + ms; await bit(); for (;;) { Q.sort((a, b) => a.t - b.t); if (!Q.length || Q[0].t > son) break; const x = Q.shift(); T = x.t; x.f(); await bit(); } T = son; };
  Object.defineProperty(globalThis, 'performance', { value: { now: () => T }, configurable: true });
  const I = []; globalThis.fetch = (yol, a) => new Promise((ok, no) => { const x = { yol, a, t: T, ok: (k = 200) => ok({ ok: k === 200 }), no: () => no(new TypeError('ag')) }; I.push(x); a.signal.addEventListener('abort', () => { x.kesik = true; x.no(); }); });"""


@unittest.skipUnless(NODE, "node yok")
class Kural(unittest.TestCase):
    def dene(self, kod):
        return node(kur() + SAHTE + "arac.bagla(); const W = []; arac.son = { locked: false }; T = 5000;" + kod)

    def test_soket_kopukken_istek_gider_onay_gelmeden_kilitli_yazmaz(self):
        r = self.dene("""arac.ws = { readyState: 3, send: (m) => W.push(m) }; arac.kilit(true);
          const once = [I.length, I[0].yol, I[0].a.method, I[0].a.keepalive, uyg.state.dur, arac.son.locked, arac.durma.yazi, arac.durma.bekler]; I[0].ok(); await bit();
          console.log(JSON.stringify([once, uyg.state.dur, arac.son.locked, arac.durma.bekler, W.length]));""")
        self.assertEqual(r, [[1, "/api/dur", "POST", True, False, False, "STOP yollanıyor", True], True, True, False, 0])

    def test_acik_sokette_iki_yoldan_da_gider(self):
        r = self.dene("""arac.ws = { readyState: 1, send: (m) => W.push(JSON.parse(m)) }; arac.kilit(true); const n = [W.length, I.length];
          arac.durma.telemetri(false); const a = arac.durma.bekler; arac.durma.telemetri(true); await ilerle(9000); console.log(JSON.stringify([W[0], n, a, uyg.state.dur, I.length]));""")
        self.assertEqual(r, [{"type": "lock", "on": True}, [1, 1], True, True, 1])      # doğrulanınca yineleme biter

    def test_ulasmazsa_soyler_ve_yineler(self):
        """Yanıt vermeyen ve reddeden ağ. 200 dışındaki yanıt (403) da onay değildir. Yineleme sınırlıdır."""
        for yanit in ("", "x.no();", "x.ok(403);"):
            r = self.dene("""const f0 = fetch; globalThis.fetch = (...a) => { const p = f0(...a), x = I.at(-1); YANIT return p; }; arac.kilit(true); await ilerle(4600);
              const a = [arac.durma.uyari, uyg.state.dur, arac.durma.bekler, I.length >= 3]; await ilerle(120000); const n = I.length; await ilerle(120000); const b = [n, I.length];
              arac.kilit(true); I.at(-1).ok(); await bit(); console.log(JSON.stringify([a, b, I.length, uyg.state.dur, arac.durma.uyari]));""".replace("YANIT", yanit))
            self.assertEqual(r[:2], [["STOP iletilemedi, yeniden bas", False, True, True], [20, 20]], yanit)
            if not yanit:
                self.assertEqual(r[2:], [21, True, ""])      # yeniden basınca baştan

    def test_start_eski_stopu_gecersiz_kilar(self):
        """START'tan sonra: yoldaki istek kesilir, yenisi gitmez, geç gelen 200 ekranı yeniden kilitlemez. Hiçbir yineleme kilidi açmaz."""
        r = self.dene("""arac.ws = { readyState: 1, send: (m) => W.push(JSON.parse(m)) }; arac.kilit(true); await ilerle(1600); const n = I.length; arac.kilit(false); const w = W.length, k = I.every((x) => x.kesik);
          I[0].ok(); await ilerle(60000); console.log(JSON.stringify([n, k, I.length, W.length - w, uyg.state.dur, arac.durma.bekler, W.map((m) => m.on)]));""")
        self.assertEqual(r, [2, True, 2, 0, False, False, [True, True, False]])

    def test_starttan_sonraki_stop_eski_telemetriyle_dogrulanmaz(self):
        r = self.dene("""arac.kilit(false); arac.kilit(true); arac.durma.telemetri(true); const a = arac.durma.bekler; await ilerle(1100); arac.durma.telemetri(true); console.log(JSON.stringify([a, arac.durma.bekler]));""")
        self.assertEqual(r, [True, False])

    def test_ekran(self):
        self.assertIn("!!this.arka.durma?.bekler; if (kapali) g = d = 0;", S)                     # yanıt beklerken gaz sıfır
        self.assertRegex(S, r"if \(k === 'Space' && s\.ekran === 'kopuk'\) \{ u\.durdur\(\); return; \}")
        h = (PI / "static/index.html").read_text(encoding="utf-8")
        self.assertEqual(h.count('onPointerDown="{{ kp.down }}"'), 2)                              # "ulaşılamıyor" ekranında da STOP, dikey ve yatay


@unittest.skipUnless(NODE, "node yok")
class Gercek(_Web):
    """Gerçek sunucu, kopuk soket: STOP'a basılınca araç kilitlenir."""

    async def bas(self, kok):
        kod = kur() + f"""const f0 = fetch; globalThis.fetch = (y, a) => f0({json.dumps(kok)} + y, a); arac.ws = {{ readyState: 3, send() {{ throw new Error('soket kopuk'); }} }}; arac.bagla(); arac.son = {{ locked: false }};
          arac.kilit(true); const t = Date.now(); while (arac.durma.hal === 'yollaniyor' && Date.now() - t < 8000) await new Promise((r) => setTimeout(r, 20));
          console.log(JSON.stringify([uyg.state.dur, arac.durma.uyari])); process.exit(0);"""
        return await asyncio.get_running_loop().run_in_executor(None, node, kod)

    async def test_arac_kilitlenir(self):
        self.p.set_lock(False)
        self.assertFalse(self.p.locked)
        self.assertEqual(await self.bas(self.kok), [True, ""])
        self.assertTrue(self.p.locked)

    async def test_araca_ulasilamazsa_kilitli_yazmaz(self):
        self.p.set_lock(False)
        self.assertEqual(await self.bas("http://127.0.0.1:1"), [False, "STOP iletilemedi, yeniden bas"])
        self.assertFalse(self.p.locked)


for _ad in [a for a in dir(_Web) if a.startswith("test_")]:      # taban sınıfın kendi testleri burada yinelenmez
    setattr(Gercek, _ad, None)
del _Web

if __name__ == "__main__":
    unittest.main()
