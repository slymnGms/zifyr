/* Zifyr misafir sürüşü. Süre, hız sınırı ve izinler araçta denetlenir; burası yalnız gösterir ve komut yollar. */
const $ = (i) => document.getElementById(i), kis = (x, a = -1, b = 1) => Math.max(a, Math.min(b, x));
const tus = new Set(), tut = { g: 0, d: 0 };
let ws, son, bitti = false, bekle = 500, g = 0, d = 0, basili = 0, kamHata = -1e9;
const MESAJ = {
  hazir: ['', ''], kapali: ['Araç kapalı', 'Araç sahibi açınca sürebilirsin.'], beklemede: ['Kontrol araç sahibinde', 'Geri verince buradan devam edersin.'],
  durdum: ['Aracı durdurdun', 'Devam etmek için START’ı basılı tut.'], durduruldu: ['Araç durduruldu', 'Araç sahibi yeniden başlatabilir.'],
  engel: ['Sürüş kilitli', 'Araç sahibinin kontrol etmesi gerekiyor.'], doldu: ['Süre doldu', 'Araç sahibi süre ekleyebilir.'], yardimsiz: ['Yardımcının bağlantısı koptu', 'Araç durdu. Araç sahibi yardımı bitirince ya da yardımcı dönünce sürersin.'], mesgul: ['Araç başka bir ekrandan sürülüyor', 'Orası bırakınca sürebilirsin.'], koptu: ['Bağlantı koptu', 'Araç kendiliğinden durur. Yeniden bağlanıyor.'] };
const YUMUSAK = { suruyor: 'Yumuşak sür', yumusat: 'Daha yumuşak sür', tamam: 'Çok yumuşak sürdün' };
const SON = {
  sure: ['Süren doldu', 'Zifyr yumuşakça durdu. Bir tur daha için araç sahibinden yeni davet iste.'],
  sahip: ['Sürüş bitti', 'Araç sahibi sürüşü bitirdi. Bir tur daha için yeni davet iste.'], cikti: ['Çıkış yapıldı', 'Yeniden sürmek için yeni davet iste.'] };

const yolla = (o) => { if (ws?.readyState === 1) ws.send(JSON.stringify(o)); };
function baglan() {
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
  w.onopen = () => { bekle = 500; };
  w.onmessage = (e) => { const m = JSON.parse(e.data); if (m.type === 'durum') { if (m.cocuk) return location.reload(); ciz(m); } else if (m.type === 'bitti') bitir(m.neden); };
  w.onclose = async (e) => {
    if (bitti) return; if (e.code === 4401) return bitir('sahip');
    birak(); ciz({ ...(son || {}), durum: 'koptu', hiz: null });      // eski hız doğruymuş gibi durmasın
    try { const o = await (await fetch('/api/oturum')).json(); if (o.rol !== 'misafir') return bitir('sure'); } catch { /* araca ulaşılamıyor */ }
    setTimeout(baglan, bekle); bekle = Math.min(bekle * 1.6, 4000);
  };
}
function bitir(neden) { bitti = true; birak(); kamera(null); const [b, m] = SON[neden] || SON.sahip; $('sonBaslik').textContent = b; $('sonMetin').textContent = m; $('son').hidden = false; }
/* STOP iki yoldan gider: websocket açıksa oradan, ayrıca her durumda giriş istemeyen HTTP ucundan. */
function dur() { birak(); yolla({ type: 'drive', t: 0, s: 0 }); yolla({ type: 'stop' }); fetch('/api/dur', { method: 'POST', keepalive: true }).catch(() => {}); }

function ciz(m) {
  son = m; if (m.ad && $('ad').textContent !== m.ad) $('ad').textContent = m.ad; const surer = m.durum === 'hazir', k = m.kalan;
  if (k != null) { $('kalan').textContent = `${Math.floor(k / 60)}:${String(k % 60).padStart(2, '0')}`; $('kalan').classList.toggle('az', k <= 60); }
  $('hiz').hidden = $('sinir').hidden = m.hiz === null; $('hiz').textContent = (m.hiz ?? 0).toFixed(1).replace('.', ','); $('pil').textContent = m.pil == null ? '' : `%${m.pil}`;
  $('sinir').textContent = m.sinir ? `km/sa, en çok ${m.sinir}` : 'km/sa';
  let [b, a] = MESAJ[m.durum] || MESAJ.hazir;
  if (surer && k <= 60) [b, a] = ['Son 1 dakika', 'Süre bitince araç yumuşakça durur.'];
  else if (surer && (m.asistan === 'brake' || m.asistan === 'stop')) [b, a] = ['Engel yakın', m.geri ? 'Asistan frenliyor, ileri git.' : 'Asistan frenliyor, geri git.'];
  else if (surer && m.donuk) [b, a] = ['Görüntü dondu, gaz kesildi', 'Görüntü gelince gazı bırak, sonra yeniden bas.'];
  else if (surer && m.ortak) [b, a] = ['Sen sürüyorsun', m.ortak.fren >= 5 ? 'Yardımcı yavaşlatıyor.' : m.ortak.yon ? 'Yardımcı direksiyonu düzeltiyor.' : m.ortak.yardimci === 'sahip' ? 'Araç sahibi yardım ediyor.' : 'Bir yardımcı yanında.'];
  else if (surer && m.yumusak) [b, a] = [YUMUSAK[m.yumusak.durum], m.yumusak.durum === 'tamam' ? 'Hedef tamam!' : `${m.yumusak.yol} / ${m.yumusak.gerek} metre`];
  if ($('mesaj').dataset.b !== b + a) { $('mesaj').dataset.b = b + a; const s = document.createElement('b'); s.textContent = b; $('mesaj').replaceChildren(...(b ? [s, a] : [])); }
  for (const x of ['gaz', 'dir']) $(x).setAttribute('aria-disabled', !surer);
  const basla = m.durum === 'durdum', M = $('motor');
  if (M.dataset.y !== String(basla)) { M.dataset.y = basla; M.classList.toggle('basla', basla); M.setAttribute('aria-label', basla ? 'Sürüşe devam et, basılı tut' : 'Motoru durdur'); const kucuk = document.createElement('small'); kucuk.textContent = 'basılı tut'; M.replaceChildren(basla ? 'START' : 'STOP', ...(basla ? [kucuk] : [])); }
  if (!surer) birak();
  $('korna').hidden = !m.korna || m.durum === 'koptu'; if ($('korna').hidden) kornaBirak();
  kamera(m.kamera && m.durum !== 'koptu' ? (m.geri && m.arkaKamera ? '/stream.mjpg?cam=rear' : '/stream.mjpg') : null);
}
function kamera(yol) {
  const K = $('kam'); if ((K.dataset.yol || null) === yol || (yol && performance.now() - kamHata < 3000)) return;
  if (yol) { K.dataset.yol = yol; K.src = yol; } else { delete K.dataset.yol; K.removeAttribute('src'); }
  K.alt = yol?.includes('rear') ? 'Arka kamera görüntüsü' : 'Ön kamera görüntüsü'; K.hidden = $('golge').hidden = !yol;
}
$('kam').onerror = () => { if ($('kam').dataset.yol) { kamHata = performance.now(); kamera(null); } };

/* Giriş: dokunma, oyun kolu (yalnız https), klavye */
function birak() { tut.g = tut.d = 0; tus.clear(); g = d = 0; topuz(); }
function topuz() {
  $('gaz').querySelector('i').style.transform = `translateY(${-g * 60}px)`; $('dir').querySelector('i').style.transform = `translateX(${d * 30}px)`;
  $('gaz').setAttribute('aria-valuenow', Math.round(g * 100)); $('dir').setAttribute('aria-valuenow', Math.round(d * 100));
}
for (const [id, k] of [['gaz', 'g'], ['dir', 'd']]) {
  const el = $(id); let var_ = false;
  const oku = (e) => { const r = el.getBoundingClientRect(); tut[k] = kis((k === 'g' ? 1 - 2 * (e.clientY - r.top) / r.height : 2 * (e.clientX - r.left) / r.width - 1) * 1.25); };
  el.onpointerdown = (e) => { var_ = true; el.setPointerCapture?.(e.pointerId); oku(e); }; el.onpointermove = (e) => { if (var_) oku(e); };
  el.onpointerup = el.onpointercancel = el.onlostpointercapture = () => { var_ = false; tut[k] = 0; };
}
function kol() {
  if (!isSecureContext || !navigator.getGamepads) return null; const p = [...navigator.getGamepads()].find(Boolean); if (!p) return null;
  const t = (i) => p.buttons[i]?.value ?? 0, o = (x = 0) => (Math.abs(x) < .12 ? 0 : (x - Math.sign(x) * .12) / .88);
  if (t(1) > .5 && !basili) { basili = 1; if (son?.durum !== 'durdum') dur(); } else if (t(1) <= .5) basili = 0;
  return { g: t(7) - t(6), d: o(p.axes[0]) };
}
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.code === 'Space' && e.target.id !== 'motor') { e.preventDefault(); if (!e.repeat) dur(); return; }
  if (e.code.startsWith('Arrow')) e.preventDefault(); tus.add(e.code);
});
addEventListener('keyup', (e) => tus.delete(e.code));
addEventListener('blur', birak);
document.addEventListener('visibilitychange', () => { if (document.hidden) birak(); });
addEventListener('contextmenu', (e) => e.preventDefault());
setInterval(() => {                                                  // 20 Hz; sekme arkadaysa komut kesilir, araç 0,5 sn içinde durmaya başlar
  if (bitti || document.hidden) return;
  const v = (...k) => k.some((x) => tus.has(x)), p = kol(), surer = son?.durum === 'hazir', yak = (a, b, h) => a + kis(b - a, -h, h);
  let hg = (v('KeyW', 'ArrowUp') ? 1 : 0) - (v('KeyS', 'ArrowDown') ? 1 : 0), hd = (v('KeyD', 'ArrowRight') ? 1 : 0) - (v('KeyA', 'ArrowLeft') ? 1 : 0), an = 0;
  if (p && Math.abs(p.g) + Math.abs(p.d) > .02) { hg = p.g; hd = p.d; an = 1; }
  if (tut.g || tut.d) { hg = tut.g; hd = tut.d; an = 1; }
  if (!surer) hg = hd = 0;
  g = an || !hg ? hg : yak(g, hg, .17); d = an || !hd ? hd : yak(d, hd, .25); topuz();
  const yol = $('kam').dataset.yol; yolla({ type: 'drive', t: +g.toFixed(3), s: +d.toFixed(3), ...(yol && { goz: yol.includes('rear') ? 'arka' : 'on' }) });      // görüntü donarsa araç gazı keser
}, 50);

/* Korna: basılı tutuldukça yinelenir; süreyi ve arayı araç sınırlar (pi/arac_sesi.py) */
let kornaZ = 0;
const kornaBas = () => { if (kornaZ) return; const v = () => yolla({ type: 'korna', on: true }); v(); kornaZ = setInterval(v, 250); };
function kornaBirak() { if (!kornaZ) return; clearInterval(kornaZ); kornaZ = 0; yolla({ type: 'korna', on: false }); }
$('korna').onpointerdown = kornaBas; for (const t of ['pointerup', 'pointercancel', 'blur']) addEventListener(t, kornaBirak);
$('korna').onkeydown = (e) => { if (e.code === 'Enter') { e.preventDefault(); if (!e.repeat) kornaBas(); } }; $('korna').onkeyup = kornaBirak;

/* STOP basıldığı an çalışır; START 0,8 sn basılı tutulur */
let sayac = 0;
const M = $('motor');
M.onpointerdown = () => { if (son?.durum !== 'durdum') return dur(); clearTimeout(sayac); sayac = setTimeout(() => yolla({ type: 'start' }), 800); };
M.onpointerup = M.onpointerleave = M.onpointercancel = () => clearTimeout(sayac);
M.onclick = (e) => { if (e.detail === 0) { if (son?.durum === 'durdum') yolla({ type: 'start' }); else dur(); } };
addEventListener('pointerup', async () => { try { await navigator.wakeLock?.request('screen'); } catch { /* http'de olmaz */ } }, { once: true });
baglan();
