/* Zifyr sürüş uygulaması, kamera işaretleri: "Beni takip et", çizgi takibi ve tur sayacı (bölümler ve oyunlar: surus-tur.js). Araç tarafı: pi/isaret_kip.py.
   surus.js'i değiştirmez; window.__zifyr üstünden telemetriyi okur, aynı WebSocket'ten ileti yollar. Deneme sayfasında (demo) yüklenmez.
   Girişler Kamera ekranında; açık olan kip her ekranda üstteki çubukta görünür, pedallar ve STOP hep açıkta kalır. */
import { TurEk } from './surus-tur.js';
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
export const sure = (ms) => { const c = Math.round(ms / 10), d = Math.floor(c / 6000), s = (c % 6000) / 100; return d ? `${d}:${tr(s, 2).padStart(5, '0')}` : tr(s, 2); };
const farkYazi = (ms) => (Math.abs(ms) < 5 ? 'aynı süre' : `${tr(Math.abs(ms) / 1000, 2)} ${ms < 0 ? 'hızlı' : 'yavaş'}`);
const gun = (z) => new Date(z).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
const ik = (d, w = 24) => `<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${d}"></path></svg>`;
const IK = {
  takip: ik('M12 3L14.5 5.5L12 8L9.5 5.5ZM7 21L9 11H15L17 21M12 14V21'), tur: ik('M5 21V4M5 5H19L16 9L19 13H5'),
  cizgi: ik('M7 21V17C7 12 17 12 17 7V3M3 21V17M21 7V3'), kapat: ik('M6 6L18 18M18 6L6 18'), uyari: ik('M12 3L22 20H2ZM12 10V14M12 17V17.2'), var_: ik('M4 12.5L9.5 18L20 7'), yok: ik('M12 3L21 12L12 21L3 12ZM12 8V13M12 16V16.2'),
};

/* Basılı onayla açılan iki kip aynı sayfayı ve çubuğu kullanır; metinleri burada */
const KIP = {
  takip: { baslik: 'Beni takip et', anlat: '1 numaralı işareti arkana as, ortası yerden 30–35 cm olsun. Araç 1,5 m geriden, yürüme hızında gelir. Pedala ya da kola dokunursan sürüş sana geçer.',
    uyari: 'Trafikte ve kalabalıkta kullanma. Boş bir alanda aç, telefonu elinde ve ekranı açık tut.', dugme: 'Basılı tut, takibi aç', kapali: 'Takip açılamıyor', bitti: 'Takip bitti',
    hazir: (T) => `İşaret görünüyor, ${tr(T.gorulen ?? 0)} m`, suruyor: (T) => (T.mesafe == null ? 'Takip ediyor' : `Takip ediyor, ${tr(T.mesafe)} m`), kayip: ['İşaret görünmüyor', 'Araç duruyor, işareti kameraya göster'] },
  cizgi: { baslik: 'Çizgi takibi', anlat: 'Açık renk zemine 25 mm mat siyah bant yapıştır, virajları en az 1,2 m yarıçapla dön. Aracı bandın üstüne koy. Pedala ya da kola dokunursan sürüş sana geçer.',
    uyari: 'Trafikte ve kalabalıkta kullanma. Boş bir alanda aç, telefonu elinde ve ekranı açık tut.', dugme: 'Basılı tut, izlemeyi aç', kapali: 'Çizgi takibi açılamıyor', bitti: 'Çizgi takibi bitti',
    hazir: () => 'Çizgi görünüyor', suruyor: () => 'Çizgiyi izliyor', kayip: ['Çizginin devamı görünmüyor', 'Araç duruyor'] },
};

const stil = document.createElement('style');
stil.textContent = `
.is{position:absolute;left:0;top:0;transform-origin:0 0;z-index:4;pointer-events:none;font-size:16px;line-height:22px;text-wrap:pretty}
.is [hidden]{display:none!important}
.is button{pointer-events:auto}
.is-isr{position:absolute;left:0;right:0;display:flex;justify-content:center}
.is-isr span{padding:6px 18px;background:#14171b;font-size:15px;line-height:20px;font-weight:600;clip-path:polygon(8px 0,100% 0,calc(100% - 8px) 100%,0 100%)}
.is-gir{position:absolute;display:flex;gap:2px}
.is-gir button{width:48px;height:48px;display:grid;place-items:center;color:#eef1f5;filter:drop-shadow(0 1px 3px #000)}
.is-cubuk{position:absolute;top:54px;height:52px;display:flex;align-items:center;gap:12px;padding:0 4px 0 16px;box-sizing:border-box;background:#14171b;box-shadow:0 0 0 1px rgb(255 255 255 / .1),0 8px 24px rgb(4 6 10 / .6);pointer-events:auto}
.is-cubuk>span{flex:1;min-width:0}
.is-cubuk b{display:block;font-size:17px;line-height:21px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.is-cubuk small{display:block;font-size:14px;line-height:18px;color:#b4bac3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.is-cubuk .buyuk{font-size:28px;line-height:32px;font-weight:400;flex:none;min-width:92px;text-align:right}
.is-cubuk button{height:44px;min-width:72px;padding:0 14px;background:#2a2f36;font-size:16px;font-weight:600}
.is-cubuk.uy{box-shadow:0 0 0 1.5px #ff8a80,0 8px 24px rgb(4 6 10 / .6)}
.is-perde{position:absolute;inset:0;pointer-events:auto}
.is-sayfa{position:absolute;box-sizing:border-box;padding:8px 24px 20px;background:#0c0e10;box-shadow:0 0 0 1px rgb(255 255 255 / .08),0 -16px 40px rgb(4 6 10 / .7);display:flex;flex-direction:column;pointer-events:auto}
.is-sayfa header{display:flex;align-items:center;justify-content:space-between;flex:none}
.is-sayfa h2{margin:0;font-size:26px;line-height:34px;font-weight:600;outline:none}
.is-sayfa header button{width:44px;height:44px;margin-right:-12px;display:grid;place-items:center;color:#c9ced6}
.is-sayfa p{margin:0;color:#b4bac3}
.is-satir{display:flex;gap:12px;align-items:flex-start;color:#eef1f5}
.is-satir svg{flex:none}
.is-satir.uy svg{color:#ff8a80}
.is-orta{flex:1;min-height:0;display:flex;flex-direction:column;gap:14px;padding-top:10px}
.is-ana{position:relative;flex:none;width:100%;height:64px;overflow:hidden;background:#c4231a;color:#fff;font-size:18px;font-weight:600;touch-action:none;clip-path:polygon(14px 0,100% 0,calc(100% - 14px) 100%,0 100%);transition:transform .15s ease-out}
.is-ana[aria-disabled=true]{background:#20242a;color:#a0a7b1}
.is-ana i{position:absolute;inset:0;background:#fff;opacity:.24;transform:scaleX(0);transform-origin:0 0}
.is-ana span{position:relative}
.is-liste{flex:1;min-height:0;margin:0 -8px;padding:0 8px;overflow:hidden auto;overscroll-behavior:contain;touch-action:pan-y;pointer-events:auto;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}
.is-liste ol{list-style:none;margin:0;padding:0}
.is-liste li{display:flex;align-items:center;gap:12px;min-height:46px;border-top:1px solid #22262c}
.is-liste li>:first-child{flex:1;min-width:0;color:#d5d9df}
.is-liste li small{display:block;font-size:14px;line-height:18px;color:#a0a7b1}
.is-liste li b{font-size:18px;font-weight:600}
.is-liste li em{font-style:normal;font-size:14px;color:#a0a7b1}
.is-liste h3{margin:0 0 6px;font-size:14px;line-height:18px;font-weight:400;color:#a0a7b1}
.is-liste ol+h3{margin-top:18px}
.is-iki{display:flex;gap:24px;flex:none}
.is-iki div{flex:1;font-size:14px;line-height:18px;color:#a0a7b1}
.is-iki b{display:block;font-size:34px;line-height:40px;font-weight:300;color:#fff}
.is-kemik{height:46px;border-top:1px solid #22262c;display:flex;align-items:center;justify-content:space-between}
.is-kemik::before,.is-kemik::after{content:'';height:14px;width:45%;background:#20242a}
.is-kemik::after{width:18%}
.is-acil{animation:is-ac .26s cubic-bezier(.2,.8,.2,1)}
@keyframes is-ac{from{opacity:0;transform:translateY(16px)}}`;
document.head.append(stil);

const ev = document.createElement('div');
ev.className = 'is koyu';
ev.innerHTML = `
<div class="is-gir"><button data-ac="takip" aria-label="Takip" title="Takip">${IK.takip}</button><button data-ac="cizgi" aria-label="Çizgi takibi" title="Çizgi takibi">${IK.cizgi}</button><button data-ac="tur" aria-label="Tur ve oyunlar" title="Tur ve oyunlar">${IK.tur}</button></div>
<div class="is-isr" role="status"></div>
<div class="is-cubuk" data-cubuk="takip" role="status" hidden><span><b></b><small></small></span><button data-bitir>Bitir</button></div>
<div class="is-cubuk" data-cubuk="tur" hidden><span><b></b><small aria-live="polite"></small></span><span class="buyuk"></span><button data-ac="tur">Turlar</button></div>
<div class="is-perde" hidden></div>
<section class="is-sayfa" data-sayfa="takip" role="dialog" aria-modal="true" aria-labelledby="is-h1" hidden>
  <header><h2 id="is-h1" tabindex="-1"></h2><button data-kapat aria-label="Kapat">${IK.kapat}</button></header>
  <div class="is-orta">
    <div role="status" class="is-satir" data-durum></div>
    <p data-anlat></p>
    <div class="is-satir uy">${IK.uyari}<span data-uyari></span></div>
  </div>
  <button class="is-ana" data-tut><i></i><span></span></button>
</section>
<section class="is-sayfa" data-sayfa="tur" role="dialog" aria-modal="true" aria-labelledby="is-h2" hidden>
  <header><h2 id="is-h2" tabindex="-1"></h2><button data-kapat aria-label="Kapat">${IK.kapat}</button></header>
  <div class="is-orta"><div class="is-iki" hidden><div>En iyi tur<b></b></div><div>Son tur<b></b></div><div data-olasi>Olası en iyi<b></b></div></div><div class="is-satir uy" data-engel role="status" hidden></div><div class="is-liste"></div></div>
  <button class="is-ana" data-tur><span></span></button>
</section>`;
kok.append(ev);
const $ = (s, e = ev) => e.querySelector(s), yaz = (e, m) => { if (e.textContent !== m) e.textContent = m; }, htm = (e, m) => { if (e.is_ !== m) { e.is_ = m; e.innerHTML = m; } };
const cT = $('[data-cubuk=takip]'), cS = $('[data-cubuk=tur]'), sT = $('[data-sayfa=takip]'), sS = $('[data-sayfa=tur]'), perde = $('.is-perde'), isr = $('.is-isr'), gir = $('.is-gir'), tut = $('[data-tut]'), dolum = $('i', tut), turD = $('[data-tur]');

let acik = null, donus = null, ws = null, gecmis = null, tutma = 0, kip = 'takip', surenKip = null, olaySira = null, olayT = 0, turT = 0, turMs = null, yanitT = 0, yanit = '';
const gonder = (is, ek) => uyg.arka.gonder({ type: 'isaret', is, ...ek });
const veri = () => uyg.arka.hello && uyg.arka.son?.isaret;
const ek = new TurEk({ uyg, ev, gonder, sure, IK, ac: (a) => ac(a), kapat: () => kapat(), acik: () => acik, htm, yaz, yenile: () => ciz() }), SAYFA = { takip: sT, cizgi: sT, tur: sS, kalkis: ek.kS, av: ek.aS }, SAYFALAR = [sT, sS, ek.kS, ek.aS];

function ac(ad) {
  if (!acik) donus = document.activeElement;
  acik = ad; yanit = ''; gonder('izle', { kip: ad });
  if (KIP[ad]) { kip = ad; yaz($('h2', sT), KIP[ad].baslik); yaz($('[data-anlat]'), KIP[ad].anlat); yaz($('[data-uyari]'), KIP[ad].uyari); }
  if (ad === 'tur') { gecmis = null; gonder('gecmis'); }
  ek.acildi(ad);
  for (const s of SAYFALAR) { s.hidden = s !== SAYFA[ad]; s.classList.toggle('is-acil', !s.hidden); }
  perde.hidden = false; uyg.birak(); ciz(); $('h2', SAYFA[ad]).focus({ preventScroll: true });
}
function kapat() { if (!acik) return; birak(); acik = null; for (const s of SAYFALAR) s.hidden = true; perde.hidden = true; ciz(); donus?.focus?.({ preventScroll: true }); }

/* Basılı onay: süreyi araç da ayrıca tutar; parmak erken kalkarsa ya da kayarsa hiçbir şey açılmaz */
function bas() {
  const T = veri()?.[kip]; if (!T || tutma || T.engel.length) { if (T?.engel.length) uyg.soyle(T.engel[0]); return; }
  yanit = ''; gonder(`${kip}Bas`); navigator.wakeLock?.request('screen').catch(() => {});
  const t0 = performance.now(), ms = T.onay_s * 1000 + 60;
  const adim = (t) => { const p = Math.max(0, Math.min(1, (t - t0) / ms)); dolum.style.transform = `scaleX(${p})`; if (p < 1) tutma = requestAnimationFrame(adim); else { gonder(`${kip}Ac`); tutma = 0; dolum.style.transform = ''; } };
  tutma = requestAnimationFrame(adim);
}
function birak() { if (!tutma) return; cancelAnimationFrame(tutma); tutma = 0; dolum.style.transform = ''; gonder(`${kip}Birak`); yanit = 'Çubuk dolana kadar basılı tut'; yanitT = performance.now(); }
tut.addEventListener('pointerdown', (e) => { if (e.button) return; try { tut.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } bas(); });
for (const o of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) tut.addEventListener(o, birak);
tut.addEventListener('keydown', (e) => { if (e.code === 'Enter' || e.code === 'Space') { e.preventDefault(); if (!e.repeat) bas(); } });
tut.addEventListener('keyup', (e) => { if (e.code === 'Enter' || e.code === 'Space') birak(); });
turD.addEventListener('click', () => { const S = veri()?.tur; if (!S || turD.getAttribute('aria-disabled') === 'true') return; if (S.acik) { gonder('turKapat'); setTimeout(() => gonder('gecmis'), 150); } else { gonder('turAc'); kapat(); if (uyg.state.ekran !== 'kamera') uyg.git('surus'); } });
ev.addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.ac) ac(b.dataset.ac); else if ('bitir' in b.dataset) { if (surenKip) gonder(`${surenKip}Kapat`); } else if ('kapat' in b.dataset) kapat(); });
perde.addEventListener('click', kapat);
addEventListener('keydown', (e) => {
  if (!acik) return;
  if (e.code === 'Escape') { e.stopImmediatePropagation(); e.preventDefault(); kapat(); return; }
  if (e.code === 'Tab') { const s = SAYFA[acik], d = [...s.querySelectorAll('button:not([disabled]),input')], i = d.indexOf(document.activeElement); e.preventDefault(); d[(i + (e.shiftKey ? -1 : 1) + d.length) % d.length].focus(); }
}, true);
document.addEventListener('visibilitychange', () => { if (document.hidden) birak(); });

function mesaj(m) {
  const d = JSON.parse(m.data);
  if (d.type === 'kalkis') { ek.mesaj(d); ciz(); }
  else if (d.type === 'isaretGecmis') { gecmis = d.oturumlar; ciz(); }
  else if (d.type === 'isaretYanit') { if (d.tamam) kapat(); else { yanit = d.yazi; yanitT = performance.now(); if (!acik) uyg.soyle(d.yazi); ciz(); } }
}

/* ---------- Çizim ---------- */
const satirHtml = (ad, alt, deg, ek = '') => `<li><span>${ad}${alt ? `<small>${alt}</small>` : ''}</span>${ek ? `<em>${ek}</em>` : ''}<b>${deg}</b></li>`;
/* Yalnız kamerası olan araçta görülen işaret yazıyla söylenir (numaralar: pi/isaret.py) */
const ISARET = { 1: 'Takip işareti görünüyor', 10: 'Başlangıç işareti görünüyor', 11: 'Ters yön işareti görünüyor', 12: 'Zemin işareti görünüyor' };
function yerles(V, kamerada) {
  const st = `${V.ekT}`, iz = st + V.yan + kamerada + surenKip + !!V.pipVar + V.dy?.yan + !!V.kamBekle + !!V.tunel + V.dortEk + !!V.dy?.yanVar; if (ev.eski === iz) return; ev.eski = iz; ev.style.cssText = st;
  const W = parseFloat(ev.style.width), H = parseFloat(ev.style.height), yatay = W > H * 1.08, sol = parseFloat(V.yan);
  const kutu = (e, l, w) => { e.style.left = `${l}px`; e.style.width = `${w}px`; };
  isr.style.top = V.pipVar ? `${uyg.ayna.yer.Y + uyg.ayna.yer.H + 12}px` : `${60 + V.dortEk}px`;
  gir.style.cssText = yatay ? `left:44px;top:${V.dy?.yanVar ? 148 : 60}px` : V.g.sade ? `right:${sol + 8}px;top:${V.kamH - 52}px` : V.tunel ? `left:${sol + 120}px;bottom:434px;gap:0` : `left:${sol + 114}px;bottom:514px`;   // yolu ve dikiz aynasını örtmez
  for (const c of [cT, cS, ek.kC, ek.aC]) { if (yatay) kutu(c, W / 2 - 190, 380); else kutu(c, sol + 12, 366); }   // üst kenarda durur: gökyüzünü ve aynayı örter, işareti ve çizgiyi örtmez
  for (const s of SAYFALAR) {
    if (yatay) { kutu(s, W - 400, 400); s.style.top = '0'; s.style.bottom = '0'; }
    else { kutu(s, sol, 390); s.style.bottom = '0'; s.style.top = `${s === sT ? Math.min(500, H - 372) : s === ek.kS ? Math.min(450, H - 420) : s === ek.aS ? Math.min(240, H - 540) : Math.min(180, H - 600)}px`; }
  }
}
function ciz() {
  const V = uyg.V, D = veri(), E = uyg.state.ekran, bagli = !!D && uyg.state.on && E !== 'kopuk' && E !== 'acilis' && E !== 'ortulu';
  if (V.ekT) yerles(V, E === 'kamera');
  ev.hidden = !bagli; if (!bagli) { if (acik) kapat(); return; }
  const S = D.tur, now = performance.now(), suren = Object.keys(KIP).find((k) => D[k].durum !== 'kapali') || null, takipte = !!suren;
  const g = uyg.arka.g, d3 = { takip: g.oz.takip, cizgi: g.oz.cizgi_takibi, tur: (g.oz.tur_sayaci || g.oz.kalkis_isigi || g.oz.isaret_avi) && !S.acik };
  for (const k in d3) $(`[data-ac=${k}]`, gir).hidden = !d3[k];
  gir.hidden = E !== 'kamera' || takipte || !!acik || ['isik', 'sondu'].includes(D.kalkis.durum) || !Object.values(d3).some(Boolean);
  ek.ciz(D);
  const no = g.izle && E === 'kamera' ? D.gorunen.map((n) => ISARET[n]).filter(Boolean) : [];
  if (isr.im !== no.join()) { isr.im = no.join(); isr.replaceChildren(...(no.length ? [Object.assign(document.createElement('span'), { textContent: no.join(', ') })] : [])); }

  // Kip çubuğu: ne yaptığını ve neden yavaşladığını söyler
  cT.hidden = !takipte;
  if (takipte) {
    const T = D[suren], K = KIP[suren];
    const [b, s] = T.durum === 'kayip' ? K.kayip : T.durum === 'duruyor' ? ['Araç duruyor', T.neden || ''] : [K.suruyor(T), T.asistan ? 'Önde engel var, asistan yavaşlattı' : `Hız sınırı ${tr(T.hiz * 3.6)} km/sa`];
    yaz($('b', cT), b); yaz($('small', cT), s); cT.classList.toggle('uy', T.durum !== 'takip');
  } else if (surenKip && D[surenKip].neden) { const n = D[surenKip].neden; uyg.soyle(`${KIP[surenKip].bitti}: ${n.charAt(0).toLocaleLowerCase('tr')}${n.slice(1)}`, 3200); }
  surenKip = suren;

  // Tur çubuğu
  if (S.sure !== turMs) { turMs = S.sure; turT = now; }
  if (S.olay && S.olay.sira !== olaySira) { if (olaySira !== null || S.olay.sira === 1) olayT = now; olaySira = S.olay.sira; } else if (!S.olay) olaySira = 0;
  cS.hidden = !S.acik || takipte || !!acik || !ek.kC.hidden;
  if (!cS.hidden) {
    const taze = S.olay && now - olayT < 3500;
    yaz($('b', cS), S.sure == null ? 'Çizgiden geç' : `Tur ${S.sayi + 1}`);
    yaz($('small', cS), D.neden ? D.neden : taze && S.olay.tur !== 'tur' ? S.olay.yazi : S.son == null ? (S.sure == null ? 'İlk geçiş saati başlatır' : 'İlk tur') : `Son ${sure(S.son)}${S.fark == null ? '' : `, ${farkYazi(S.fark)}`}`);
    cS.classList.toggle('uy', !!D.neden || (taze && S.olay.tur === 'ters'));
    $('.buyuk', cS).hidden = S.sure == null;
  }

  if (KIP[acik]) {
    const T = D[acik], K = KIP[acik], hazir = !T.engel.length && !takipte, uyari = yanit && now - yanitT < 3500 ? yanit : '';
    const m = uyari || (hazir ? K.hazir(T) : T.engel.slice(0, 2).join('<br>'));
    htm($('[data-durum]'), `${hazir && !uyari ? IK.var_ : IK.yok}<span>${m}</span>`); $('[data-durum]').classList.toggle('uy', !hazir || !!uyari);
    tut.setAttribute('aria-disabled', String(!hazir)); yaz($('span', tut), hazir ? K.dugme : K.kapali);
  }
  if (acik === 'tur') {
    yaz($('h2', sS), S.acik ? 'Tur sayacı' : 'Tur ve oyunlar');
    const engel = D.neden && !/hazırlanıyor/.test(D.neden) ? D.neden : '', iki = $('.is-iki');
    iki.hidden = !S.sayi || !S.acik; if (S.sayi) { yaz($(':scope > div:first-child b', iki), sure(S.en_iyi)); yaz($(':scope > div:nth-child(2) b', iki), sure(S.son)); const o = D.bolum.olasi; $('[data-olasi]').hidden = o == null; if (o != null) yaz($('[data-olasi] b'), sure(o)); }
    $('[data-engel]').hidden = !engel || !uyg.arka.g.oz.tur_sayaci; if (engel) htm($('[data-engel]'), `${IK.yok}<span>${engel}</span>`);
    let h; const bas = ek.girisler(uyg.arka.g.oz) + (uyg.arka.g.oz.tur_sayaci ? ek.bolumSecim(D.bolum) : '');
    if (S.acik) h = S.sayi ? `${ek.kocTablo(uyg.arka.son?.koc)}${ek.bolumTablo(D.bolum)}<h3>Bu oturum</h3><ol>${S.turlar.map((x, i) => [x, S.sayi - S.turlar.length + i + 1]).reverse().map(([x, n]) => satirHtml(`Tur ${n}`, '', sure(x), x === S.en_iyi ? 'En iyi' : '')).join('')}</ol>` : `<p>${S.sure == null ? '10 numaralı işaretin yanından geçince ilk tur başlar.' : 'İlk tur sürüyor. Bitince süresi burada görünür.'}</p>`;
    else if (!uyg.arka.g.oz.tur_sayaci) h = bas;
    else if (!gecmis) h = bas + '<div class="is-kemik"></div>'.repeat(4);
    else if (!gecmis.length) h = bas + '<h3 class="is-bas">Önceki oturumlar</h3><p>Henüz kayıtlı tur yok. 10 numaralı işareti pistin kenarına dik koy, yüzü gelen araca baksın. Oturumu başlat ve yanından geç.</p>';
    else h = `${bas}<h3 class="is-bas">Önceki oturumlar</h3><ol>${gecmis.map((g) => satirHtml(gun(g.zaman), `${g.tur} tur`, sure(g.en_iyi), 'En iyi')).join('')}</ol>`;
    htm($('.is-liste'), h);
    turD.hidden = !uyg.arka.g.oz.tur_sayaci; turD.setAttribute('aria-disabled', String(!S.acik && !!engel)); yaz($('span', turD), S.acik ? 'Oturumu bitir' : 'Tur oturumunu başlat'); turD.style.background = S.acik ? '#2a2f36' : '';
  }
}

/* ---------- Döngü: nabız ve saat ---------- */
let sayac = 0;
setInterval(() => {
  if (uyg.arka.ws !== ws) { ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); }
  const D = veri();
  if (!document.hidden) { if (D && Object.keys(KIP).some((k) => D[k].durum !== 'kapali')) gonder('nabiz'); if ((acik || (D && uyg.arka.g.izle && uyg.arka.g.oz.isaret_tanima && uyg.state.ekran === 'kamera')) && ++sayac % 8 === 0) gonder('izle', { kip: acik === 'cizgi' ? 'cizgi' : 'takip' }); }   // ekran kapanırsa nabız durur, araç yumuşakça durur
  ciz(); ek.saat();
  const S = D?.tur; if (S?.acik && S.sure != null && !cS.hidden) yaz($('.buyuk', cS), tr((S.sure + performance.now() - turT) / 1000, 1));
}, 100);
