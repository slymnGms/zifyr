/* Zifyr pit ekranı: kenardaki telefon ya da tablet aracı yalnız izler. Araçta kural: pi/izle.py. Buradan giden tek ileti STOP'tur.
   Çizgiler bu ekran açıldığından beri olanı gösterir (en çok 10 dakika, saniyede bir örnek). */
const $ = (i) => document.getElementById(i), tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
const sn = (ms) => { const s = Math.max(0, ms) / 1000, d = Math.floor(s / 60); return d ? `${d}:${tr(s - d * 60, 1).padStart(4, '0')}` : tr(s, 1); };
const tam = (ms) => { const s = ms / 1000, d = Math.floor(s / 60); return d ? `${d}:${tr(s - d * 60, 2).padStart(5, '0')}` : tr(s, 2); };
const yaz = (e, y) => { if (e.textContent !== y) e.textContent = y; };
const PENCERE = 600, PIT = { cagrildi: 'Pite çağrıldı', yaklasiyor: 'Pite giriyor', dolum: 'Pitte duruyor', tamam: 'Pitten çıkabilir' };
let ws, m = null, geldi = 0, bekle = 500, bitti = false, ornek = [], yol = [], sonOrnek = 0;

const CIZGI = [
  { ad: 'Hız', birim: 'km/sa', al: (x) => x.hiz, hane: 1, alt: 0, en: 10, yok: 'Bu araçta hız ölçülmüyor' },
  { ad: 'Pil', birim: '%', al: (x) => x.pil?.pct, hane: 0, alt: 0, en: 100, yok: 'Pil ölçülmüyor', uyar: (x) => x.pil && x.pil.state !== 'ok', not: (x) => [x.pil.minLeft != null && `yaklaşık ${x.pil.minLeft} dk`, x.pil.a != null && `akım ${tr(x.pil.a)} A`].filter(Boolean).join(' · ') },
  { ad: 'Motor sıcaklığı', birim: '°C', al: (x) => x.isi.motor, hane: 0, alt: 20, en: 80, yok: 'Motor sıcaklık sensörü takılı değil', uyar: (x) => x.isi.motor >= 80 },
  { ad: 'Bilgisayar sıcaklığı', birim: '°C', al: (x) => x.isi.pi, hane: 0, alt: 20, en: 80, yok: 'Ölçüm yok', uyar: (x) => x.isi.pi >= 80 },
];
for (const c of CIZGI) {
  const e = c.e = document.createElement('div'); e.className = 'cizgi';
  e.innerHTML = '<h2></h2><output>–</output><svg viewBox="0 0 300 72" preserveAspectRatio="none" role="img"><line x1="0" x2="300" y1="71" y2="71" vector-effect="non-scaling-stroke"></line><path vector-effect="non-scaling-stroke"></path></svg><p hidden></p>';
  yaz(e.querySelector('h2'), c.ad); e.querySelector('svg').setAttribute('aria-label', c.ad); $('cizgiler').append(e);
}

function cizgi(c) {
  const v = c.al(m), e = c.e, svg = e.querySelector('svg'), p = e.querySelector('p');
  yaz(e.querySelector('output'), v == null ? '–' : c.birim === '%' ? `%${Math.round(v)}` : `${tr(v, c.hane)} ${c.birim}`);
  e.classList.toggle('uyari', v != null && !!c.uyar?.(m));
  const O = ornek.map((o) => [o.t, c.al(o.x)]).filter((o) => o[1] != null), not = v == null ? c.yok : c.not?.(m) || '';
  svg.hidden = !O.length; p.hidden = !not; yaz(p, not);
  svg.toggleAttribute('hidden', !O.length);
  if (!O.length) return;
  const son = O[O.length - 1][0], sure = Math.max(60, son - O[0][0]), ust = Math.max(c.en, ...O.map((o) => o[1])), alt = Math.min(c.alt, ...O.map((o) => o[1]));
  e.querySelector('path').setAttribute('d', O.map((o, i) => `${i && o[0] - O[i - 1][0] < 5 ? 'L' : 'M'}${(300 - 300 * (son - o[0]) / sure).toFixed(1)} ${(70 - 66 * (o[1] - alt) / (ust - alt)).toFixed(1)}`).join(''));
}

function ciz() {
  const T = m.tur, kopuk = performance.now() - geldi > 1500;
  $('ana').classList.toggle('kopuk', kopuk);
  const d = kopuk ? 'Bağlantı koptu' : m.kilitli ? 'Araç durduruldu' : !m.acik ? 'Araç kapalı' : m.pit && PIT[m.pit.evre] ? PIT[m.pit.evre] + (m.pit.evre === 'dolum' ? `, ${m.pit.kalan} sn` : '') : m.engel ? 'Araç duruyor' : m.asistan === 'brake' || m.asistan === 'stop' ? 'Asistan durduruyor' : m.suren ? 'Sürülüyor' : 'Araç bekliyor';
  yaz($('durum'), d); $('durum').classList.toggle('uyari', kopuk || m.kilitli);
  if (!kopuk || !T) {
    yaz($('baslik'), !T ? 'Tur bekleniyor' : T.sure == null ? 'İlk çizgi bekleniyor' : `${T.sayi + 1}. tur`);
    $('sure').hidden = !T;
    yaz($('sure'), T?.sure == null ? '–' : sn(T.sure + Math.min(400, performance.now() - geldi)));
  }
  const alt = !T ? 'Sürücü tur sayacını açınca süre burada görünür.' : m.rakip != null ? (m.rakip <= 0 ? `Rakibin ${tr(-m.rakip)} sn önünde` : `Rakibin ${tr(m.rakip)} sn gerisinde`) : '';
  yaz($('altyazi'), alt); $('altyazi').hidden = !alt;
  $('turlar').hidden = !T?.sayi;
  if (T?.sayi) { yaz($('son'), tam(T.son)); yaz($('iyi'), tam(T.en_iyi)); yaz($('fark'), T.fark == null ? '–' : `${T.fark <= 0 ? '−' : '+'}${tr(Math.abs(T.fark) / 1000, 2)}`); }
}

function yerCiz() {
  const K = m.konum; $('yer').hidden = !K; if (!K) { yol = []; return; }
  yaz($('yerNot'), K.x == null ? 'Aracın GPS’i konum bulamadı' : 'İlk konuma göre. Araç sahibi istediği an kapatır.');
  if (K.x == null) return;
  const s = yol[yol.length - 1]; if (!s || Math.hypot(K.x - s[0], K.y - s[1]) > .5) yol = [...yol, [K.x, K.y]].slice(-1500);
  const X = yol.map((p) => p[0]), Y = yol.map((p) => p[1]), a = Math.min(...X), b = Math.min(...Y), g = Math.max(10, Math.max(...X) - a, Math.max(...Y) - b);
  const f = (p) => [6 + 88 * (p[0] - a) / g, 94 - 88 * (p[1] - b) / g], u = f([K.x, K.y]);
  $('iz').setAttribute('d', yol.map((p, i) => (i ? 'L' : 'M') + f(p).map((q) => q.toFixed(1)).join(' ')).join('')); $('nokta').setAttribute('cx', u[0]); $('nokta').setAttribute('cy', u[1]);
}

function al(x) {
  m = x; geldi = performance.now(); $('ana').removeAttribute('aria-busy');
  const t = geldi / 1000;
  if (t - sonOrnek >= 1) { sonOrnek = t; ornek.push({ t, x: { hiz: x.hiz, pil: x.pil, isi: x.isi } }); while (ornek.length && t - ornek[0].t > PENCERE) ornek.shift(); if (!document.hidden) { CIZGI.forEach(cizgi); yerCiz(); } }
}
function baglan() {
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/izle`);
  w.onopen = () => { bekle = 500; };
  w.onmessage = (e) => { const x = JSON.parse(e.data); if (x.type === 'izle') al(x); else if (x.type === 'bitti') son(); };
  w.onclose = async (e) => {
    if (bitti) return; if (e.code === 4401) return son();
    if (!m) { yaz($('durum'), 'Araca ulaşılamıyor, yeniden deneniyor'); $('durum').classList.add('uyari'); }
    try { const o = await (await fetch('/api/oturum')).json(); if (!o.rol) return son(); } catch { /* araca ulaşılamıyor: aşağıda yeniden denenir */ }
    setTimeout(baglan, bekle); bekle = Math.min(bekle * 1.6, 4000);
  };
}
function son() { bitti = true; $('bitti').hidden = false; $('ana').inert = true; }
/* STOP iki yoldan gider: bağlantı donmuş olsa da ulaşsın */
function dur() { if (ws?.readyState === 1) ws.send('{"type":"stop"}'); fetch('/api/dur', { method: 'POST', keepalive: true }).catch(() => {}); }
$('motor').onpointerdown = dur; $('motor').onclick = (e) => { if (e.detail === 0) dur(); };
addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.repeat && !e.metaKey && !e.ctrlKey && !e.altKey && e.target !== $('motor')) { e.preventDefault(); dur(); } });
addEventListener('pointerup', async () => { try { await navigator.wakeLock?.request('screen'); } catch { /* http'de olmaz */ } }, { once: true });
setInterval(() => { if (m && !bitti && !document.hidden) ciz(); }, 100);
baglan();
