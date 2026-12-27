/* Zifyr sürüş uygulaması, çekim hareketleri ve evcil hayvan bakış turu. Araç tarafı: pi/cekim_hareket.py. Çekimler penceresinden açılır,
   surus-isaret.js'in sayfa ve düğme biçimlerini (.is-…) kullanır. Pencere kamera görüntüsünü, STOP'u ve direksiyonu örtmez. Düğme basılı
   tutulurken telefon saniyede 10 kez haber verir; parmak kalkınca, sekme arkaya geçince ya da bağlantı kopunca araç durur. */
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
const ik = (d, w = 24) => `<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${d}"></path></svg>`;
const IK = { kapat: ik('M6 6L18 18M18 6L6 18'), tamam: ik('M4 12.5L9.5 18L20 7'), dur: ik('M12 3L21 12L12 21L3 12ZM12 8V13M12 16V16.2'), git: ik('M12 20V5M6 11L12 5L18 11') };
const SEC = [['geri', 'Geri çekil', 'M12 4V19M6 13L12 19L18 13'], ['yaklas', 'Yaklaş', 'M12 20V5M6 11L12 5L18 11'], ['yaysol', 'Sola yay', 'M18 20C18 11 13 8 6 8M10 4L6 8L10 12'], ['yaysag', 'Sağa yay', 'M6 20C6 11 11 8 18 8M14 4L18 8L14 12']];
const ANLAT = {
  geri: 'Araç 2 metre geriye yavaşça çekilir, ön kamera kaydeder. Arkasının boş olduğuna önce sen bak.',
  yaklas: 'Araç en çok 2,5 metre yavaşça yaklaşır, öndeki şeye 60 cm kala durur.',
  yaysol: 'Araç sola doğru çeyrek daire çizer. Önünde ve solunda 1,5 metre boş yer gerekir.',
  yaysag: 'Araç sağa doğru çeyrek daire çizer. Önünde ve sağında 1,5 metre boş yer gerekir.',
  hayvan: 'Araç yavaşça döner, sık sık durup bakar. Kıpırdayan bir şey görünce uzaktan bir fotoğraf çeker ve durur. Yanına bir şey yaklaşırsa da durur.',
};
const stil = document.createElement('style');
stil.textContent = `
.ch-sayfa{gap:12px;padding-bottom:12px;box-shadow:0 0 0 1px rgb(255 255 255 / .08),0 8px 24px rgb(4 6 10 / .6)}
.ch-sayfa h2{font-size:22px;line-height:28px}
.ch-sec{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;flex:none}
.ch-sec button{display:grid;justify-items:center;align-content:center;gap:4px;min-height:64px;background:#1b1f24;font-size:14px;line-height:18px}
.ch-sec button[aria-pressed=true]{background:#eef1f5;color:#0c0e10;font-weight:600}
.ch-sayfa .is-satir{min-height:24px;align-items:center;flex:none}
.ch-sayfa p{flex:1;min-height:0;overflow:auto;font-size:15px;line-height:20px}
.ch-sayfa .is-ana{height:60px;touch-action:none;-webkit-user-select:none;user-select:none}
.ch-sayfa .is-ana i{transition:transform .2s ease-out}`;
document.head.append(stil);
const ev = document.createElement('div');
ev.className = 'is koyu';
ev.innerHTML = `
<section class="is-sayfa ch-sayfa" role="dialog" aria-labelledby="ch-h" hidden>
  <header><h2 id="ch-h" tabindex="-1"></h2><button data-kapat aria-label="Kapat">${IK.kapat}</button></header>
  <div class="ch-sec" role="group" aria-label="Hareket">${SEC.map(([k, ad, d]) => `<button data-k="${k}">${ik(d)}<span>${ad}</span></button>`).join('')}</div>
  <div class="is-satir" role="status"></div>
  <p></p>
  <button class="is-ana" data-basma="yok"><i></i><span></span></button>
</section>`;
kok.append(ev);
const $ = (s) => ev.querySelector(s), yaz = (e, m) => { if (e.textContent !== m) e.textContent = m; };
const sayfa = $('.ch-sayfa'), sec = $('.ch-sec'), durum = $('.is-satir'), tut = $('.is-ana'), dolum = $('.is-ana i');
let acik = false, ad = 'geri', basili = null, ws = null, bas = 1, sonuc = null, sira = null, yanit = '', yanitT = 0;
const gonder = (is, ek) => uyg.arka.gonder({ type: 'cekimHareket', is, ...ek });
const veri = () => uyg.arka.hello && uyg.arka.son?.cekim?.hareket;

function ac(ne) {
  ad = ne === 'hayvan' ? 'hayvan' : ad === 'hayvan' ? 'geri' : ad; sonuc = null; yanit = ''; acik = true;
  if (uyg.state.ekran !== 'kamera') uyg.git('kamera');
  uyg.setState({ kam: 'on', pip: false }); uyg.arka.kamera?.();
  sayfa.hidden = false; sayfa.classList.add('is-acil'); ciz(); $('h2').focus({ preventScroll: true });
}
function kapat() { if (!acik) return; birak(); acik = false; sayfa.hidden = true; uyg.setState({ pip: true }); if (uyg.state.ekran === 'kamera') uyg.arka.kamera?.(); ciz(); }
function basla() {
  const D = veri(); if (!D || basili) return;
  if (D.engel[ad]) { yanit = D.engel[ad]; yanitT = performance.now(); ciz(); return; }
  sonuc = null; yanit = ''; bas = 0; gonder('bas', { hareket: ad }); navigator.wakeLock?.request('screen').catch(() => {});
  basili = setInterval(() => gonder('tut'), 100); ciz();
}
function birak() { if (!basili) return; clearInterval(basili); basili = null; gonder('birak'); ciz(); }

addEventListener('zifyr-hareket', (e) => ac(e.detail)); $('[data-kapat]').addEventListener('click', kapat);
sec.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && !basili) { ad = b.dataset.k; sonuc = null; yanit = ''; ciz(); } });
tut.addEventListener('pointerdown', (e) => { if (e.button) return; try { tut.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } basla(); });
for (const o of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) tut.addEventListener(o, birak);
tut.addEventListener('contextmenu', (e) => e.preventDefault());
tut.addEventListener('keydown', (e) => { if (e.code === 'Enter' || e.code === 'Space') { e.preventDefault(); if (!e.repeat) basla(); } });
tut.addEventListener('keyup', (e) => { if (e.code === 'Enter' || e.code === 'Space') birak(); });
addEventListener('keydown', (e) => { if (acik && e.code === 'Escape') { e.stopImmediatePropagation(); e.preventDefault(); kapat(); } }, true);
document.addEventListener('visibilitychange', () => { if (document.hidden) birak(); });
addEventListener('blur', birak); addEventListener('pagehide', birak);
function mesaj(m) { const d = JSON.parse(m.data); if (d.type === 'cekimHareketYanit' && !d.tamam) { yanit = d.yazi; yanitT = performance.now(); birak(); } }

function yerles(V) {
  const iz = V.ekT + V.yan; if (ev.eski === iz) return; ev.eski = iz; ev.style.cssText = V.ekT;
  const W = parseFloat(ev.style.width), H = parseFloat(ev.style.height), yatay = W > H * 1.08, sol = parseFloat(V.yan);
  sayfa.style.cssText = yatay ? 'left:12px;width:340px;top:56px;bottom:8px' : `left:${sol}px;width:390px;bottom:236px;top:${Math.max(56, Math.min(V.kamH, H - 236 - 336))}px`;
}
function ciz() {
  const V = uyg.V, D = veri();
  if (V.ekT) yerles(V);
  if (!D || !uyg.state.on) { if (acik) kapat(); ev.hidden = true; return; }
  ev.hidden = false;
  if (acik && uyg.state.ekran !== 'kamera') { kapat(); return; }
  const suren = D.durum !== 'kapali', now = performance.now(), hayvan = ad === 'hayvan';
  if (sira !== null && D.sira !== sira) { sonuc = { m: D.neden, tamam: D.tamam, t: now }; if (!acik) uyg.soyle(D.neden, 3200); if (basili) { clearInterval(basili); basili = null; } }
  sira = D.sira; if (!acik) return;
  const engel = D.engel[ad] || ''; if (sonuc && !sonuc.tamam && engel && now - sonuc.t > 4000) sonuc = null;
  const gecici = yanit && now - yanitT < 3500 ? yanit : '';
  yaz($('h2'), hayvan ? 'Bakış turu' : 'Çekim hareketi'); sec.hidden = hayvan; yaz($('p'), ANLAT[ad]);
  for (const b of sec.children) { b.setAttribute('aria-pressed', String(b.dataset.k === ad)); b.disabled = suren; }
  const suruyor = () => (D.durum === 'cekiyor' ? 'Bir şey kıpırdadı, fotoğraf çekiliyor' : hayvan ? (D.durum === 'gidiyor' ? 'Sonraki durağa gidiyor' : `Bakıyor, ${D.durak}. durak (en çok ${D.durakSayi})`) : D.durum === 'hazir' ? 'Kayıt başlıyor' : `Kaydediyor, kalan ${tr(D.kalan)} m`);
  const [m, simge, uy] = suren ? [suruyor(), IK.git, false] : gecici ? [gecici, IK.dur, true] : sonuc ? [sonuc.m, sonuc.tamam ? IK.tamam : IK.dur, !sonuc.tamam] : engel ? [engel, IK.dur, true] : ['Hazır, önü boş görünüyor', IK.tamam, false];
  const yazi = ad === 'geri' && !suren && !gecici && !sonuc && !engel ? 'Hazır, arkası boş görünüyor' : m;
  if (durum.im !== simge + yazi) { durum.im = simge + yazi; durum.innerHTML = `${simge}<span></span>`; durum.lastChild.textContent = yazi; }
  durum.classList.toggle('uy', uy); tut.setAttribute('aria-disabled', String(!!engel && !suren));
  yaz($('.is-ana span'), suren ? 'Bırakınca durur' : engel ? 'Şu an başlatılamıyor' : hayvan ? 'Basılı tut, turu başlat' : 'Basılı tut, çek');
  bas = Math.max(bas, D.kalan || 0); dolum.style.transform = !suren ? '' : `scaleX(${(hayvan ? D.durak / D.durakSayi : bas ? 1 - D.kalan / bas : 0).toFixed(3)})`;
}
setInterval(() => { if (uyg.arka.ws !== ws) { birak(); ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); } ciz(); }, 100);
