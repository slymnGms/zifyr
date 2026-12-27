/* Zifyr sürüş uygulaması, sürüş yardımcıları: yanıma gel, sallanarak kurtulma, buradan sığar mıyım, zemin tanıma ve yokuş uyarısı.
   Araç tarafı: pi/gel.py, sallan.py, gecit.py, zemin_tani.py, yokus_birak.py, belge: kendi-surus.md. Sayfa ve basılı tutma düğmesi
   surus-otonom.js'indir, "Kendi sürüş" listesi surus-asistan.js'in. */
import { SAYFA, CIP, IK, SIMGE, uyg, stil, ic, $, htm, satir, tr, cm, veri, gonder, taze, ciz, soru, uyar } from './surus-otonom.js';
import { KEND, kip, surus, durumYaz } from './surus-asistan.js';

stil.textContent += `
.ot-sayfa.tam{z-index:5;background:#fff;color:#14171b;box-shadow:none;padding:max(12px,env(safe-area-inset-top)) 16px max(16px,env(safe-area-inset-bottom))}
.ot-sayfa.tam header{display:none}
.ot-sayfa.tam .ot-ic{align-items:center;justify-content:center}
.ot-sayfa.tam .ot-ic>svg{flex:none;width:min(55mm*1.6,100% - 28px,62vh);height:auto}
.ot-sayfa.tam .is-satir{color:#14171b}
.ot-sayfa.tam .is-satir.uy{color:#b3221a}
.ot-sayfa.tam .is-ana{height:min(140px,24vh)}
.ot-ic canvas.ya-kare{flex:none;width:100%;height:auto;aspect-ratio:4/3;touch-action:none;cursor:crosshair}
.ot-ic .ya-karar{margin:0;font-size:28px;line-height:34px;font-weight:600}`;

/* 18 numaralı işaret (AprilTag 36h11), aracın kamerası için: siyah kare 8 birim. Beyaz kenar tarayıcının zeminidir */
const ISARET = '<svg viewBox="0 0 8 8" shape-rendering="crispEdges" role="img" aria-label="Aracın izlediği işaret"><path fill="#000" d="M0 0H8V8H0Z"></path><path fill="#fff" d="M1 1h1v1h-1zM5 1h1v1h-1zM4 2h1v1h-1zM1 3h3v1h-3zM6 3h1v1h-1zM2 4h1v1h-1zM5 4h1v1h-1zM2 5h5v1h-5zM2 6h1v1h-1zM4 6h2v1h-2z"></path></svg>';
const ZEMIN = { hali: 'Halı', parke: 'Parke', asfalt: 'Asfalt' }, GIBI = { hali: 'Zemin halı gibi', parke: 'Zemin parke gibi', asfalt: 'Zemin asfalt gibi' }, KARAKTER = { hali: 'Halı', kaygan: 'Kaygan', normal: 'Normal' };
const YOKUS = { duruyor: 'Yokuşta duruyor', kayiyor: 'Araç yokuşta kayıyor' };

const gel = kip('gel', 'gelBas'), gelYerel = gel.yerel;
Object.assign(SAYFA, {
  gel: { baslik: 'Yanıma gel', ...gel, goster: false, get tam() { return this.goster; }, gir() { this.onay = this.goster = false; },
    yerel(n) { if (n === 'goster' || n === 'gizle') { this.goster = n === 'goster'; this.sonuc = null; ic.is_ = ''; } else if (n === 'stop') uyg.durdur(); else { gelYerel.call(this, n); if (n === 'tamam') this.goster = false; } },
    ciz({ as: A }) {
      const K = A.gel, yakin = K.kalan == null ? 'Geliyor' : `Geliyor, ${tr(K.kalan)} m kaldı`;
      if (!this.goster) {
        const g = taze(), sor = A.dusmeYok && !this.onay;
        htm(ic, `${g ? satir(IK.dur, g, true) : sor ? satir(IK.dur, 'Düşme sensörü yok: merdiveni ve masa kenarını görmez', true) : ''}<p>Telefonun ekranında bir işaret açılır. Ekranı araca çevir, yerden 10–40 cm yükseklikte tut ve düğmeye basılı tut. Araç yavaşça gelir, bir metre kala durur.</p><p>İşareti yaklaşık 1,5 metreden görür. Ekran parlaklığını aç. Düğmeyi bırakınca ya da işaret kaybolunca durur.</p>`);
        return sor ? { ana: 'Yakında kenar yok', is: '!onay' } : { ana: 'İşareti göster', is: '!goster' };
      }
      if (!$('svg[role=img]', ic)) { ic.is_ = ''; ic.innerHTML = `${ISARET}${satir('', '', false, ' data-d')}`; }
      const [d, y] = surus(this, K, 'Basılı tut, gelsin', yakin); durumYaz(d);
      return { ...y, alt: K.durum !== 'kapali' ? [['!stop', 'STOP']] : [['!gizle', 'Kapat']] };
    } },
  sallan: { baslik: 'Sallanarak kurtulma', ...kip('sallan', 'sallanBas'), ciz({ as: A }) {
    const K = A.sallan, [d, y] = surus(this, K, 'Basılı tut, kurtulsun', K.hamle ? `Hamle ${K.hamle} / ${K.say}` : 'Hazırlanıyor');
    htm(ic, `${satir('', '', false, ' data-d')}<p>Takılan araç kısa ileri geri hamlelerle kurtulmaya çalışır, en çok ${K.say} hamle. Kurtulunca kendiliğinden durur.</p><p>Önünde ve arkasında en az 55 cm boş yer olsun. Tekerlere dokunma. Kurtulamazsa aracı elle kaldır.</p>`);
    durumYaz(d); return y;
  } },
  gecit: { baslik: 'Buradan sığar mıyım', ...KEND, izle: 'gecit', buyuk: true, var: (D) => D.as?.gecit, gir() { this.nokta = []; this.son = this.hata = null; this.al(); },
    async al() {                                               // tek kare dondurulur: araç dururken dokunulan yer kaymasın
      this.nokta = []; this.son = this.hata = this.resim = null; const sira = this.no = (this.no || 0) + 1;
      try {
        const r = await fetch('/cekim/kare', { cache: 'no-store' }); if (!r.ok) throw new Error();
        const im = new Image(), a = URL.createObjectURL(await r.blob()); im.src = a; await im.decode(); URL.revokeObjectURL(a); if (sira === this.no) this.resim = im;
      } catch { if (sira === this.no) this.hata = 'Kameradan görüntü gelmiyor'; }
      ciz();
    },
    yerel(n) { if (n === 'al') this.al(); else if (n === 'olc') { this.son = null; gonder('gecitOlc', { sol: this.nokta[0], sag: this.nokta[1] }); } },
    yanit(d) { if (d.gecit) this.son = d.gecit; },
    ciz({ as: A }) {
      const S = this.son, g = taze() || this.hata, n = this.nokta.length;
      if (!$('canvas', ic)) { ic.is_ = ''; ic.innerHTML = '<canvas class="ya-kare" tabindex="0" role="img" aria-label="Aracın önü. Boşluğun iki kenarına dokun, ok tuşlarıyla son noktayı kaydır"></canvas><div data-s></div>'; }
      htm($('[data-s]', ic), S && !g ? `<p class="ya-karar" role="status">${{ sigar: 'Sığar', sigmaz: 'Sığmaz', emin_degil: 'Emin değilim' }[S.karar]}</p><p>${S.neden || `Araç ${cm(S.arac)} genişliğinde.`}</p>${S.en_az != null ? `<p>${S.en_cok == null ? `Boşluk en az ${cm(S.en_az)}` : `Boşluk ${Math.round(S.en_az * 100)}–${cm(S.en_cok)}`}</p>` : ''}<p>Yüksekliğe bakmaz.</p>`
        : `${satir(g ? IK.dur : this.resim ? IK.isaret : IK.ara, g || (!this.resim ? 'Görüntü bekleniyor' : n < 2 ? 'Boşluğun iki kenarına, yere değdikleri yerden dokun' : 'Noktaları sürükleyip düzeltebilirsin'), !!g)}<p>Çizgiler aracın yerdeki genişliğidir. En iyi sonuç boşluğa 60 cm kala alınır.</p>${A.gecit.ayarli ? '' : '<p>Önce kamera ayarını yaparsan daha kesin söyler.</p>'}`);
      kareCiz($('canvas', ic), this, A.gecit.cizim || []);
      return this.hata || S ? { ana: this.hata ? 'Yeniden dene' : 'Yeni görüntü al', is: '!al' } : { ana: 'Sığar mı?', is: '!olc', olmaz: n < 2, alt: [['!al', 'Yeni görüntü al']] };
    } },
  zemin: { baslik: 'Zemini tanıma', ...KEND, izle: 'zemin', var: (D) => D.as?.zemin, sec: 'hali', yerel(n) { const Z = veri().as.zemin; if (n === 'sec' && Z.oneri) uyg.arka.gonder({ type: 'karakter', ad: Z.oneri }); else if (n === 'ogren') gonder('zeminOgren', { zemin: this.sec }); },
    ciz({ as: A }) {
      const Z = A.zemin, g = taze(), O = Z.ogreniyor;
      if (!Z.olculur) { htm(ic, satir(IK.dur, 'Bu hareket sensörü titreşimi ölçemiyor', true)); return {}; }
      if (soru() === 'zeminSil') { htm(ic, satir(IK.dur, 'Öğretilen zeminler silinsin mi?', true)); return { alt: [['vazgec', 'Vazgeç'], ['zeminSil', 'Evet, sil']] }; }
      if (O) { htm(ic, `${satir(IK.isaret, `${ZEMIN[O.ad]} öğreniliyor, %${Math.round(O.pay * 100)}`, false)}<p>Bu zeminde yaklaşık 12 saniye, sabit hızla ve düz sür.</p>`); return { alt: [['zeminVazgec', 'Vazgeç']] }; }
      htm(ic, `${g ? satir(IK.dur, g, true) : Z.tur ? satir(IK.tamam, GIBI[Z.tur], false) : satir(IK.ara, 'Zemin daha tanınmadı, düz sür', false)}
        ${Z.oneri ? `<p>${KARAKTER[Z.oneri]} karakteri öneriliyor. Karakter kendiliğinden değişmez.</p>` : '<p>Titreşimden zemini tahmin eder ve uygun karakteri önerir. Islak zemini anlayamaz.</p>'}
        <fieldset class="ot-sec" role="radiogroup"><legend>Öğretilecek zemin</legend>${Object.entries(ZEMIN).map(([a, b]) => `<button role="radio" data-zemin="${a}" aria-checked="${a === this.sec}">${b}</button>`).join('')}</fieldset>
        <p>${Z.ogretilen.length ? `${Z.ogretilen.length} zemin öğretildi` : 'Kendi zeminini öğretince daha doğru tanır.'}</p>`);
      return Z.oneri ? { ana: `${KARAKTER[Z.oneri]} karakterini seç`, is: '!sec', alt: [['zeminSus', 'Şimdi değil']] } : { ana: 'Zemini öğret', is: '!ogren', alt: Z.ogretilen.length ? [['?zeminSil', 'Öğretilenleri sil']] : [] };
    } },
});
for (const s of [['gel', 'Yanıma gel'], ['sallan', 'Sallanarak kurtulma'], ['gecit', 'Buradan sığar mıyım'], ['zemin', 'Zemini tanıma']]) SAYFA.kendi.ek.push(s);

/* Dondurulmuş kare, aracın yerdeki genişliği, iki nokta; sürüklerken üstte büyüteç */
function kareCiz(c, S, yol) {
  const r = Math.min(2, devicePixelRatio || 1), W = c.clientWidth, H = c.clientHeight; if (!W) return;
  const iz = [W, H, S.no, !!S.resim, JSON.stringify(S.nokta), S.tut, yol.length].join(); if (c.iz === iz) return; c.iz = iz;
  c.width = W * r; c.height = H * r; const x = c.getContext('2d'); x.scale(r, r); x.lineCap = x.lineJoin = 'round'; if (!S.resim) return;
  x.drawImage(S.resim, 0, 0, W, H);
  const cift = (f, renk = '#eef1f5') => { for (const [k, w] of [['rgb(7 8 10 / .75)', 5], [renk, 2]]) { x.strokeStyle = k; x.lineWidth = w; x.beginPath(); f(); x.stroke(); } };
  cift(() => { for (const i of [0, 1]) yol.forEach((q, j) => x[j ? 'lineTo' : 'moveTo'](q[i] * W, q[2] * H)); });
  const arti = (u, v, b) => cift(() => { x.moveTo(u - b, v); x.lineTo(u + b, v); x.moveTo(u, v - b); x.lineTo(u, v + b); }, '#ff8a80');
  S.nokta.forEach(([u, v]) => arti(u * W, v * H, 12)); if (S.nokta.length > 1) cift(() => S.nokta.forEach(([u, v], i) => x[i ? 'lineTo' : 'moveTo'](u * W, v * H)), '#ff8a80');
  const p = S.nokta[S.tut]; if (!p) return;
  const R = 52, X = p[0] < 0.5 ? W - R - 8 : R + 8, Y = R + 8, z = 3; x.save(); x.beginPath(); x.arc(X, Y, R, 0, 7); x.clip(); x.fillStyle = '#14171b'; x.fill();
  x.drawImage(S.resim, X - p[0] * W * z, Y - p[1] * H * z, W * z, H * z); arti(X, Y, 14); x.restore(); cift(() => x.arc(X, Y, R, 0, 7));
}
/* Dokunmak noktayı koyar ya da en yakınını seçer; sürüklemek yarı hızla kaydırır, parmak noktayı örtmesin */
const G = SAYFA.gecit, kis = (n) => Math.max(0, Math.min(1, n)); let bas = null;
const kaydir = (i, u, v) => { G.nokta[i] = [kis(u), kis(v)]; G.son = null; ciz(); };
ic.addEventListener('pointerdown', (e) => {
  const c = e.target.closest('canvas.ya-kare'); if (!c || !G.resim) return; const k = c.getBoundingClientRect(), u = (e.clientX - k.left) / k.width, v = (e.clientY - k.top) / k.height;
  let i = G.nokta.length, yeni = i < 2; if (!yeni) { const d = G.nokta.map((p) => Math.hypot((p[0] - u) * k.width, (p[1] - v) * k.height)); i = d[0] <= d[1] ? 0 : 1; yeni = d[i] > 44; }
  if (yeni) G.nokta[i] = [kis(u), kis(v)]; G.tut = i; const n = G.nokta[i]; bas = { i, x: e.clientX, y: e.clientY, u: n[0], v: n[1], k }; try { c.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } c.focus({ preventScroll: true }); kaydir(i, n[0], n[1]);
});
ic.addEventListener('pointermove', (e) => { if (bas) kaydir(bas.i, bas.u + (e.clientX - bas.x) / bas.k.width / 2, bas.v + (e.clientY - bas.y) / bas.k.height / 2); });
for (const o of ['pointerup', 'pointercancel']) ic.addEventListener(o, () => { if (bas) { bas = null; G.tut = null; ciz(); } });
ic.addEventListener('keydown', (e) => {
  const y = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], i = G.nokta?.length - 1; if (!y || !(i >= 0) || !e.target.closest('canvas.ya-kare')) return;
  e.preventDefault(); e.stopPropagation(); const [u, v] = G.nokta[i]; kaydir(i, u + y[0] / 640, v + y[1] / 480);
});
ic.addEventListener('click', (e) => { const z = e.target.closest('[data-zemin]')?.dataset.zemin; if (z) { SAYFA.zemin.sec = z; ciz(); } });

/* Çipler: kayma her şeyin önünde; ötekiler yalnız başka çip yokken ve kısa süre */
let onceki = '', oneriT = 0;
CIP.push(({ as: A }, now, q) => {
  if (!A) return null; const Y = A.yokus, o = A.sallan?.oneri ? 'sallan' : A.zemin?.oneri || '';
  if (o !== onceki) { onceki = o; oneriT = now; }
  if (Y?.durum === 'kayiyor') return [SIMGE.dur, YOKUS.kayiyor, 'Tekere takoz koy'];
  if (q) return null;
  if (Y) return [SIMGE.yok, YOKUS.duruyor, Y.yon === 'arka' ? 'Geriye kayabilir, tekere takoz koy' : 'Öne kayabilir, tekere takoz koy'];
  if (o === 'sallan') return [SIMGE.yok, 'Araç takılmış olabilir', 'Kendi sürüş sayfasında kurtulmayı dene'];
  return o && now - oneriT < 8000 ? [SIMGE.hiz, GIBI[A.zemin.tur], `${KARAKTER[o]} karakteri öneriliyor`] : null;
});
