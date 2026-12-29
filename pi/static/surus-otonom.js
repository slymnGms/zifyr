/* Zifyr sürüş uygulaması, işaretle sürüş: işarete park, pist levhaları, odada konum, aracın gördüğü, kamera ayarı ve çıkış oku.
   Araç tarafı: pi/otonom.py, belge: isaretle-surus.md. surus-isaret.js'ten sonra yüklenir, onun sayfa ve düğme biçimlerini (.is-…) kullanır.
   Sayfa STOP'u ve direksiyonu örtmez. Park düğmesi basılı tutulurken telefon saniyede 10 kez haber verir; parmak kalkınca, sekme arkaya
   geçince ya da bağlantı kopunca araç durur. Duran kipi yalnız yeni bir basış başlatır. surus-asistan.js aynı sayfaya kendi bölümlerini ekler (SAYFA, CIP). */
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const tr = (n, k = 1) => n.toFixed(k).replace('.', ','), cm = (m) => `${Math.round(m * 100)} cm`;
const ik = (d, w = 24) => `<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${d}"></path></svg>`;
const IK = { isaret: ik('M4 4H20V20H4ZM8 8H12V12H8ZM12 12H16V16H12Z'), kapat: ik('M6 6L18 18M18 6L6 18'), geri: ik('M14.5 5L7.5 12L14.5 19'), git: ik('M9.5 5L16.5 12L9.5 19', 20), tamam: ik('M4 12.5L9.5 18L20 7'), dur: ik('M12 3L21 12L12 21L3 12ZM12 8V13M12 16V16.2'), ara: ik('M10.5 4A6.5 6.5 0 1 0 10.5 17A6.5 6.5 0 1 0 10.5 4M15.5 15.5L20 20') };
const DUR_SEC = [0.35, 0.4, 0.6, 0.8];

const stil = document.createElement('style');
stil.textContent = `
.ot-ac{position:absolute;width:48px;height:48px;display:grid;place-items:center;color:#eef1f5;filter:drop-shadow(0 1px 3px #000)}
.ot-sayfa{gap:12px;padding-bottom:12px;box-shadow:0 0 0 1px rgb(255 255 255 / .08),0 8px 24px rgb(4 6 10 / .6)}
.ot-sayfa header{justify-content:flex-start;gap:4px}
.ot-sayfa header h2{flex:1}
.ot-sayfa header [data-don]{margin:0 0 0 -14px}
.ot-ic{flex:1;min-height:0;display:flex;flex-direction:column;gap:12px;overflow:hidden auto;overscroll-behavior:contain;touch-action:pan-y;pointer-events:auto;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}
.ot-ic p{font-size:15px;line-height:20px}
.ot-ic .is-iki b{font-size:28px;line-height:34px;white-space:nowrap;font-variant-numeric:tabular-nums}
.ot-ic .is-satir{align-items:center;min-height:24px;flex-shrink:0}
.ot-ic ul{list-style:none;margin:0;padding:0}
.ot-ic li button{width:100%;min-height:52px;display:flex;align-items:center;gap:12px;text-align:left;font-size:17px;border-top:1px solid #22262c}
.ot-ic li:first-child button{border-top:0}
.ot-ic li span{flex:1}
.ot-ic li small{font-size:14px;line-height:18px;color:#a0a7b1}
.ot-ic li svg{color:#a0a7b1}
.ot-sec{display:flex;gap:8px;border:0;margin:0;padding:0}
.ot-sec legend{padding:0 0 6px;font-size:14px;line-height:18px;color:#a0a7b1}
.ot-sec button{flex:1;height:44px;background:#1b1f24;font-size:15px;font-variant-numeric:tabular-nums}
.ot-sec button[aria-checked=true]{background:#eef1f5;color:#0c0e10;font-weight:600}
.ot-ac2{display:flex;align-items:center;gap:12px;width:100%;min-height:48px;font-size:17px;text-align:left}
.ot-ac2 span{flex:1}
.ot-ac2 i{flex:none;box-sizing:border-box;width:48px;height:28px;padding:3px;background:#3a4049;transition:background-color .15s ease-out}
.ot-ac2 i::before{content:'';display:block;width:22px;height:22px;background:#eef1f5;transition:transform .15s ease-out}
.ot-ac2[aria-checked=true] i{background:#c4231a}
.ot-ac2[aria-checked=true] i::before{transform:translateX(20px)}
.ot-ic .ot-adim{margin:0;font-size:17px;line-height:22px;font-weight:600}
.ot-ayak{display:flex;gap:10px;flex:none}
.ot-alt{display:flex;gap:10px;flex:none}
.ot-alt.tek{flex:1}
.ot-alt button{flex:1;min-height:60px;padding:0 12px;background:#2a2f36;font-size:16px;font-weight:600}
.ot-alt button[data-is=odaSil]{color:#ff8a80}
.ot-sayfa .is-ana{flex:1;width:auto;height:60px;-webkit-user-select:none;user-select:none}
.ot-sayfa .is-ana[data-bas]{touch-action:none}
.ot-sayfa .is-ana i{transition:transform .2s ease-out}
.ot-sayfa canvas{flex:1;min-height:0;width:100%;display:block;background:#14171b}
.ot-cip{position:absolute;top:54px;min-height:52px;display:flex;align-items:center;gap:12px;padding:4px 6px 4px 12px;box-sizing:border-box;background:#14171b;box-shadow:0 0 0 1px rgb(255 255 255 / .1),0 8px 24px rgb(4 6 10 / .6);pointer-events:none}
.ot-cip>svg{flex:none}
.ot-cip span{flex:1;min-width:0}
.ot-cip b{display:block;font-size:17px;line-height:21px;font-weight:600}
.ot-cip small{display:block;font-size:14px;line-height:18px;color:#b4bac3}
.ot-cip button{height:44px;padding:0 14px;background:#2a2f36;font-size:16px;font-weight:600}
@media (prefers-reduced-motion:reduce){.ot-sayfa,.ot-sayfa *,.ot-cip{animation:none!important;transition:none!important}}`;
document.head.append(stil);

const ev = document.createElement('div');
ev.className = 'is koyu';
ev.innerHTML = `
<button class="ot-ac" aria-label="İşaretle sürüş" title="İşaretle sürüş">${IK.isaret}</button>
<div class="ot-cip is-acil" role="status" hidden><svg aria-hidden="true" width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></svg><span><b></b><small></small></span><button hidden>Kaldır</button></div>
<section class="is-sayfa ot-sayfa" role="dialog" aria-labelledby="ot-h" hidden>
  <header><button data-don data-baglam="sayfa" aria-label="Geri">${IK.geri}</button><h2 id="ot-h" tabindex="-1"></h2><button data-kapat aria-label="Kapat">${IK.kapat}</button></header>
  <div class="ot-ic"></div>
  <div class="ot-ayak"><div class="ot-alt" hidden></div><button class="is-ana" data-basma="yok" hidden><i></i><span></span></button></div>
</section>`;
kok.append(ev);
const $ = (s, e = ev) => e.querySelector(s), yaz = (e, m) => { if (e && e.textContent !== m) e.textContent = m; }, htm = (e, m) => { if (e.is_ !== m) { e.is_ = m; e.innerHTML = m; return true; } return false; };
const giris = $('.ot-ac'), sayfa = $('.ot-sayfa'), ic = $('.ot-ic'), alt = $('.ot-alt'), ana = $('.is-ana'), dolum = $('.is-ana i'), cip = $('.ot-cip'), don = $('[data-don]');

let sayfaAd = null, basili = null, basili_ = null, ws = null, donus = null, onceKam = 'on', yanit = '', yanitT = 0, sor = '', levhaSira = null, levhaT = 0, beklenen = null;
const veri = () => uyg.arka.hello && (uyg.arka.son?.otonom || uyg.arka.son?.garaj) && { ...uyg.arka.son.otonom, as: uyg.arka.son.asistan, gr: uyg.arka.son.garaj }, gonder = (is, ek, tur) => uyg.arka.gonder({ type: tur || SAYFA[sayfaAd]?.tur || 'otonom', is, ...ek });
const satir = (im, m, uy, id = '') => `<div class="is-satir${uy ? ' uy' : ''}" role="status"${id}>${im}<span>${m}</span></div>`;
const kemik = '<div class="is-kemik"></div>'.repeat(3);

/* ---------- Sayfalar: ciz(D) bütün hâlleri çizer; ana düğme ve alttaki ikinci düğmeler tek yerden ---------- */
const CIP = [];                                          // surus-asistan.js: (D, now) → çip satırı ya da null
const SAYFA = {
  liste: { baslik: 'İşaretle sürüş', ciz(D) {
    const S = [['park', 'İşarete park', D.park, ''], ['levha', 'Pist levhaları', D.levha, D.levha?.acik ? 'Açık' : 'Kapalı'], ['oda', 'Odada konum', D.oda, D.oda?.durum === 'bos' ? 'Oda öğretilmedi' : ''],
      ['gorus', 'Aracın gördüğü', uyg.arka.g.oz.arac_gorusu, ''], ['kamera', 'Kamera ayarı', D.kamera, D.kamera?.ayarli ? 'Ayarlı' : 'Ayarlanmadı'], ['kendi', 'Kendi sürüş', SAYFA.kendi && D.as, ''], ['garaj', 'Garaja gir, çık', SAYFA.garaj && D.gr, D.gr?.mod ? 'Garaj modu' : D.gr?.hat === 'bagli' ? 'Bağlı' : D.gr?.hat === 'eslesti' ? 'Bağlı değil' : 'Eşleşmedi']].filter((s) => s[2]);
    htm(ic, `<p>Duvara astığın basılı işareti araç kamerasıyla tanır. Karşısına kendi park eder, levhaya uyar ve odadaki yerini bilir.</p><ul>${S.map(([a, b, , d]) => `<li><button data-git="${a}"><span>${b}</span>${d ? `<small>${d}</small>` : ''}${IK.git}</button></li>`).join('')}</ul>`);
  } },
  park: { baslik: 'İşarete park', izle: 'park', kam: true, tutma: { bas: 'parkBas', tut: 'parkTut', birak: 'parkBirak', kip: (D) => D.park }, ciz(D) {
    const P = D.park, suren = P.durum !== 'kapali', engel = P.engel[0] || '', gecici = taze(), sonuc = this.sonuc;
    if (htm(ic, `<div class="is-iki"><div>Kalan yol<b></b></div><div>Ortadan kayma<b></b></div></div>${satir('', '', false, ' data-d')}
      <fieldset class="ot-sec" role="radiogroup"><legend>Duvara uzaklık</legend>${DUR_SEC.map((m) => `<button role="radio" data-dur="${m}">${Math.round(m * 100)} cm</button>`).join('')}</fieldset>
      <p>Direksiyonu araç çevirir, düğmeyi bırakınca durur. Direksiyona ya da gaza dokunursan sürüş sana geçer.</p>`)) ic.scrollTop = 0;
    const [k, y] = ic.querySelectorAll('.is-iki b'); yaz(k, P.kalan == null ? '—' : P.kalan >= 1 ? `${tr(P.kalan, 2)} m` : cm(Math.max(0, P.kalan)));
    yaz(y, P.yan == null ? '—' : Math.abs(P.yan) < 0.01 ? '0 cm' : `${cm(Math.abs(P.yan))} ${P.yan > 0 ? 'sağda' : 'solda'}`);
    const [im, m, uy] = suren ? [IK.isaret, `Yanaşıyor, en çok ${tr(P.hiz * 3.6)} km/sa`, false] : gecici ? [IK.dur, gecici, true] : sonuc ? [sonuc.tamam ? IK.tamam : IK.dur, sonuc.m, !sonuc.tamam]
      : engel ? [IK.dur, engel, true] : [IK.tamam, 'İşaret görünüyor, yol hazır', false];
    const d = $('[data-d]'); htm(d, `${im}<span>${m}</span>`); d.classList.toggle('uy', uy);
    for (const b of ic.querySelectorAll('[data-dur]')) { b.setAttribute('aria-checked', String(Math.abs(+b.dataset.dur - P.dur) < 0.01)); b.disabled = suren; }
    dolum.style.transform = suren && P.bas > 0 && P.kalan != null ? `scaleX(${Math.max(0, Math.min(1, 1 - P.kalan / P.bas)).toFixed(3)})` : '';
    if (sonuc?.tamam && engel && !suren) return { ana: 'Tamam', is: 'kapat' };
    return { ana: suren ? 'Bırakınca durur' : engel ? 'Park edilemiyor' : 'Basılı tut, park et', olmaz: !!engel && !suren, bas: true };
  } },
  levha: { baslik: 'Pist levhaları', ciz(D) {
    const L = D.levha, acik = beklenen ?? L.acik, y = L.yaklasan;
    htm(ic, `<button class="ot-ac2" role="switch" data-levha aria-checked="${acik}"><span>Levhalara uy</span><i></i></button>
      ${L.acik ? L.neden ? satir(IK.dur, L.neden, true) : L.durus ? satir(IK.dur, 'Dur levhasında bekliyor', false) : y ? satir(IK.isaret, `${levhaAd(y)}, ${tr(y.kalan)} m`, false) : L.tavan != null ? satir(IK.isaret, `Levha sınırı ${L.tavan} km/sa`, false) : satir(IK.ara, 'Levha aranıyor', false) : ''}
      <p>Dur levhasında araç çizgiden önce durur, gazı bırakıp yeniden basınca gider. Hız levhası en yüksek hızı düşürür, hiçbir levha hızı yükseltmez.</p><p>Levha gözden kaçabilir. Buna güvenip insanların arasında sürme.</p>`);
    return L.tavan != null ? { alt: [['levhaKaldir', 'Sınırı kaldır']] } : {};
  } },
  oda: { baslik: 'Odada konum', izle: 'oda', kam: true, get buyuk() { return !['bos', 'ogreniyor'].includes(veri()?.oda?.durum); }, ciz(D) {
    const O = D.oda, n = O.isaret.length, g = taze();
    if (O.durum === 'bos') {
      htm(ic, `${g ? satir(IK.dur, g, true) : ''}<p>Oda işaretlerinden (60–71) en az ikisini duvarlara as. Öğretmeyi başlat, sonra aracı odada yavaşça bir tur sür ki her işareti görsün.</p><p>Araç yerini birkaç santim ile yarım metre arasında bir hatayla bilir. Rota tekrarı ve yasak bölgeler bu haritaya göre çalışır.</p>`);
      return { ana: 'Odayı öğretmeye başla', is: 'odaOgren' };
    }
    const og = O.durum === 'ogreniyor', m = og ? [n < 2 ? IK.ara : IK.tamam, n ? `${n} işaret bulundu` : 'İşaret aranıyor', false] : O.durum === 'biliyor' ? [IK.tamam, `Yeri biliniyor, yaklaşık ± ${Math.round(O.hata * 100)} cm`, false]
      : O.durum === 'belirsiz' ? [IK.dur, 'Yeri belirsiz, bir işarete yaklaş', true] : [IK.ara, 'Bir oda işareti aranıyor', false];
    if (!$('canvas', ic) || ic.is_) { ic.is_ = ''; ic.innerHTML = `${satir('', '', false, ' data-d')}<canvas role="img" aria-label="Odanın üstten görünüşü"></canvas>`; }
    const d = $('[data-d]'); htm(d, `${g ? IK.dur : m[0]}<span>${g || m[1]}</span>`); d.classList.toggle('uy', !!g || m[2]);
    odaCiz($('canvas', ic), O);
    if (og) return { ana: 'Bitir ve kaydet', is: 'odaBitir', olmaz: n < 2, alt: [['odaVazgec', 'Vazgeç']] };
    return sor === 'odaSil' ? { alt: [['vazgec', 'Vazgeç'], ['odaSil', 'Evet, haritayı sil']] } : sor === 'odaOgren' ? { alt: [['vazgec', 'Vazgeç'], ['odaOgren', 'Evet, baştan öğret']] } : { alt: [['?odaOgren', 'Baştan öğret'], ['?odaSil', 'Haritayı sil']] };
  } },
  gorus: { baslik: 'Aracın gördüğü', izle: 'gorus', buyuk: true, ciz(D) {
    const G = D.gorus; if (!G) { htm(ic, kemik); return {}; }
    if (!$('canvas', ic)) { ic.is_ = ''; ic.innerHTML = `${satir('', '', false, ' data-d')}<canvas role="img" aria-label="Aracın çevresi"></canvas><p>Parlak yay engelin yeri, soluk yay boş yön, kesikli yay ölçmeyen sensör. Uzun çizgi aracın gideceği yol.</p>`; }
    const d = $('[data-d]'); htm(d, `${G.durum === 'serbest' ? IK.tamam : IK.dur}<span>${G.karar}</span>`); d.classList.toggle('uy', G.durum === 'dur');
    gorusCiz($('canvas', ic), G); return {};
  } },
  kamera: { baslik: 'Kamera ayarı', izle: 'kamera', kam: true, ciz(D) {
    const K = D.kamera, g = taze() || K.hata || '', i = K.adim >= 2 ? 1 : K.adim, uz = i ? '50 cm' : '1 m', sec = (o) => `<div class="is-iki"><div>Yükseklik<b>${tr(o.yukseklik)} cm</b></div><div>Eğim<b>${tr(o.egim)}°</b></div></div>`;
    if (K.sonuc) { htm(ic, `${g ? satir(IK.dur, g, true) : satir(IK.tamam, 'İki ölçü birbirini tutuyor', false)}${sec(K.sonuc)}<p>Kaydedince işaret uzaklıkları ve park çizgileri bu değerlerle hesaplanır.</p>`); return { ana: 'Kaydet', is: 'kameraKaydet', alt: [['kameraBastan', 'Baştan ölç']] }; }
    const olc = K.olcuyor != null;
    htm(ic, `${olc ? satir(IK.ara, `Ölçüyor, araca dokunma`, false) : g ? satir(IK.dur, g, true) : K.neden ? satir(IK.dur, K.neden, true) : satir(K.gorunuyor ? IK.tamam : IK.ara, K.gorunuyor ? 'Park işareti görünüyor' : 'Park işareti aranıyor', false)}
      <h3 class="ot-adim">${i + 1}. ölçü, 2 ölçüden</h3><p>Park sayfasını (No 2) dik tut, alt kenarı yere değsin. Aracın burnunu sayfadan tam ${uz} uzağa, tam karşısına koy. Uzaklığı cetvelle ölç.</p>${sec(K.simdi)}`);
    dolum.style.transform = olc ? `scaleX(${K.olcuyor})` : '';
    return { ana: olc ? 'Ölçüyor' : `${uz} uzaktan ölç`, is: 'kameraOlc', olmaz: !olc && !K.gorunuyor, alt: K.adim ? [['kameraBastan', 'Baştan ölç']] : K.ayarli ? [['kameraFabrika', 'İlk değerlere dön']] : [] };
  } },
};
const levhaAd = (y) => (y.no === 50 ? 'Dur levhası' : y.no === 53 ? 'Sınır bitti levhası' : `${y.hiz} km/sa levhası`);
const taze = () => (yanit && performance.now() - yanitT < 3500 ? yanit : '');

/* ---------- Çizimler ---------- */
const D2 = Math.PI / 180, YAZI = '600 13px Barlow, system-ui, sans-serif', cev = (t) => window.ZDIL?.cevir?.(t) ?? t;
function tuval(c) {
  const r = Math.min(2, devicePixelRatio || 1), W = c.clientWidth, H = c.clientHeight; if (!W || !H) return null;
  if (c.width !== Math.round(W * r) || c.height !== Math.round(H * r)) { c.width = Math.round(W * r); c.height = Math.round(H * r); }
  const x = c.getContext('2d'); x.setTransform(r, 0, 0, r, 0, 0); x.clearRect(0, 0, W, H); x.lineCap = x.lineJoin = 'round'; x.font = YAZI; x.textAlign = 'center'; x.textBaseline = 'middle'; return [x, W, H];
}
/* ek: { P: sığdırılacak noktalar [[ileri, sağ]], ciz(x, X, k) }. c.yer(px, py) dokunulan yeri metreye çevirir */
function odaCiz(c, O, ek) {
  const t = tuval(c); if (!t) return; const [x, W, H] = t, var_ = O.x != null, P = O.isaret.map((q) => [q[1], q[2]]); if (var_) P.push([O.x, O.y]); if (ek) P.push(...ek.P); if (!P.length) P.push([0, 0]);
  const en = [0, 1].map((i) => [Math.min(...P.map((p) => p[i])) - 0.6, Math.max(...P.map((p) => p[i])) + 0.6]), HB = H - 28, k = Math.min(W / (en[1][1] - en[1][0]), HB / (en[0][1] - en[0][0]), 90);      // alt 28 px ölçek çubuğunun
  const X = (a, b) => [W / 2 + (b - (en[1][0] + en[1][1]) / 2) * k, HB / 2 - (a - (en[0][0] + en[0][1]) / 2) * k];      // yukarı: öğretirken aracın baktığı yön
  c.yer = (px, py) => [(HB / 2 - py) / k + (en[0][0] + en[0][1]) / 2, (px - W / 2) / k + (en[1][0] + en[1][1]) / 2]; ek?.ciz(x, X, k);
  for (const [no, a, b, th] of O.isaret) {
    const [px, py] = X(a, b), ux = Math.sin(th), uy = -Math.cos(th), gor = O.gorunen.includes(no);
    x.strokeStyle = gor ? '#eef1f5' : '#7d8590'; x.lineWidth = gor ? 5 : 3; x.beginPath(); x.moveTo(px - uy * 11, py + ux * 11); x.lineTo(px + uy * 11, py - ux * 11); x.stroke();
    x.fillStyle = gor ? '#eef1f5' : '#a0a7b1'; x.fillText(String(no - 59), px - ux * 14, py - uy * 14);
  }
  if (var_) {
    const [px, py] = X(O.x, O.y); if (O.hata) { x.fillStyle = 'rgb(238 241 245 / .12)'; x.beginPath(); x.arc(px, py, Math.min(W, O.hata * k), 0, 7); x.fill(); }
    x.save(); x.translate(px, py); x.rotate(O.yon * D2); x.fillStyle = '#ff3b2f'; x.beginPath(); x.moveTo(0, -13); x.lineTo(8, 9); x.lineTo(0, 5); x.lineTo(-8, 9); x.fill(); x.restore();
  }
  x.strokeStyle = '#a0a7b1'; x.lineWidth = 2; x.beginPath(); x.moveTo(12, H - 12); x.lineTo(12 + k, H - 12); x.stroke(); x.fillStyle = '#a0a7b1'; x.textAlign = 'left'; x.fillText('1 m', 12, H - 24);
}
const ISARET = (n) => (n === 1 ? 'Takip' : n === 2 ? 'Park' : n === 18 ? 'Gel' : n === 50 ? 'Dur' : n === 51 ? '3 km/sa' : n === 52 ? '6 km/sa' : n === 53 ? 'Sınır bitti' : n >= 60 && n <= 71 ? `Oda ${n - 59}` : `No ${n}`);
/* Arkadan ve yukarıdan bakış; geri giderken önden. Uzunluklar metre, araç noktası arka aks, y sağa */
function gorusCiz(c, G) {
  const t = tuval(c); if (!t) return; const [x, W, H] = t, g = uyg.arka.hello.geometry, d = G.yon, orta = (g.front_m - g.rear_m) / 2, e = 38 * D2, ce = Math.cos(e), se = Math.sin(e), F = Math.min(W * 1.05, H * 1.3);
  const pr = (a, b, z = 0) => { const q = (a - orta) * d + 1.5, w = z - 1.5, der = q * ce - w * se; return der < 0.15 ? null : [W / 2 + (F * b * d) / der, H * 0.5 - (F * (q * se + w * ce)) / der]; };
  const cizgi = (P, renk, kal, dolu, kesik) => { const Q = P.map((p) => pr(...p)); if (Q.some((q) => !q)) return; x.beginPath(); Q.forEach((q, i) => (i ? x.lineTo(...q) : x.moveTo(...q))); if (dolu) { x.closePath(); x.fillStyle = dolu; x.fill(); } if (renk) { x.setLineDash(kesik || []); x.strokeStyle = renk; x.lineWidth = kal; x.stroke(); x.setLineDash([]); } };
  for (let i = -5; i <= 5; i++) { for (let j = -2; j < 8; j++) { const a = orta + d * j * 0.5; cizgi([[a, i * 0.5], [a + d * 0.5, i * 0.5]], '#22262c', 1); if (i < 5) cizgi([[a, i * 0.5], [a, i * 0.5 + 0.5]], '#22262c', 1); } }
  for (const [f, r, a, m, st] of G.halka) {
    const bozuk = st === 'lost' || st === 'fault' || st === 'kit', R = bozuk ? 0.35 : m ?? 0.8, yay = [];
    for (let i = -4; i <= 4; i++) { const q = (a + i * 4) * D2; yay.push([f + R * Math.cos(q), r + R * Math.sin(q), 0.03]); }
    cizgi(yay, bozuk ? '#a0a7b1' : m == null ? '#59616c' : m < 0.5 ? '#ff8a80' : '#d5d9df', bozuk ? 2 : m == null ? 1.5 : m < 0.5 ? 4 : 2.5, null, bozuk ? [4, 5] : null);
  }
  if (G.yol.length > 1) cizgi(G.yol.map(([a, b]) => [a, b, 0.01]), '#eef1f5', 4);
  const h = g.body_half_m, on = g.front_m, ar = -g.rear_m, kutu = [[ar, -h], [on - 0.08, -h], [on, -h * 0.5], [on, h * 0.5], [on - 0.08, h], [ar, h]];
  cizgi(kutu.map((p) => [...p, 0.02]), null, 0, '#000'); cizgi([...kutu, kutu[0]].map((p) => [...p, 0.1]), '#c9ced6', 1.5, '#23282e'); cizgi([[0.06, -h * 0.55, 0.15], [0.24, -h * 0.5, 0.15], [0.24, h * 0.5, 0.15], [0.06, h * 0.55, 0.15], [0.06, -h * 0.55, 0.15]], '#7d8590', 1.5, '#14171b');
  for (const [a, b, vur] of G.nokta) { const q = pr(a, b, 0.05); if (!q) continue; x.fillStyle = vur ? '#ff3b2f' : '#eef1f5'; x.beginPath(); x.arc(...q, vur ? 6 : 3.5, 0, 7); x.fill(); if (vur) { x.strokeStyle = '#eef1f5'; x.lineWidth = 1.5; x.stroke(); } }
  x.textAlign = 'center';
  for (const [no, a, b, z, th, boy] of G.isaret) {
    const s = boy * 0.62, ux = -Math.sin(th * D2) * s, uy = Math.cos(th * D2) * s, f = a + g.front_m;
    cizgi([[f, b, 0], [f, b, z]], '#7d8590', 1.5); cizgi([[f - ux, b - uy, z - s], [f + ux, b + uy, z - s], [f + ux, b + uy, z + s], [f - ux, b - uy, z + s]], '#0c0e10', 3, '#eef1f5');
    const q = pr(f, b, z + s); if (q) { const m = cev(ISARET(no)), w = x.measureText(m).width + 12, X = Math.max(w / 2, Math.min(W - w / 2, q[0])); x.fillStyle = '#0c0e10'; x.fillRect(X - w / 2, q[1] - 26, w, 20); x.fillStyle = '#eef1f5'; x.fillText(m, X, q[1] - 16); }
  }
}
/* Ok: gidilecek yön ve direksiyon. Yukarı: ileri; geri oku aynı eğrinin aşağı bakanı */
const okYol = (o) => { const s = o.yon, k = o.dir * 12, y = (n) => 20 - s * n; return `<path d="M20 ${y(-15)}C20 ${y(-4)} ${20 + k * 0.2} ${y(4)} ${20 + k} ${y(14)}"></path><path d="M${20 + k - 7 + k * 0.1} ${y(9 - (k > 0 ? -2 : k < 0 ? 5 : 0))}L${20 + k} ${y(14)}L${20 + k + 7 + k * 0.1} ${y(9 - (k < 0 ? -2 : k > 0 ? 5 : 0))}"></path>`; };
const DIR = { 0: 'düz', 0.5: 'hafif sağa', 1: 'sağa kır', '-0.5': 'hafif sola', '-1': 'sola kır' };
const SIMGE = { dur: '<path d="M13 5H27L35 13V27L27 35H13L5 27V13Z"></path><path d="M12 20H28"></path>', hiz: '<circle cx="20" cy="20" r="15"></circle>', yok: '<path d="M20 5L35 20L20 35L5 20ZM20 13V21M20 26V26.2"></path>' };

function cipCiz(D, E, now) {
  let q = null; const C = D.cikis, L = D.levha, baska = !!document.querySelector('.is-cubuk:not([hidden])');
  if (C) q = C.ok ? [okYol(C.ok), `${C.ok.yon > 0 ? 'İleri' : 'Geri'}, ${DIR[C.ok.dir]}`, `${C.ok.yer >= 1.5 ? 'En az 1,5 m' : `${tr(C.ok.yer)} m`} açık görünüyor`] : [SIMGE.yok, 'Çıkış bulunamadı', C.neden];
  else if (L?.acik) {
    if (levhaSira !== null && L.sira !== levhaSira) levhaT = now; levhaSira = L.sira;
    if (L.durus) q = [SIMGE.dur, 'Dur levhası', 'Gazı bırakıp yeniden basınca gider'];
    else if (L.yaklasan) q = [L.yaklasan.no === 50 ? SIMGE.dur : hizSimge(L.yaklasan.hiz), levhaAd(L.yaklasan), `${tr(L.yaklasan.kalan)} m ileride`];
    else if (L.tavan != null) q = [hizSimge(L.tavan), `En çok ${L.tavan} km/sa`, 'Levha sınırı', true];
    else if (L.olay && levhaT && now - levhaT < 2500) q = [SIMGE.hiz, L.olay, ''];
    else if (L.neden && !uyg.arka.son.locked) q = [SIMGE.yok, 'Levhalar okunmuyor', L.neden];
  }
  for (const f of CIP) q = f(D, now, q) || q;
  cip.hidden = !q || baska || !['kamera', 'surus'].includes(E) || !!document.querySelector('.is-perde:not([hidden])');
  if (cip.hidden) return; htm($('svg', cip), q[0]); yaz($('b', cip), q[1]); yaz($('small', cip), q[2]); $('button', cip).hidden = !q[3];
}
const hizSimge = (n) => (n == null ? SIMGE.hiz : `${SIMGE.hiz}<text x="20" y="26" text-anchor="middle" fill="currentColor" stroke="none" font-size="17" font-weight="700">${n}</text>`);

/* ---------- Sayfa ---------- */
const izle = () => { const S = SAYFA[sayfaAd]; if (S.izle) gonder('izle', { ne: S.izle, ...S.izleEk?.() }); };
function git(ad) {
  const kam = SAYFA[ad].kam; yanit = sor = ''; birak(); if (SAYFA[ad].tutma) SAYFA[ad].sonuc = null; SAYFA[ad].gir?.();
  sayfaAd = ad; ic.is_ = ''; ic.innerHTML = ''; dolum.style.transform = ''; yaz($('h2'), SAYFA[ad].baslik); ev.eski = '';
  don.hidden = ad === 'liste'; if (kam && uyg.state.kam !== (kam === true ? 'on' : kam)) { uyg.setState({ kam: kam === true ? 'on' : kam, pip: false }); uyg.arka.kamera?.(); }
  izle(); ciz(); ic.scrollTop = 0; $('h2').focus({ preventScroll: true });
}
function ac() { donus = document.activeElement; onceKam = uyg.state.kam; sayfa.hidden = false; sayfa.classList.add('is-acil'); git(veri()?.gr?.mod && SAYFA.garaj ? 'garaj' : 'liste'); }      // garaj modu açıkken doğrudan oraya
function kapat() {
  if (!sayfaAd) return; birak(); sayfaAd = null; sayfa.hidden = true;
  if (uyg.state.kam !== onceKam) { uyg.setState({ kam: onceKam }); if (uyg.state.ekran === 'kamera') uyg.arka.kamera?.(); }
  ciz(); donus?.focus?.({ preventScroll: true });
}
function basla() {
  const S = SAYFA[sayfaAd], T = S?.tutma, P = T && veri() && T.kip(veri()); if (!P || basili) return;
  if (P.engel.length) { yanit = P.engel[0]; yanitT = performance.now(); ciz(); return; }
  S.sonuc = null; yanit = ''; gonder(T.bas, T.ek?.()); navigator.wakeLock?.request('screen').catch(() => {});
  basili = setInterval(() => gonder(T.tut), 100); basili_ = S; ciz();
}
function birak() { if (!basili) return; clearInterval(basili); basili = null; gonder(basili_.tutma.birak, null, basili_.tur || 'otonom'); }

giris.addEventListener('click', ac); don.addEventListener('click', () => git(SAYFA[sayfaAd].ust || 'liste')); $('[data-kapat]').addEventListener('click', kapat); $('button', cip).addEventListener('click', () => gonder('levhaKaldir', null, 'otonom'));
ana.addEventListener('pointerdown', (e) => { if (e.button || !ana.hasAttribute('data-bas')) return; try { ana.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } basla(); });
for (const o of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) ana.addEventListener(o, birak);
ana.addEventListener('keydown', (e) => { if (ana.hasAttribute('data-bas') && (e.code === 'Enter' || e.code === 'Space')) { e.preventDefault(); if (!e.repeat) basla(); } });
ana.addEventListener('keyup', (e) => { if (e.code === 'Enter' || e.code === 'Space') birak(); });
ana.addEventListener('click', () => { if (ana.is === 'kapat') kapat(); else if (ana.is?.[0] === '!') { SAYFA[sayfaAd].yerel(ana.is.slice(1)); ciz(); } else if (ana.is && ana.getAttribute('aria-disabled') !== 'true') gonder(ana.is); });
ic.addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.git) git(b.dataset.git);
  else if (b.dataset.dur) gonder('parkDur', { m: +b.dataset.dur });
  else if ('levha' in b.dataset) { beklenen = b.getAttribute('aria-checked') !== 'true'; gonder('levha', { acik: beklenen }); setTimeout(() => { beklenen = null; }, 700); ciz(); }
});
alt.addEventListener('click', (e) => { const is = e.target.closest('button')?.dataset.is; if (!is) return; if (is[0] === '?') sor = is.slice(1); else { sor = ''; if (is[0] === '!') SAYFA[sayfaAd].yerel(is.slice(1)); else if (is !== 'vazgec') gonder(is); } ciz(); });
addEventListener('keydown', (e) => { if (sayfaAd && e.code === 'Escape') { e.stopImmediatePropagation(); e.preventDefault(); if (sayfaAd === 'liste') kapat(); else git(SAYFA[sayfaAd].ust || 'liste'); } }, true);
document.addEventListener('visibilitychange', () => { if (document.hidden) birak(); });
addEventListener('blur', birak); addEventListener('pagehide', birak);
function mesaj(m) { const d = JSON.parse(m.data); if (['asistanYanit', 'garajYanit'].includes(d.type)) SAYFA[sayfaAd]?.yanit?.(d); if (!['otonomYanit', 'asistanYanit', 'garajYanit'].includes(d.type) || d.tamam) return; yanit = d.yazi; yanitT = performance.now(); beklenen = null; if (/Bas$/.test(d.is)) birak(); if (!sayfaAd || sayfaAd === 'levha') uyg.soyle(d.yazi, 3200); ciz(); }

function yerles(V, park) {
  const buyuk = !!SAYFA[sayfaAd]?.buyuk, tam = !!SAYFA[sayfaAd]?.tam, serit = buyuk && !!document.querySelector('.krm-serit:not([hidden])'), iz = V.ekT + V.yan + park + sayfaAd + buyuk + tam + serit; if (ev.eski === iz) return; ev.eski = iz; ev.style.cssText = V.ekT;
  const W = parseFloat(ev.style.width), H = parseFloat(ev.style.height), yatay = W > H * 1.08, sol = parseFloat(V.yan);
  giris.style.cssText = yatay ? (V.g.sade ? 'right:146px;top:60px' : 'left:244px;top:60px') : V.g.sade ? `right:${sol + 8}px;top:${V.kamH - 156}px` : `left:${sol + 183}px;bottom:394px`;
  cip.style.cssText = yatay ? `left:${sayfaAd ? 364 : W / 2 - 120}px;width:340px` : `left:${sol + 12}px;width:366px`;
  const R = document.documentElement.style; R.setProperty('--krm-ust', buyuk && !yatay ? '56px' : ''); R.setProperty('--krm-sol', sayfaAd && !tam && yatay ? '352px' : '');      // uyarı şeridi sayfanın başlığını örtmez
  const ust = buyuk ? (serit ? 94 : 56) : Math.max(56, Math.min(V.kamH, H - 236 - 372));
  sayfa.classList.toggle('tam', tam);                    // yanıma gel: işaret bütün ekranı kaplar
  sayfa.style.cssText = tam ? 'inset:0' : yatay ? 'left:12px;width:340px;top:56px;bottom:8px' : `left:${sol}px;width:390px;bottom:236px;top:${ust}px`;
}
function ciz() {
  const V = uyg.V, D = veri(), E = uyg.state.ekran, bagli = !!D && uyg.state.on && ['kamera', 'surus'].includes(E);
  if (V.ekT) yerles(V, E === 'park');
  if (!bagli) { if (sayfaAd) kapat(); ev.hidden = true; return; }
  ev.hidden = false; const now = performance.now(), g = uyg.arka.g.oz;
  if (sayfaAd && E !== 'kamera') { kapat(); return; }
  for (const [ad, S] of Object.entries(SAYFA)) {                      // kip durdu: nedeni sayfasında, sayfası kapalıysa kısa bildirimde
    const K = S.tutma?.kip(D); if (!K) continue;
    if (S.sira !== undefined && K.sira !== S.sira) { S.sonuc = { m: K.neden, tamam: K.tamam }; if (basili && basili_ === S) { clearInterval(basili); basili = null; } if (sayfaAd !== ad) uyg.soyle(K.neden, 3200); }
    S.sira = K.sira;
  }
  const s = uyg.arka.son, kendi = s.isaret && (s.isaret.takip.durum !== 'kapali' || s.isaret.cizgi.durum !== 'kapali') || s.geriIz && s.geriIz.durum !== 'kapali' || s.cekim?.hareket && s.cekim.hareket.durum !== 'kapali' || !sayfaAd && ['gezinti', 'rota', 'yerPark', 'sallan', 'gel'].some((k) => D.as?.[k] && D.as[k].durum !== 'kapali') || !sayfaAd && !!D.gr && ['gidiyor', 'yanasiyor', 'hizalaniyor', 'cikiyor'].includes(D.gr.durum);
  giris.hidden = E !== 'kamera' || !!sayfaAd || kendi || !(D.park || D.as || D.levha || D.oda || D.kamera || D.gr || g.arac_gorusu) || !!document.querySelector('.is-perde:not([hidden]),.ge-sayfa:not([hidden]),.ch-sayfa:not([hidden])');
  cipCiz(D, E, now); if (!sayfaAd) return;
  const S = SAYFA[sayfaAd]; if (S.var ? !S.var(D) : S.izle && sayfaAd !== 'gorus' && !D[sayfaAd]) { git(S.ust || 'liste'); return; }
  const y = S.ciz(D) || {};
  ana.hidden = !y.ana; ana.is = y.is || ''; if (y.ana) { yaz($('span', ana), y.ana); ana.setAttribute('aria-disabled', String(!!y.olmaz)); ana.toggleAttribute('data-bas', !!y.bas); }
  alt.hidden = !y.alt?.length; alt.classList.toggle('tek', !y.ana); ana.parentNode.hidden = alt.hidden && ana.hidden; if (y.alt) htm(alt, y.alt.map(([a, b]) => `<button data-is="${a}">${b}</button>`).join(''));
}
let sayac = 0;
setInterval(() => {
  if (uyg.arka.ws !== ws) { birak(); ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); }
  if (sayfaAd && !document.hidden && ++sayac % 8 === 0) izle();
  ciz();
}, 100);

export { SAYFA, CIP, IK, SIMGE, uyg, stil, ic, dolum, $, htm, yaz, satir, tr, cm, veri, gonder, git, odaCiz, taze, ciz };
export const soru = () => sor, acikSayfa = () => sayfaAd, uyar = (m) => { yanit = m; yanitT = performance.now(); ciz(); };
