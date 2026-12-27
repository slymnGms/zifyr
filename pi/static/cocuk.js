/* Zifyr çocuk ekranı. Hız tavanı, yumuşak gaz, süre ve PIN araçtadır (pi/cocuk.py); burası yalnız gösterir ve komut yollar. */
const $ = (i) => document.getElementById(i), kis = (x, a, b) => Math.max(a, Math.min(b, x));
const basili = new Map(), TUS = { ArrowUp: 'ileri', ArrowDown: 'geri', ArrowLeft: 'sol', ArrowRight: 'sag', KeyW: 'ileri', KeyS: 'geri', KeyA: 'sol', KeyD: 'sag' };
let ws, son = null, bekle = 500, d = 0, kodla = false, benim = false, gitti = false;
const MESAJ = {
  hazir: ['', ''], kapali: ['Araç kapalı', ''], beklemede: ['Biraz bekle', 'Kontrol şimdi büyüğünde.'], durdum: ['Durdun', 'Devam için START’ı basılı tut.'], durduruldu: ['Araç durduruldu', 'Bir büyüğünü çağır.'],
  engel: ['Araç hazır değil', 'Bir büyüğünü çağır.'], mesgul: ['Başkası sürüyor', ''], doldu: ['Süre bitti', 'Güzel sürdün!'], yardimsiz: ['Yardımcı koptu', 'Araç durdu. Bir büyüğünü çağır.'], koptu: ['Bağlantı koptu', 'Araç kendiliğinden durur.'] };
const YUMUSAK = { suruyor: 'Yumuşak sür', yumusat: 'Daha yumuşak sür', tamam: 'Çok yumuşak sürdün' };
const YARDIMCI = { sahip: 'Yardımcın: araç sahibi', yardimci: 'Yardımcın yanında' };
const sa = (k) => `${Math.floor(k / 60)}:${String(k % 60).padStart(2, '0')}`;
const yolla = (o) => { if (ws?.readyState === 1) ws.send(JSON.stringify(o)); };
const git = () => { if (!gitti) { gitti = true; location.replace('/'); } };

async function iste(yol, govde) {
  try { const y = await fetch(yol, govde ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : {}); return await y.json(); }
  catch { return { hata: 'ag', metin: 'Araca ulaşılamıyor. Telefonun aracın Wi-Fi ağında mı, kontrol et.' }; }
}
/* Bağlantı kapandıysa neden: oturum bitti mi (başka telefondan çıkarıldı), yoksa araç mı uzakta */
async function bak() {
  const o = await iste('/api/oturum');
  $('ebeveyn').hidden = !(benim = o.cocuk === true);                    // kendi telefonuyla gelen çocukta PIN kutusu yok
  if (o.tamam && o.rol !== 'misafir') git();
}
function baglan() {
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
  w.onopen = () => { bekle = 500; };
  w.onmessage = (e) => { const m = JSON.parse(e.data); if (m.type === 'durum') { if (!m.cocuk) return git(); ciz(m); } else if (m.type === 'hello') git(); };
  w.onclose = async (e) => {
    birak(); ciz({ ...(son || {}), durum: 'koptu' });
    if (e.code === 4401 && !benim) return git();                      // misafirin süresi doldu ya da sahip çıkardı
    const o = await iste('/api/oturum');
    if (o.tamam && !o.rol && !benim) return git();
    setTimeout(baglan, bekle); bekle = Math.min(bekle * 1.6, 4000);
  };
}
function birak() { basili.clear(); d = 0; boya(); }
function boya() { const v = [...basili.values()]; for (const b of $('oklar').children) b.classList.toggle('basili', v.includes(b.dataset.yon)); }
function dur() { birak(); yolla({ type: 'drive', t: 0, s: 0 }); yolla({ type: 'stop' }); fetch('/api/dur', { method: 'POST', keepalive: true }).catch(() => {}); }

function ciz(m) {
  son = m; const surer = m.durum === 'hazir';
  if (m.kalan != null) { $('kalan').textContent = sa(m.kalan); $('kalan').classList.toggle('az', m.kalan <= 60); }
  const o = m.ortak; $('kim').textContent = m.durum === 'koptu' || m.durum === 'doldu' ? '' : `${surer ? 'Sen sürüyorsun' : ''}${surer && o?.durum === 'bagli' ? '. ' : ''}${o?.durum === 'bagli' ? YARDIMCI[o.yardimci] : ''}`;
  let [b, a] = MESAJ[m.durum] || MESAJ.engel;
  if (surer && o?.fren >= 5) [b, a] = ['Yardımcın yavaşlatıyor', ''];
  else if (surer && (m.asistan === 'brake' || m.asistan === 'stop')) [b, a] = ['Önünde engel var', m.geri ? 'İleri git.' : 'Geri git.'];
  else if (surer && m.kalan <= 60) [b, a] = ['Son 1 dakika', ''];
  else if (surer && m.yumusak) [b, a] = [YUMUSAK[m.yumusak.durum], m.yumusak.durum === 'tamam' ? 'Hedef tamam!' : `${m.yumusak.yol} / ${m.yumusak.gerek} metre`];
  if ($('mesaj').dataset.b !== b + a) { $('mesaj').dataset.b = b + a; const s = document.createElement('b'); s.textContent = b; $('mesaj').replaceChildren(...(b ? [s, a] : [])); }
  $('oklar').setAttribute('aria-disabled', !surer);
  const basla = m.durum === 'durdum', M = $('motor');
  if (M.textContent !== (basla ? 'START' : 'STOP')) { M.textContent = basla ? 'START' : 'STOP'; M.classList.toggle('basla', basla); M.setAttribute('aria-label', basla ? 'Sürüşe devam et, basılı tut' : 'Motoru durdur'); }
  if (!surer && basili.size) birak();
}

for (const b of $('oklar').children) {
  b.onpointerdown = (e) => { if (son?.durum !== 'hazir') return; b.setPointerCapture?.(e.pointerId); basili.set(e.pointerId, b.dataset.yon); boya(); };
  b.onpointerup = b.onpointercancel = b.onlostpointercapture = (e) => { basili.delete(e.pointerId); boya(); };
}
addEventListener('keydown', (e) => {
  if ($('kutu').open || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.code === 'Space' && e.target.id !== 'motor') { e.preventDefault(); if (!e.repeat) dur(); return; }
  const y = TUS[e.code] || (e.code === 'Enter' && e.target.dataset?.yon); if (y && son?.durum === 'hazir') { e.preventDefault(); basili.set(e.code, y); boya(); }
});
addEventListener('keyup', (e) => { basili.delete(e.code); boya(); });
addEventListener('blur', birak);
document.addEventListener('visibilitychange', () => { if (document.hidden) birak(); });
addEventListener('contextmenu', (e) => e.preventDefault());
setInterval(() => {
  if (document.hidden) return;
  const v = [...basili.values()], var_ = (y) => (v.includes(y) ? 1 : 0), hd = var_('sag') - var_('sol');
  d = hd ? d + kis(hd - d, -.2, .2) : 0;
  yolla({ type: 'drive', t: var_('ileri') - var_('geri'), s: +d.toFixed(2) });
}, 50);

let sayac = 0;
const M = $('motor');
M.onpointerdown = () => { if (son?.durum !== 'durdum') return dur(); clearTimeout(sayac); sayac = setTimeout(() => yolla({ type: 'start' }), 800); };
M.onpointerup = M.onpointerleave = M.onpointercancel = () => clearTimeout(sayac);
M.onclick = (e) => { if (e.detail === 0) { if (son?.durum === 'durdum') yolla({ type: 'start' }); else dur(); } };

/* Ebeveyn kutusu */
function hata(metin) { const p = $('pin'); $('hata').textContent = metin; $('hata').hidden = false; p.setAttribute('aria-invalid', 'true'); p.focus(); p.select(); p.classList.remove('salla'); void p.offsetWidth; p.classList.add('salla'); }
function temizle() { $('pin').value = ''; $('hata').hidden = true; $('pin').removeAttribute('aria-invalid'); }
function kip(k) {
  kodla = k; temizle(); $('kEtiket').textContent = k ? 'Ekrandaki kod' : '4 haneli PIN'; $('pin').maxLength = k ? 7 : 4; $('pin').type = k ? 'text' : 'password'; $('kodNot').hidden = !k; $('uzat').hidden = k;
  $('cik').textContent = k ? 'PIN’i sıfırla ve çık' : 'Çocuk modundan çık'; $('unuttum').textContent = k ? 'PIN’i yaz' : 'PIN’i unuttum'; $('pin').focus();
}
async function gonder(yol, ek = {}) {
  const x = $('pin').value.replace(/\D/g, ''), n = kodla ? 6 : 4;
  if (x.length !== n) return hata(kodla ? 'Kod 6 rakamdan oluşur.' : 'PIN 4 rakamdan oluşur.');
  const l = [$('cik'), $('uzat')]; l.forEach((b) => { b.disabled = true; });
  const o = await iste(yol, { [kodla ? 'kod' : 'pin']: x, ...ek }); l.forEach((b) => { b.disabled = false; });
  if (o.hata) return hata(o.metin);
  if (!o.mod) return git();
  $('kutu').close(); if (ws?.readyState > 1) location.reload();
}
$('ebeveyn').onclick = () => { birak(); $('kutu').showModal(); kip(false); };
$('kapat').onclick = () => $('kutu').close();
$('unuttum').onclick = () => kip(!kodla);
$('pin').oninput = () => { $('hata').hidden = true; $('pin').removeAttribute('aria-invalid'); };
$('kForm').onsubmit = (e) => { e.preventDefault(); gonder(kodla ? '/api/cocuk/sifirla' : '/api/cocuk/bitir'); };
$('uzat').onclick = () => gonder('/api/cocuk/uzat', { dakika: 10 });
addEventListener('pointerup', async () => { try { await navigator.wakeLock?.request('screen'); } catch { /* http'de olmaz */ } }, { once: true });
bak(); baglan();
