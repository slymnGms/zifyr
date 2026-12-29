/* Zifyr mürettebat ekranı: ikinci telefon enerjiyi, ışığı, radarı ve hedefi yönetir. Araçta kural: pi/murettebat.py. Sürüş iletisi yoktur; STOP her zaman gider. */
const $ = (i) => document.getElementById(i), tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
const yaz = (e, y) => { if (e.textContent !== y) e.textContent = y; };
const ENERJI = {
  surus: ['Sürüş', (n) => ['', 'Gaz en çok %70', 'Gaz en çok %85', 'Gaz tam'][n]], isik: ['Işık', (n) => ['Kapalı', 'Far', 'Far ve işaretleme'][n]],
  radar: ['Radar', (n) => ['Kapalı', '0,5 m görür', '1 m görür', 'Hepsini ve hedefi görür'][n]],
};
let ws, m = null, geldi = 0, bekle = 500, bitti = false, istek = null, istekT = 0, sozNo = null, hataT;

for (const [k, [ad]] of Object.entries(ENERJI)) {
  const e = document.createElement('div'); e.className = 'puan'; e.dataset.k = k;
  e.innerHTML = '<h3><span></span><small></small></h3><button data-y="-1">−</button><output></output><button data-y="1">+</button>'; yaz(e.querySelector('span'), ad); $('enerji').append(e);
  e.addEventListener('click', (o) => { const y = +o.target.closest('button')?.dataset.y; if (y) puan(k, y); });
}
const E = () => (istek && performance.now() - istekT < 800 ? istek : m.enerji), topla = (e) => Object.values(e).reduce((a, b) => a + b, 0);      // dokunuş hemen görünür, sonra aracın dediği geçer
function puan(k, y) {
  const e = { ...E() }, [a, b] = m.sinir[k]; e[k] += y; if (e[k] < a || e[k] > b) return;
  if (topla(e) > m.toplam) return hata('Boşta puan yok. Önce başka yerden bir puan al.');
  istek = e; istekT = performance.now(); gonder({ type: 'murettebat', is: 'enerji', enerji: e }); ciz();
}
function gonder(o) { if (ws?.readyState === 1) ws.send(JSON.stringify(o)); else hata('Araca ulaşılamadı. Bağlantı yeniden kuruluyor.'); }
function hata(metin) { yaz($('hata'), metin); $('hata').hidden = false; clearTimeout(hataT); hataT = setTimeout(() => { $('hata').hidden = true; }, 3500); }

function gorev(g) {
  yaz($('gBaslik'), !g ? 'Mürettebat' : g.durum === 'suruyor' ? g.ad : g.durum === 'basarili' ? `Görev tamam, ${g.puan} puan` : 'Görev bitti');
  yaz($('gMetin'), !g ? 'Sürücü bir görev başlatınca burada görünür.' : g.durum !== 'suruyor' ? g.neden || g.ad : g.kalan != null ? `Hedef ${g.hedef}, ${g.kalan} sn kaldı` : g.uzak != null ? `Hedef ${g.hedef}, ${tr(g.uzak)} m` : g.sesli ? `Hedef ${g.hedef}, gürültü ${g.gurultu}, iz ${g.iz}` : `Hedef ${g.hedef}, gürültü ${g.gurultu}`);
  const s = g?.telsiz?.[g.telsiz.length - 1]; $('telsiz').hidden = !s; if (s && s.no !== sozNo) { sozNo = s.no; $('telsiz').replaceChildren(...g.telsiz.slice(-3).flatMap((x) => [Object.assign(document.createElement('span'), { textContent: `${x.kim}: ` }), Object.assign(document.createElement('span'), { textContent: x.metin }), document.createElement('br')])); }
  const acik = g?.durum === 'suruyor', H = $('hedefler'); H.hidden = !acik || g.sirali;
  const imza = H.hidden ? '' : JSON.stringify([g.hedefler, g.hedef]);
  if (H.dataset.imza !== imza) { H.dataset.imza = imza; const o = H.contains(document.activeElement) ? document.activeElement.dataset.no : null;
    H.replaceChildren(...(imza ? g.hedefler : []).map((h) => { const b = document.createElement('button'); b.dataset.no = h.no; b.textContent = h.tamam ? `Hedef ${h.no} tamam` : `Hedef ${h.no}`; b.disabled = h.tamam; b.setAttribute('aria-pressed', h.no === g.hedef); b.onclick = () => gonder({ type: 'murettebat', is: 'sec', no: h.no }); return b; }));
    if (o) H.querySelector(`[data-no="${o}"]`)?.focus(); }
  $('karar').hidden = !acik || !g.isaretle || !g.okundu; $('hayir').hidden = !!g?.sebep;
}
function radar() {
  const n = E().radar, f = (x) => (0.17 - x).toFixed(2), P = m.radar.map(([i, s, u, d]) => (d === 'var' ? `<circle cx="${s}" cy="${f(i)}" r=".07"${u < 0.5 ? ' class="yakin"' : ''}></circle>` : d === 'yok' ? `<circle cx="${s}" cy="${f(i)}" r=".05" class="yok"></circle>` : '')).join('');
  const ic = `<path class="halka" d="M-2 .17A2 2 0 0 1 2 .17M-1.3 .17A1.3 1.3 0 0 1 1.3 .17"></path><path d="M0 -.29L.21 -.17V.29H-.21V-.17Z"></path>${P}`; if ($('radar').is_ !== ic) { $('radar').is_ = ic; $('radar').innerHTML = ic; }
  const D = m.radar.filter((q) => q[3] === 'var').map((q) => q[2]), yok = m.radar.filter((q) => q[3] === 'yok').length;
  yaz($('rNot'), !m.radar.length ? 'Bu araçta park sensörü yok.' : !n ? 'Radar kapalı. Görmek için puan ver.' : yok ? `${yok} sensör ölçmüyor.` : D.length ? `En yakın engel ${tr(Math.min(...D))} m` : 'Yakında engel yok.');
}
function ciz() {
  if (!m) return;
  const kopuk = performance.now() - geldi > 1500, d = kopuk ? 'Bağlantı koptu' : m.kilitli ? 'Araç durduruldu' : !m.acik ? 'Araç kapalı' : m.engel ? 'Asistan yavaşlatıyor' : m.hiz == null ? 'Bağlı' : `${tr(m.hiz)} km/sa`;
  $('ana').classList.toggle('kopuk', kopuk); yaz($('durum'), d); $('durum').classList.toggle('uyari', kopuk || m.kilitli);
  $('geri').hidden = !m.sahip; $('marka').hidden = m.sahip;
  const koltuk = !m.ben && !bitti; if ($('koltuk').hidden === koltuk) { $('koltuk').hidden = !koltuk; $('ana').inert = koltuk; if (koltuk) $('al').focus(); }
  yaz($('kMetin'), m.sahip ? 'Geçersen öteki telefon koltuktan kalkar.' : 'Koltuk boşalınca buradan geçebilirsin.');
  const e = E(), bos = m.toplam - topla(e); yaz($('bos'), bos ? `${bos} puan boşta` : 'Hepsi dağıtıldı');
  for (const p of document.querySelectorAll('.puan')) {
    const k = p.dataset.k, [a, b] = m.sinir[k], n = e[k], [ad, ne] = ENERJI[k]; yaz(p.querySelector('small'), ne(n));
    const o = p.querySelector('output'); if (o.dataset.n !== `${n}`) { o.dataset.n = n; o.setAttribute('aria-label', `${ad}: ${n}`); o.innerHTML = Array.from({ length: b }, (_, i) => `<i${i < n ? ' class="dolu"' : ''}></i>`).join(''); }
    const [az, cok] = p.querySelectorAll('button'); az.disabled = n <= a; cok.disabled = n >= b; az.setAttribute('aria-label', `${ad}: puanı azalt`); cok.setAttribute('aria-label', `${ad}: puanı artır`);
  }
  $('far').hidden = !m.farVar; $('far').setAttribute('aria-pressed', m.far); yaz($('far'), m.far ? 'Farı kapat' : 'Farı aç');
  gorev(m.gorev); radar();
}

function baglan() {
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/murettebat`);
  w.onopen = () => { bekle = 500; };
  w.onmessage = (e) => { const x = JSON.parse(e.data); if (x.type === 'murettebat') { m = x; geldi = performance.now(); $('ana').removeAttribute('aria-busy'); if (istek && JSON.stringify(istek) === JSON.stringify(x.enerji)) istek = null; ciz(); } else if (x.type === 'uyari') hata(x.metin); else if (x.type === 'bitti') son(); };
  w.onclose = async (e) => {
    if (bitti) return; if (e.code === 4401) return son();
    if (!m) { yaz($('durum'), 'Araca ulaşılamıyor, yeniden deneniyor'); $('durum').classList.add('uyari'); }
    try { const o = await (await fetch('/api/oturum')).json(); if (!o.rol) return son(); } catch { /* araca ulaşılamıyor: aşağıda yeniden denenir */ }
    setTimeout(baglan, bekle); bekle = Math.min(bekle * 1.6, 4000);
  };
}
function son() { bitti = true; $('bitti').hidden = false; $('koltuk').hidden = true; $('ana').inert = true; }
$('isaretle').onclick = () => gonder({ type: 'murettebat', is: 'isaretle' }); $('hayir').onclick = () => gonder({ type: 'murettebat', is: 'hayir' });
$('far').onclick = () => gonder({ type: 'murettebat', is: 'far', on: !m?.far }); $('al').onclick = () => gonder({ type: 'murettebat', is: 'al' });
/* STOP iki yoldan gider: bağlantı donmuş olsa da ulaşsın */
function dur() { if (ws?.readyState === 1) ws.send('{"type":"stop"}'); fetch('/api/dur', { method: 'POST', keepalive: true }).catch(() => {}); }
$('motor').onpointerdown = dur; $('motor').onclick = (e) => { if (e.detail === 0) dur(); };
addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.repeat && !e.metaKey && !e.ctrlKey && !e.altKey && !e.target.closest?.('button, a')) { e.preventDefault(); dur(); } });
addEventListener('pointerup', async () => { try { await navigator.wakeLock?.request('screen'); } catch { /* http'de olmaz */ } }, { once: true });
setInterval(() => { if (m && !bitti && !document.hidden) ciz(); }, 500);
baglan();
