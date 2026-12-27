/* Zifyr ortak sürüş: yardımcı ekranı (araç sahibi ya da davetli). Yalnız yavaşlatır, durdurur, direksiyonu az düzeltir; kural araçta (pi/ortak.py). */
const $ = (i) => document.getElementById(i), kis = (x, a, b) => Math.max(a, Math.min(b, x));
const SUREN = { sahip: 'Araç sahibi sürüyor', misafir: 'Misafir sürüyor', cocuk: 'Çocuk sürüyor', kol: 'Oyun kolu sürüyor', kendi: 'Araç kendi gidiyor' };
const yon = new Map(), tus = new Set();
let ws, m = null, bekle = 500, fren = 0, pedal = 0, istedi = false, sahip = location.pathname === '/ortak', bitti = false, davet = null, kare = '';
const yolla = (o) => { if (ws?.readyState === 1) ws.send(JSON.stringify(o)); };

function baglan() {
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/yardim`);
  w.onopen = () => { bekle = 500; };
  w.onmessage = (e) => { const x = JSON.parse(e.data); if (x.type === 'yardim') ciz(x); else if (x.type === 'uyari') { istedi = false; hata(x.metin); } else if (x.type === 'bitti') son(); };
  w.onclose = async (e) => {
    if (bitti) return; if (e.code === 4401) return sahip ? location.replace('/') : son();
    birak(); ciz({ ...(m || {}), kopuk: true, ben: false });
    try { const o = await (await fetch('/api/oturum')).json(); if (!o.rol) return sahip ? location.replace('/') : son(); } catch { /* araca ulaşılamıyor */ }
    setTimeout(baglan, bekle); bekle = Math.min(bekle * 1.6, 4000);
  };
}
function son() { bitti = true; birak(); $('son').hidden = false; }
function hata(x) { $('hata').textContent = x || ''; $('hata').hidden = !x; }
function dur() { yolla({ type: 'stop' }); fetch('/api/dur', { method: 'POST', keepalive: true }).catch(() => {}); }

function ciz(x) {
  m = x; const kopuk = !!x.kopuk; if (x.sahip != null) sahip = x.sahip;
  if (istedi && !x.ben && x.durum === 'koptu' && !kopuk) yolla({ type: 'al' });          // kısa kopmadan sonra yardım kendiliğinden sürer; sürücü yine gazı bırakıp basar
  const kim = kopuk ? 'Bağlantı koptu' : x.kilitli ? 'Araç durduruldu' : !x.acik ? 'Araç kapalı' : SUREN[x.surucu] || 'Şu an kimse sürmüyor';
  const alt = kopuk ? (istedi ? 'Araç kendiliğinden durur. Yeniden bağlanıyor.' : 'Yeniden bağlanıyor.') : x.ben ? (x.kilitli ? (sahip ? 'START sürüş ekranındadır.' : 'Araç sahibi yeniden başlatabilir.') : 'Sen yardım ediyorsun') : x.durum === 'bagli' ? 'Başka biri yardım ediyor' : x.durum === 'koptu' ? 'Yardımcının bağlantısı koptu, araç duruyor' : 'Yavaşlatabilir, durdurabilir ve direksiyonu biraz düzeltebilirsin. Gaz veremezsin.';
  if ($('kim').textContent !== kim) $('kim').textContent = kim; if ($('alt').textContent !== alt) $('alt').textContent = alt;
  $('kim').classList.toggle('koptu', kopuk || x.durum === 'koptu');
  $('hiz').textContent = x.hiz == null || kopuk ? '' : `${x.hiz.toFixed(1).replace('.', ',')} km/sa`;
  $('geri').hidden = !sahip; $('marka').hidden = sahip;
  $('yardimlar').hidden = !x.ben; $('secenek').hidden = !!x.ben || kopuk; $('al').hidden = x.durum === 'bagli' && !sahip; $('al').textContent = x.durum === 'bagli' ? 'Yardımı ben devralayım' : 'Yardıma başla';
  $('davetEt').hidden = !sahip || x.durum === 'bagli' || !!davet; $('davet').hidden = !davet || !!x.ben || x.durum === 'bagli';
  $('geriAl').hidden = !sahip || !x.geriAlinabilir || kopuk; $('bitir').hidden = kopuk || !(x.ben || (sahip && x.durum !== 'yok'));
  if (!x.ben && (fren || yon.size)) birak();
}
function birak() { fren = pedal = 0; yon.clear(); tus.clear(); boya(); }
function boya() {
  const f = Math.max(fren, tus.has('ArrowDown') ? 1 : 0), v = [...yon.values()];
  $('fren').querySelector('b').style.transform = `scaleY(${f})`; $('fren').setAttribute('aria-valuenow', Math.round(f * 100));
  for (const b of document.querySelectorAll('[data-yon]')) b.classList.toggle('basili', v.includes(+b.dataset.yon));
}
{
  const F = $('fren'), oku = (e) => { const r = F.getBoundingClientRect(); fren = kis(.3 + .85 * (e.clientY - r.top) / r.height, .3, 1); boya(); };      // en üstü bile yavaşlatır, alt beşte biri durdurur
  F.onpointerdown = (e) => { pedal = 1; F.setPointerCapture?.(e.pointerId); oku(e); }; F.onpointermove = (e) => { if (pedal) oku(e); };
  F.onpointerup = F.onpointercancel = F.onlostpointercapture = () => { pedal = fren = 0; boya(); };
}
for (const b of document.querySelectorAll('[data-yon]')) {
  b.onpointerdown = (e) => { b.setPointerCapture?.(e.pointerId); yon.set(e.pointerId, +b.dataset.yon); boya(); };
  b.onpointerup = b.onpointercancel = b.onlostpointercapture = (e) => { yon.delete(e.pointerId); boya(); };
}
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.code === 'Space' && !e.target.closest('button,a')) { e.preventDefault(); if (!e.repeat) dur(); return; }
  if (!m?.ben) return;
  if (e.code === 'ArrowDown') tus.add(e.code); else if (e.code === 'ArrowLeft' || e.code === 'ArrowRight') yon.set(e.code, e.code === 'ArrowLeft' ? -1 : 1); else return;
  e.preventDefault(); boya();
});
addEventListener('keyup', (e) => { tus.delete(e.code); yon.delete(e.code); boya(); });
addEventListener('blur', birak);
addEventListener('contextmenu', (e) => e.preventDefault());
/* 20 Hz. Sekme arkadaysa komut kesilir: araç yarım saniyede yumuşakça durur, sürücü "yardımcı koptu" görür */
setInterval(() => {
  if (bitti || document.hidden || !m?.ben) return;
  yolla({ type: 'yardim', fren: +Math.max(fren, tus.has('ArrowDown') ? 1 : 0).toFixed(2), yon: kis([...yon.values()].reduce((a, b) => a + b, 0), -1, 1) });
}, 50);

$('motor').onpointerdown = dur; $('motor').onclick = (e) => { if (e.detail === 0) dur(); };
$('al').onclick = () => { istedi = true; hata(''); davet = null; yolla({ type: 'al' }); };
$('bitir').onclick = () => { istedi = false; birak(); yolla({ type: 'bitir' }); };
$('geriAl').onclick = () => yolla({ type: 'geriAl' });
async function davetOku(yol) {
  let o; try { o = await (await fetch(yol, yol === '/api/ortak' ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).json(); } catch { o = { hata: 'ag', metin: 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
  if (o.hata) { if (yol !== '/api/ortak') hata(o.metin); return; }
  davet = o.davet; if (!davet) return;
  if (kare !== davet.kare) { kare = davet.kare; $('kare').src = `data:image/svg+xml,${encodeURIComponent(kare)}`; }
  $('dKalan').textContent = `${Math.floor(davet.kalan / 60)}:${String(davet.kalan % 60).padStart(2, '0')}`; if (m) ciz(m);
}
$('davetEt').onclick = async () => { $('davetEt').disabled = true; try { hata(''); await davetOku('/api/ortak/davet'); } finally { $('davetEt').disabled = false; } };
setInterval(() => { if (davet && !document.hidden) davetOku('/api/ortak'); }, 1000);
addEventListener('pointerup', async () => { try { await navigator.wakeLock?.request('screen'); } catch { /* http'de olmaz */ } }, { once: true });
if (sahip) davetOku('/api/ortak');
baglan();
