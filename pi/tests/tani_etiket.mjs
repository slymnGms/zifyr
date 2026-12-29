// Zifyr Tanı'nın 3B etiketlerini gerçek Chrome'da ölçer: üst üste binen, ekrandan taşan, düğmelerin üstüne gelen, okunamayan etiket sayısı.
//   node tests/tani_etiket.mjs KLASÖR [tam|genis] [resim=ÇIKTI]      KLASÖR: tools/tani_site.py'nin yazdığı araçsız sürüm. tam (1 dk): sık açılar, iki dil. genis: üç yakınlık da
// Son satır JSON'dur; test_tani_etiket.py okur. Çizim kapatılır, yalnız yerleşim koşar: hızlıdır, ekran kartı istemez.
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { createReadStream, existsSync, mkdtempSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os'; import { extname, join, resolve } from 'node:path';

const KOK = resolve(process.argv[2]), GENIS = process.argv.includes('genis') ? 2 : process.argv.includes('tam') ? 1 : 0, RESIM = process.argv.find((a) => a.startsWith('resim='))?.slice(6);
const pw = join(homedir(), 'Library/Caches/ms-playwright'), CHROME = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium',
  ...(existsSync(pw) ? readdirSync(pw).flatMap((d) => [join(pw, d, 'chrome-headless-shell-mac-arm64/chrome-headless-shell')]) : [])].find((f) => f && existsSync(f));
if (!CHROME) { console.log('ATLANDI'); process.exit(0); }
/* 320–430 dikey telefon, yatay telefon, tablet, masaüstü. Yükseklik uygulamadaki gibidir: üst çubuk ve çentik sayfanın dışında kalır */
const EKRAN = { t320: [320, 568], t375: [375, 667], t393: [393, 762], t430: [430, 840], yatay: [852, 331], yatayK: [667, 331], tablet: [820, 1180], tabletY: [1180, 820], masa: [1440, 900] };
const TUR = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary' };
const su = createServer((q, r) => { const f = join(KOK, decodeURIComponent(q.url.split('?')[0])); if (!f.startsWith(KOK) || !existsSync(f) || statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': TUR[extname(f)] || 'application/octet-stream' }); createReadStream(f).pipe(r); }).listen(0, '127.0.0.1');
await new Promise((t) => su.on('listening', t));
const prof = mkdtempSync(join(tmpdir(), 'zt-')), c = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${prof}`, '--no-first-run', '--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--hide-scrollbars', '--enable-unsafe-swiftshader', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] }), bekle = (ms) => new Promise((r) => setTimeout(r, ms));

/* Sayfanın içinde koşar. Kutu: yazının kendisi (dokunma alanı değil) */
function icerde(GENIS) {
  const s = window.__sahne, A = [60, 30, 10][GENIS], BAKIS = [[40, 30], [0, 12], [90, 8], [180, 14], [0, 88]], ACI = [...BAKIS, ...[-4, 12, 30, 60, 89].flatMap((e) => Array.from({ length: 360 / A }, (_, i) => [i * A + 5, e]))];
  const KAT = [['park', 'guc'], ['park'], ['zemin'], ['kamera'], ['teker'], ['ivme'], ['guc'], ['isi'], ['can'], ['ag'], ['islemci'], ['isik'], ['park', 'isi'], ['park', 'kamera', 'teker'], ['park', 'can', 'zemin'], ['park', 'zemin', 'kamera', 'teker', 'ivme', 'guc', 'isi', 'can', 'ag', 'islemci', 'isik']];
  if (!GENIS) KAT.splice(1, KAT.length - 2, ['park'], ['isi'], ['park', 'isi'], ['park', 'can', 'zemin']);
  const R = (n) => { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect(); }, kes = (a, b, p = 0) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > p && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > p, gorunur = (n) => n && !n.hidden && getComputedStyle(n).visibility !== 'hidden' && getComputedStyle(n).display !== 'none' && n.offsetWidth;
  return { s, KAT, ACI, R, kes, gorunur };
}
const OLC = `async (GENIS) => {
  const { s, KAT, ACI, R, kes, gorunur } = (${icerde})(GENIS), T = { kare: 0, etiket: 0, ustuste: 0, enKotuKare: 0, park: 0, tasan: 0, dugme: 0, stop: 0, dokunma: 0, kucuk: 0, hedef: 0, eksik: 0, orn: {} }, { PARCALAR, PARCA } = await import('/s/tani-parca.js');
  s.r.render = () => {}; s.kirlet = () => {}; const etiketle = s.etiketle.bind(s); let izin = false; s.etiketle = function (L) { if (izin || L === s.L) etiketle(L); };      // sayfanın kendi çizimi araya girmesin
  const D = window.__D, yer = s.yer.getBoundingClientRect(), stop = document.getElementById('dur').getBoundingClientRect();
  const not = (k, x) => { (T.orn[k] ||= []).length < 4 && T.orn[k].push(x); };
  /* Değerler: olağan, uyarı, en uzun */
  const DEGER = { olagan: (p, u) => [p ? 'boş' : u === 'guc' ? '11,8 V' : '42 °C', 'iyi'], uyari: (p, u) => [p ? 'arıza' : '92 °C', 'kritik'], uzun: (p, u, n) => [p ? (u === 'park.F2' ? '143' : 'arıza') : n > 1 ? '−120,5 A · 100 °C' : /^kamera/.test(u) ? 'görüntü gelmiyor' : /^(hat5v|direksiyon)/.test(u) ? 'ölçülmüyor' : /^fan/.test(u) ? '12000 dev/dk' : u === 'teker' ? '−120,5 km/sa' : '−120,5 A', 'uyari'] };
  for (const K of KAT) for (const ad in DEGER) {
    s.katmanlar = new Set(K); const L = PARCALAR.filter((p) => p.katman.some((k) => K.includes(k))).map((p) => { const [d, h] = DEGER[ad](p.id.startsWith('park.'), p.id, p.katman.filter((k) => K.includes(k)).length); return { id: p.id, kisa: p.kisa, ad: p.ad, deger: d, durum: h, durumYazi: '' }; });
    izin = true; s.etiketle(L); izin = false; await new Promise((r) => setTimeout(r, 0)); s.guncel(s.o, s.ekBilgi || {});
    for (const grup of s.dar && K.includes('park') ? [null, 'grup.on', 'grup.sag', 'grup.arka', 'grup.sol'] : [null]) { if (s.grupAc) { s.grupAc(grup); await new Promise((r) => setTimeout(r, 0)); }
    for (const [y, e] of ACI) for (const kat of (GENIS === 2 ? [1, 0.5, 2] : [1])) {
      s.hedef = null; s.yon = y; s.egim = e; s.kat = kat; s.kareCiz(performance.now()); T.kare++;
      const B = []; for (const [id, q] of s.E) { if (!gorunur(q.el)) continue; const a = R(q.el.firstChild), b = R(q.el.lastChild), k = { left: Math.min(a.width ? a.left : 1e9, b.left), right: Math.max(a.width ? a.right : -1e9, b.right), top: a.height ? Math.min(a.top, b.top) : b.top, bottom: Math.max(a.bottom, b.bottom) }; B.push({ id, k, h: q.el.getBoundingClientRect(), t: q.el.textContent }); }
      const uye = (id) => (id === 'ozet' ? [] : id.startsWith('grup.') ? { on: ['F1', 'F2', 'F3', 'F4'], sag: ['SFR', 'SRR'], arka: ['R1', 'R2', 'R3', 'R4'], sol: ['SFL', 'SRL'] }[id.slice(5)] : [id]), gor = B.flatMap((b) => uye(b.id)), gizli = s.gizli || [], eksik = L.length - new Set([...gor, ...(B.some((b) => b.id === 'ozet') ? gizli : [])]).size; if (gizli.length && K.length <= 2) { T.listede = Math.max(T.listede || 0, gizli.length); T.listedeKare = (T.listedeKare || 0) + 1; const q = [K.join(), ad, grup, gizli.length].join(' '); (T.dok ||= {})[q] = (T.dok[q] || 0) + 1; not('listede', [K.join(), ad, y, e, kat, gizli.length]); } if (K.length <= 2 && gizli.some((g) => g.startsWith('park.'))) T.parkGizli = (T.parkGizli || 0) + 1; if (eksik) { T.eksik += eksik; not('eksik', [K.join(), y, e, kat, eksik]); }
      const D2 = [...document.querySelectorAll('#arac-dugme button, #isaret > *, #sahne .ozet')].filter(gorunur).map((n) => n.getBoundingClientRect()), im = R(document.getElementById('isaret')); if (im.width) D2.push(im);
      T.etiket += B.length; let bu = 0;
      for (let i = 0; i < B.length; i++) {
        const a = B[i]; if (a.k.left < yer.left - 0.5 || a.k.right > yer.right + 0.5 || a.k.top < yer.top - 0.5 || a.k.bottom > yer.bottom + 0.5) { T.tasan++; not('tasan', [K.join(), ad, y, e, kat, a.id]); }
        if (kes(a.k, stop)) T.stop++; if (D2.some((r) => kes(a.k, r))) { T.dugme++; not('dugme', [K.join(), ad, y, e, kat, a.id]); }
        if (a.h.width < 43.5 || a.h.height < 43.5) { T.hedef++; not('hedef', [a.id, a.h.width, a.h.height]); }
        for (let j = i + 1; j < B.length; j++) { const b = B[j]; if (kes(a.k, b.k)) { bu++; if (a.id.startsWith('park.') && b.id.startsWith('park.')) T.park++; not('ustuste', [K.join(), ad, y, e, kat, a.id, b.id, a.t, b.t, [a.k.left, a.k.right, a.k.top, a.k.bottom, b.k.left, b.k.right, b.k.top, b.k.bottom].map(Math.round).join()]); } if (kes(a.h, b.h, 1)) T.dokunma++; }
      }
      T.ustuste += bu; if (bu) T.enKotuKare = Math.max(T.enKotuKare, bu); if (bu) T.kotuKare = (T.kotuKare || 0) + 1;
    } }
  }
  for (const n of document.querySelectorAll('.etk small, .etk b')) T.kucuk = Math.min(T.kucuk || 99, parseFloat(getComputedStyle(n).fontSize));
  /* Titreme: araç 1 derece dönerken etiketin yeri sıçramaz */
  T.sicrama = 0; T.enSicrama = 0; for (const K of [['park', 'guc'], ['park'], ['isi']]) { s.katmanlar = new Set(K); s.grupAc?.(null); izin = true; s.etiketle(PARCALAR.filter((p) => p.katman.some((k) => K.includes(k))).map((p) => ({ id: p.id, kisa: p.kisa, ad: p.ad, deger: p.id.startsWith('park.') ? '120' : '11,8 V', durum: 'iyi', durumYazi: '' }))); izin = false; await new Promise((r) => setTimeout(r, 0));
    const yer2 = () => new Map([...s.E].filter(([, q]) => gorunur(q.el)).map(([id, q]) => { const r = q.el.getBoundingClientRect(); return [id, [r.x + r.width / 2, r.y]]; })); let o = null;
    for (let y = 0; y <= 360; y++) { s.yon = y; s.egim = 30; s.kat = 1; s.kareCiz(performance.now()); const n = yer2(); if (o) for (const [id, p] of n) { const q = o.get(id); if (!q) continue; const u = Math.hypot(p[0] - q[0], p[1] - q[1]); if (u > 24) T.sicrama++; T.enSicrama = Math.max(T.enSicrama, Math.round(u)); } o = n; } }
  return T;
}`;
/* Etiketlerin dışında: her katman ve her parça açıkken kesilen, üst üste binen ya da ekrandan taşan yazı */
const SAYFA = `async (GENIS) => {
  const H = new Set(), bekle = () => new Promise((r) => setTimeout(r, 30)), R = (n) => { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect(); }, kes = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 3;      // satır kutuları harften yüksektir
  const bak = (yer) => {
    if (document.documentElement.scrollWidth > innerWidth || document.body.scrollHeight > innerHeight) H.add(yer + ': sayfa taşıyor');
    for (const b of document.querySelectorAll('#arac-dugme button, #kip button, #zaman button, header :is(button, a, h1)')) { if (!b.offsetWidth) continue; const r = b.getBoundingClientRect(); if (r.left < -0.5 || r.right > innerWidth + 0.5 || r.top < -0.5 || r.bottom > innerHeight + 0.5) H.add(yer + ': düğme dışarıda ' + (b.getAttribute('aria-label') || b.textContent)); if (r.height < 43.5 && b.tagName !== 'H1') H.add(yer + ': alçak düğme ' + b.textContent); }
    const ust = [...document.querySelectorAll('header > *, #kip button > span, #arac-dugme button, #zaman > *')].filter((n) => n.offsetWidth && n.id !== 'kip').map((n) => [n, R(n)]); ust.forEach(([a, p], i) => ust.slice(i + 1).forEach(([b, q]) => { if (!a.contains(b) && kes(p, q)) H.add(yer + ': üst üste ' + a.textContent.slice(0, 20) + ' / ' + b.textContent.slice(0, 20)); }));
    for (const b of document.querySelectorAll('#katman button')) { const a = b.querySelector('span'), k = a.getBoundingClientRect(), t = R(a.firstChild), n = document.getElementById('katman').getBoundingClientRect(); if (t.right > k.right + 1 || (innerWidth > innerHeight && k.right > n.right + 1)) H.add(yer + ': katman adı kesik ' + a.firstChild.textContent); }
    const y = document.getElementById('yan'); if (y.scrollWidth > y.clientWidth + 1) H.add(yer + ': ayrıntı yana taşıyor'); for (const s of y.querySelectorAll('.sat')) { const a = R(s.children[0]), b = R(s.children[1]), k = s.getBoundingClientRect(); if (kes(a, b)) H.add(yer + ': satır üst üste ' + s.children[0].textContent + ' | ' + s.children[1].textContent + ' | ' + s.children[1].className + [a.left, a.right, b.left, b.right, a.top, a.bottom, b.top, b.bottom].map(Math.round)); if (Math.max(a.right, b.right) > k.right + 1 || Math.max(a.bottom, b.bottom) > k.bottom + 1) H.add(yer + ': satır taşıyor ' + s.children[0].textContent); }
  };
  await new Promise((r) => setTimeout(r, 300)); const d = [...document.querySelectorAll('#katman button')]; bak('açılış');
  for (let i = 0; i < d.length; i++) { for (const x of d) if ((x.getAttribute('aria-pressed') === 'true') !== (x === d[i])) x.click(); await bekle(); await bekle(); bak(d[i].querySelector('span').firstChild.textContent); for (let j = 0, n = document.querySelectorAll('#yan .sat').length; j < n; j++) { const s = document.querySelectorAll('#yan .sat')[j]; if (!s || i > 6 || (!GENIS && j)) break; const ad = s.children[0].textContent; s.click(); await bekle(); bak(ad); const g = document.querySelector('#yan .bas button'); g?.click(); await bekle(); } }
  return [...H];
}`;
let kod = 0;
try {
  const uc = await new Promise((r, x) => { let b = ''; c.stderr.on('data', (d) => { b += d; const m = b.match(/ws:\/\/[^\s]+/); if (m) r(m[0]); }); setTimeout(() => x(new Error('Chrome açılmadı')), 20000); }), port = new URL(uc).port, SONUC = {};
  const is = async (ad, dil) => {
    const t0 = performance.now(), sn = {}, isaretle = (k) => { sn[k] = Math.round(performance.now() - t0); };
    const [w, h] = EKRAN[ad], t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json(), ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
    let id = 0; const bek = {}, sorun = []; ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) bek[m.id](m); else if (m.method === 'Runtime.exceptionThrown') sorun.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
    const cdp = (method, params = {}) => new Promise((r, x) => { bek[++id] = (m) => (m.error ? x(new Error(m.error.message)) : r(m.result)); ws.send(JSON.stringify({ id, method, params })); }), js = async (e) => { const r = await cdp('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
    await cdp('Runtime.enable'); await cdp('Page.enable'); await cdp('Emulation.setFocusEmulationEnabled', { enabled: true }); await cdp('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: RESIM ? 2 : 1, mobile: w < 768 || h < 500 }); await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    if (ad === 'yatay') await cdp('Emulation.setSafeAreaInsetsOverride', { insets: { left: 62, right: 62, bottom: 20 } });      // çentikli telefon yan
    await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.setItem('zifyr-dil', '${dil}'); localStorage.removeItem('zifyr-tani-katman') } catch {}` });
    /* İki dil iki ayrı adreste: sekmeler aynı saklama alanını paylaşsa dil birbirine geçerdi */
    /* Sayfanın kendi sahnesi: modülün sınıfından yakalanır, üretim koduna sınama kancası girmez */
    await cdp('Page.navigate', { url: `http://${dil === 'en' ? 'localhost' : '127.0.0.1'}:${su.address().port}/index.html${w < 768 || h < 500 ? '?uygulama' : ''}` });
    await js(`(async () => { for (let i = 0; i < 100 && !document.getElementById('sahne'); i++) await new Promise((r) => setTimeout(r, 20)); const { Sahne } = await import('/s/tani-sahne.js'), g = Sahne.prototype.guncel; Sahne.prototype.guncel = function (...a) { window.__sahne = this; return g.apply(this, a); };
      for (let i = 0; i < 600 && !(window.__sahne?.hazir && window.__sahne.E.size); i++) await new Promise((r) => setTimeout(r, 25)); if (!window.__sahne?.hazir) throw new Error('sahne açılmadı'); })()`);
    if (RESIM) for (const [a, y, e, grup, kat] of [['capraz', 40, 30, null, 'park,guc'], ['on', 0, 12, 'grup.on', 'park,guc'], ['yan', 90, 8, 'grup.sol', 'park,guc'], ['arka', 180, 14, 'grup.arka', 'park,guc'], ['ust', 0, 88, null, 'park'], ['isi', 40, 30, null, 'isi'], ['hepsi', 40, 30, 'grup.on', 'park,zemin,kamera,teker,ivme,guc,isi,can,ag,islemci,isik']]) {
      await js(`(async () => { const L = '${kat}'.split(','), D = [...document.querySelectorAll('#katman button')], K = ['park', 'zemin', 'kamera', 'teker', 'ivme', 'guc', 'isi', 'can', 'ag', 'islemci', 'isik', 'ariza']; D.forEach((b, i) => { if ((b.getAttribute('aria-pressed') === 'true') !== L.includes(K[i])) b.click(); }); const s = window.__sahne; s.yon = ${y}; s.egim = ${e}; s.kat = 1; s.grupAc?.(${JSON.stringify(grup)}); s.kirlet(); })()`); await bekle(500); writeFileSync(join(RESIM, `${ad}-${dil}-${a}.png`), Buffer.from((await cdp('Page.captureScreenshot')).data, 'base64')); }
    isaretle('acildi'); const sayfa = await js(`(${SAYFA})(${GENIS})`);
    isaretle('sayfa'); const r = await js(`(${OLC})(${GENIS})`); isaretle('bitti'); r.sn = sn; r.sayfa = sayfa; if (sorun.length) r.sorun = sorun; SONUC[ad + '-' + dil] = r; ws.close(); await fetch(`http://127.0.0.1:${port}/json/close/${t.id}`);
  };
  const IS = Object.keys(EKRAN).flatMap((a, i) => ((GENIS && i < 5) || GENIS === 2 ? ['tr', 'en'] : [i % 2 ? 'tr' : 'en']).map((d) => [a, d])); await Promise.all(Array.from({ length: 5 }, async () => { for (let x; (x = IS.shift());) await is(...x); }));
  console.log(JSON.stringify(SONUC));
} catch (e) { console.error(e); kod = 1; } finally { c.kill(); su.close(); await bekle(300); try { rmSync(prof, { recursive: true, force: true }); } catch { /* Chrome kapanıyor */ } }
process.exit(kod);
