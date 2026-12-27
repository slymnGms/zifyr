/* Zifyr sürüş uygulaması, geldiği yoldan geri çıkma. Araç tarafı: pi/geri_iz.py. surus-isaret.js'ten sonra yüklenir, onun sayfa ve düğme
   biçimlerini (.is-…) kullanır. Pencere arka kamerayı, STOP'u ve direksiyonu örtmez. Düğme basılı tutulurken telefon saniyede 10 kez haber
   verir; parmak kalkınca, sekme arkaya geçince ya da bağlantı kopunca araç durur. Duran kipi yalnız yeni bir basış başlatır. */
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
const ik = (d, w = 24) => `<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${d}"></path></svg>`;
const IK = { geri: ik('M17 3V7C17 12 7 11 7 16V21M3.5 17.5L7 21L10.5 17.5'), kapat: ik('M6 6L18 18M18 6L6 18'), tamam: ik('M4 12.5L9.5 18L20 7'), dur: ik('M12 3L21 12L12 21L3 12ZM12 8V13M12 16V16.2') };

const stil = document.createElement('style');
stil.textContent = `
.ge-ac{position:absolute;width:48px;height:48px;display:grid;place-items:center;color:#eef1f5;filter:drop-shadow(0 1px 3px #000)}
.ge-sayfa{gap:10px;padding-bottom:12px;box-shadow:0 0 0 1px rgb(255 255 255 / .08),0 8px 24px rgb(4 6 10 / .6)}
.ge-sayfa .is-iki b{font-variant-numeric:tabular-nums}
.ge-sayfa .is-satir{min-height:44px;align-items:center}
.ge-sayfa p{flex:1;min-height:0;font-size:15px;line-height:20px}
.ge-sayfa .is-ana{touch-action:none;-webkit-user-select:none;user-select:none}
.ge-sayfa .is-ana i{transition:transform .2s ease-out}`;
document.head.append(stil);

const ev = document.createElement('div');
ev.className = 'is koyu';
ev.innerHTML = `
<button class="ge-ac" aria-label="Geri çık" title="Geri çık">${IK.geri}</button>
<section class="is-sayfa ge-sayfa" role="dialog" aria-labelledby="ge-h" hidden>
  <header><h2 id="ge-h" tabindex="-1">Geri çık</h2><button data-kapat aria-label="Kapat">${IK.kapat}</button></header>
  <div class="is-iki"><div>Kalan yol<b></b></div><div>Beklenen hata<b></b></div></div>
  <div class="is-satir" role="status"></div>
  <p>Direksiyonu araç çevirir, arka kamerayı sen izle. Düğmeyi bırakınca durur. Direksiyona ya da gaza dokunursan sürüş sana geçer.</p>
  <button class="is-ana" data-basma="yok"><i></i><span></span></button>
</section>`;
kok.append(ev);
const $ = (s) => ev.querySelector(s), yaz = (e, m) => { if (e.textContent !== m) e.textContent = m; };
const giris = $('.ge-ac'), sayfa = $('.ge-sayfa'), durum = $('.is-satir'), tut = $('.is-ana'), dolum = $('.is-ana i'), [kalan, hata] = ev.querySelectorAll('.is-iki b');

let acik = false, basili = null, ws = null, bas = 0, onceKam = 'on', donus = null, sonuc = null, sira = null, yanit = '', yanitT = 0;
const gonder = (is) => uyg.arka.gonder({ type: 'geriIz', is });
const veri = () => uyg.arka.hello && uyg.arka.son?.geriIz;

function ac() {
  donus = document.activeElement; onceKam = uyg.state.kam; sonuc = null; yanit = ''; acik = true;
  if (uyg.state.ekran !== 'kamera') uyg.git('kamera');
  uyg.setState({ kam: 'arka', pip: false }); uyg.arka.kamera?.();
  sayfa.hidden = false; sayfa.classList.add('is-acil'); ciz(); $('h2').focus({ preventScroll: true });
}
function kapat() {
  if (!acik) return;
  birak(); acik = false; sayfa.hidden = true;
  uyg.setState({ kam: onceKam }); if (uyg.state.ekran === 'kamera') uyg.arka.kamera?.();
  ciz(); donus?.focus?.({ preventScroll: true });
}
function basla() {
  const D = veri(); if (!D || basili) return;
  if (D.engel.length) { yanit = D.engel[0]; yanitT = performance.now(); ciz(); return; }
  sonuc = null; yanit = ''; bas = D.kalan; gonder('bas'); navigator.wakeLock?.request('screen').catch(() => {});
  basili = setInterval(() => gonder('tut'), 100); ciz();
}
function birak() { if (!basili) return; clearInterval(basili); basili = null; gonder('birak'); ciz(); }

giris.addEventListener('click', ac); $('[data-kapat]').addEventListener('click', kapat);
tut.addEventListener('pointerdown', (e) => { if (e.button) return; try { tut.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } basla(); });
for (const o of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) tut.addEventListener(o, birak);
tut.addEventListener('keydown', (e) => { if (e.code === 'Enter' || e.code === 'Space') { e.preventDefault(); if (!e.repeat) basla(); } });
tut.addEventListener('keyup', (e) => { if (e.code === 'Enter' || e.code === 'Space') birak(); });
addEventListener('keydown', (e) => { if (acik && e.code === 'Escape') { e.stopImmediatePropagation(); e.preventDefault(); kapat(); } }, true);
document.addEventListener('visibilitychange', () => { if (document.hidden) birak(); });
addEventListener('blur', birak); addEventListener('pagehide', birak);
function mesaj(m) { const d = JSON.parse(m.data); if (d.type === 'geriIzYanit' && !d.tamam) { yanit = d.yazi; yanitT = performance.now(); birak(); } }

function yerles(V, park) {
  const iz = V.ekT + V.yan + park; if (ev.eski === iz) return; ev.eski = iz; ev.style.cssText = V.ekT;
  const W = parseFloat(ev.style.width), H = parseFloat(ev.style.height), yatay = W > H * 1.08, sol = parseFloat(V.yan);
  giris.style.cssText = yatay ? (V.g.sade ? 'right:96px;top:60px' : park ? 'left:44px;top:60px' : 'left:194px;top:60px')
    : V.g.sade ? `right:${sol + 8}px;top:${V.kamH - 104}px` : park ? `left:${sol + 24}px;top:352px` : `left:${sol + 114}px;bottom:446px`;
  // yatayda gaz çubuğunun üstünde; STOP ve direksiyon sağda açıkta. Dikeyde kamera görüntüsü ile STOP arasında
  sayfa.style.cssText = yatay ? `left:12px;width:316px;top:56px;bottom:8px` : `left:${sol}px;width:390px;bottom:236px;top:${Math.max(56, Math.min(V.kamH, H - 236 - 336))}px`;
}
function ciz() {
  const V = uyg.V, D = veri(), E = uyg.state.ekran, bagli = !!D && uyg.state.on && ['kamera', 'park'].includes(E);
  if (V.ekT) yerles(V, E === 'park');
  if (!bagli) { if (acik) kapat(); ev.hidden = true; return; }
  ev.hidden = false;
  if (acik && E !== 'kamera') { kapat(); return; }
  const I = uyg.arka.son.isaret, baska = (!!I && (I.takip.durum !== 'kapali' || I.cizgi.durum !== 'kapali')) || !!document.querySelector('.ot-sayfa:not([hidden]),.ch-sayfa:not([hidden])'), suren = D.durum !== 'kapali', now = performance.now();
  if (sira !== null && D.sira !== sira) { sonuc = { m: D.neden, tamam: D.tamam, t: now }; if (!acik) uyg.soyle(D.neden, 3200); if (basili) { clearInterval(basili); basili = null; } }
  sira = D.sira;
  giris.hidden = acik || baska || (!suren && !!document.querySelector('.is-perde:not([hidden])'));
  if (!acik) return;
  if (sonuc && !sonuc.tamam && D.engel.length && now - sonuc.t > 4000) sonuc = null;      // durma nedeni okundu; artık sıradaki engel önemli
  const gecici = yanit && now - yanitT < 3500 ? yanit : '', engel = D.engel[0] || '', hazir = !engel;
  yaz(kalan, `${tr(D.kalan)} m`); yaz(hata, D.kalan > 0 ? `± ${Math.round(D.hata * 100)} cm` : '—');
  const [m, simge, uy] = suren ? [`Geri gidiyor, en çok ${tr(D.hiz * 3.6)} km/sa`, IK.geri, false] : gecici ? [gecici, IK.dur, true]
    : sonuc ? [sonuc.m, sonuc.tamam ? IK.tamam : IK.dur, !sonuc.tamam] : engel ? [engel, IK.dur, true] : ['Yol hazır', IK.tamam, false];
  if (durum.im !== simge + m) { durum.im = simge + m; durum.innerHTML = `${simge}<span></span>`; durum.lastChild.textContent = m; }
  durum.classList.toggle('uy', uy);
  tut.setAttribute('aria-disabled', String(!hazir && !suren)); tut.disabled = false;
  yaz($('.is-ana span'), suren ? 'Bırakınca durur' : hazir ? 'Basılı tut, geri çık' : 'Geri çıkılamıyor');
  dolum.style.transform = suren && bas > 0 ? `scaleX(${Math.max(0, Math.min(1, 1 - D.kalan / bas)).toFixed(3)})` : '';
}
setInterval(() => { if (uyg.arka.ws !== ws) { birak(); ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); } ciz(); }, 100);
