/* Zifyr sürüş uygulaması, kendi sürüş: gezinti, rota tekrarı, yer bulup park etme, mesafe koruma ve konvoy, yasak bölgeler, oda taslağı, pist mimarı (ruya.md);
   bir de hareketli engel ve yasak bölge uyarısı. Araç tarafı: pi/asistan.py, belge: kendi-surus.md. Sayfa, basılı tutma düğmesi ve çip
   surus-otonom.js'indir; burada yalnız bölümler var. Düşme sensörü takılı değilse her açılışta önce uyarı onaylanır. */
import { SAYFA, CIP, IK, SIMGE, uyg, stil, ic, dolum, $, htm, yaz, satir, tr, cm, veri, gonder, git, odaCiz, taze, ciz, soru, uyar } from './surus-otonom.js';

stil.textContent += `
.ot-ic .as-kod{display:flex;gap:8px}
.ot-ic .as-kod input{flex:1;min-width:0;height:44px;box-sizing:border-box;padding:0 12px;border:1px solid #3a4049;background:#14171b;color:#eef1f5;font:600 17px/1 ui-monospace,Menlo,monospace;letter-spacing:.06em;text-transform:uppercase}
.ot-ic .as-kod button{height:44px;padding:0 14px;background:#2a2f36;font-size:16px;font-weight:600}
.ot-ic label.as-ad,.ot-ic h3{margin:0;font-size:15px;line-height:20px;font-weight:600}
.ot-ic output{font:600 20px/28px ui-monospace,Menlo,monospace;letter-spacing:.06em}
.ot-alt button[data-is$=Sil]{color:#ff8a80}
.ot-sayfa canvas[data-dokun]{min-height:200px;touch-action:manipulation;cursor:crosshair}
@media (orientation:landscape) and (max-height:500px){.ot-ic:has([data-tur]){display:grid;grid-template-columns:minmax(0,1fr) 88px;align-content:start;column-gap:12px}.ot-ic:has([data-tur])>[data-d],.ot-ic:has([data-tur])>p{grid-column:1/-1}.ot-sayfa canvas[data-dokun]{height:128px;min-height:0}[data-tur] .ot-sec{flex-direction:column}[data-tur] .ot-sec button{flex:none}[data-tur] legend{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}`;

export { KEND, kip, surus, durumYaz };
const KEND = { tur: 'asistan', ust: 'kendi' }, YAN = { on: 'Önde hareket var', arka: 'Arkada hareket var', sol: 'Solda hareket var', sag: 'Sağda hareket var' };
const durumYaz = ([im, m, uy]) => { const d = $('[data-d]', ic); htm(d, `${im}<span>${m}</span>`); d.classList.toggle('uy', !!uy); };
const secim = (ad, baslik, L, secili, kapali) => `<fieldset class="ot-sec" role="radiogroup"><legend>${baslik}</legend>${L.map(([a, b]) => `<button role="radio" data-${ad}="${a}" aria-checked="${a === secili}"${kapali ? ' disabled' : ''}>${b}</button>`).join('')}</fieldset>`;
const tuvalKur = (etiket, dokun, alt = '') => { if (!$('canvas', ic)) { ic.is_ = ''; ic.innerHTML = `${satir('', '', false, ' data-d')}<canvas role="img" aria-label="${etiket}"${dokun ? ' data-dokun' : ''}></canvas>${alt}`; } return $('canvas', ic); };

/* Üç sürüş kipinin ortak düğmesi: S sayfa, K kipin telemetrisi. Dönüş: [durum satırı, düğme] */
function surus(S, K, yazi, suruyor) {
  const engel = K.engel[0] || '', g = taze(), suren = K.durum !== 'kapali';
  if (suren) return [[IK.isaret, suruyor, false], { ana: 'Bırakınca durur', bas: true }];
  if (g) return [[IK.dur, g, true], { ana: yazi, bas: true, olmaz: !!engel }];
  if (S.sonuc && !(engel && S.sonuc.m === 'Düğmeyi bıraktın')) return [[S.sonuc.tamam ? IK.tamam : IK.dur, S.sonuc.m, !S.sonuc.tamam && S.sonuc.m !== 'Düğmeyi bıraktın'], S.sonuc.tamam ? { ana: 'Tamam', is: '!tamam' } : { ana: yazi, bas: true, olmaz: !!engel }];
  if (engel) return [[IK.dur, engel, true], { ana: yazi, bas: true, olmaz: true }];
  if (veri().as.dusmeYok && !S.onay) return [[IK.dur, 'Düşme sensörü yok: merdiveni ve masa kenarını görmez', true], { ana: 'Yakında kenar yok', is: '!onay' }];
  return [[IK.tamam, 'Yol hazır', false], { ana: yazi, bas: true }];
}
const kip = (ad, is) => ({ ...KEND, izle: ad, var: (D) => D.as?.[ad], tutma: { bas: is, tut: 'tut', birak: 'birak', kip: (D) => D.as?.[ad], ek: () => ({ onay: !!SAYFA[ad].onay, tur: SAYFA[ad].is }) },
  gir() { this.onay = false; }, yerel(n) { if (n === 'oda') git('oda'); else if (n === 'onay') this.onay = true; else if (n === 'tamam') this.sonuc = null; } });

/* Oda haritasının üstüne çizilenler */
const cizgi = (x, X, P, renk, kal, kapali) => { if (P.length < 2) return; x.beginPath(); P.forEach((p, i) => (i ? x.lineTo(...X(...p)) : x.moveTo(...X(...p)))); if (kapali) x.closePath(); x.strokeStyle = renk; x.lineWidth = kal; x.stroke(); };
const bolgeler = (x, X, L, secili) => L.forEach(([tur, P], i) => { if (tur === 'alan') { x.beginPath(); P.forEach((p, j) => (j ? x.lineTo(...X(...p)) : x.moveTo(...X(...p)))); x.closePath(); x.fillStyle = 'rgb(255 59 47 / .22)'; x.fill(); } cizgi(x, X, P, i === secili ? '#eef1f5' : '#ff8a80', i === secili ? 4 : 2.5, tur === 'alan'); });
const odaHali = (D) => ({ ...D.oda, isaret: D.oda?.isaret || [], gorunen: D.oda?.gorunen || [], ...(D.as.yer ? { x: D.as.yer[0], y: D.as.yer[1], yon: D.as.yer[2], hata: D.as.yer[3] } : { x: null }) });
const odasiz = (ne) => { htm(ic, `${satir(IK.dur, 'Oda daha öğretilmedi', true)}<p>${ne}</p>`); return { ana: 'Odayı öğret', is: '!oda' }; };

Object.assign(SAYFA, {
  kendi: { baslik: 'Kendi sürüş', ...KEND, ust: 'liste', ek: [], var: (D) => D.as, ciz({ as: A }) {
    const S = [['gezinti', 'Gezinti', A.gezinti, ''], ['rota', 'Rota tekrarı', A.rota, A.rota?.var ? `${tr(A.rota.boy)} m` : 'Öğretilmedi'], ['yerPark', 'Yer bul, park et', A.yerPark, ''],
      ['mesafe', 'Mesafe ve konvoy', A.mesafe || A.konvoy, A.mesafe?.acik ? 'Açık' : 'Kapalı'], ['engelGec', 'Engelin yanından geç', A.engelGec, A.engelGec?.acik ? 'Açık' : 'Kapalı'], ['yasak', 'Yasak bölgeler', A.yasak, A.yasak?.bolge.length ? `${A.yasak.bolge.length} çizim` : 'Yok'], ['iz', 'Oda taslağı', A.iz, A.iz?.durum === 'var' ? 'Kayıtlı' : ''], ['pist', 'Pist mimarı', A.pist, A.pist?.durum === 'hazir' ? 'Hazır' : A.iz?.durum === 'var' ? '' : 'Önce oda taslağı'], ...this.ek.map(([a, b]) => [a, b, A[a], ''])].filter((s) => s[2]);
    htm(ic, `<ul>${S.map(([a, b, , d]) => `<li><button data-git="${a}"><span>${b}</span>${d ? `<small>${d}</small>` : ''}${IK.git}</button></li>`).join('')}</ul>`); return {};
  } },
  gezinti: { baslik: 'Gezinti', ...kip('gezinti', 'gezintiBas'), ciz({ as: A }) {
    const K = A.gezinti, [d, y] = surus(this, K, 'Basılı tut, gezsin', K.geri ? 'Geri çıkıyor' : K.tur ? `Geziyor, ${tr(K.yol ?? 0)} m, ${K.tur}. tur bitti` : `Geziyor, ${tr(K.yol ?? 0)} m`);
const b = K.bicimler?.find((q) => q[0] === K.bicim);
    htm(ic, `${b ? `${secim('bicim', 'Nasıl gezsin', K.bicimler, K.bicim)}<p data-ne aria-live="polite">${b[2]}</p>` : '<div class="is-kemik"></div>'}${satir('', '', false, ' data-d')}<p>${K.geriNeden ? `Sıkışınca durur, geri çıkmayı sen yaparsın: ${K.geriNeden}.` : 'Sıkışınca durur, arkası boşsa kısa bir geri çıkar ve başka yöne döner.'}</p><p>İnce sandalye ayağını, kumaşı ve yerdeki kabloyu göremeyebilir. Yanında kal.</p>`);
    durumYaz(d); return y;
  } },
  rota: { baslik: 'Rota tekrarı', ...kip('rota', 'rotaBas'), kam: true, get buyuk() { const A = veri()?.as; return !!(A?.rota?.var || A?.rota?.ogreniyor); }, ciz(D) {
    const K = D.as.rota, g = taze();
    if (!K.var && !K.ogreniyor) {
      if (D.oda?.durum === 'bos') return odasiz('Rota, oda işaretlerine göre saklanır.');
      htm(ic, `${satir('', '', false, ' data-d')}<p>Öğretmeyi başlat, aracı yavaşça ve hep ileri sürerek yolu göster. Sonra düğmeyi basılı tuttukça araç aynı yolu kendi sürer.</p>`);
      durumYaz(g || K.bozan ? [IK.dur, g || K.bozan, true] : D.as.yer ? [IK.tamam, 'Aracın yeri biliniyor', false] : [IK.ara, 'Bir oda işareti aranıyor', false]);
      return { ana: 'Rotayı öğretmeye başla', is: 'rotaOgret', olmaz: !D.as.yer };
    }
    const c = tuvalKur('Rota ve aracın yeri'), Y = K.cizim || [];
    odaCiz(c, odaHali(D), { P: Y, ciz: (x, X) => { bolgeler(x, X, D.as.yasak?.bolge || []); cizgi(x, X, Y, '#eef1f5', 4); } });
    if (K.ogreniyor) { durumYaz(g ? [IK.dur, g, true] : [IK.isaret, `Öğreniyor, ${tr(K.boy)} m`, false]); return { ana: 'Bitir ve kaydet', is: 'rotaBitir', olmaz: K.boy < 1, alt: [['rotaVazgec', 'Vazgeç']] }; }
    const suren = K.durum !== 'kapali'; dolum.style.transform = suren && K.toplam ? `scaleX(${Math.max(0, Math.min(1, 1 - K.kalan / K.toplam)).toFixed(3)})` : '';
    if (soru() === 'rotaSil' && !suren) { durumYaz([IK.dur, 'Kayıtlı rota silinsin mi?', true]); return { alt: [['vazgec', 'Vazgeç'], ['rotaSil', 'Evet, rotayı sil']] }; }
    const [d, y] = surus(this, K, 'Basılı tut, sürsün', `Sürüyor, ${tr(K.kalan ?? 0)} m kaldı`); durumYaz(d);
    return { ...y, alt: suren ? [] : [['?rotaSil', 'Sil']] };
  } },
  yerPark: { baslik: 'Yer bul, park et', ...kip('yerPark', 'yerParkBas'), is: 'paralel', ciz({ as: A }) {
    const K = A.yerPark, suren = K.durum !== 'kapali', don_ = this.is === 'donus', b = K.yer[0], eksik = !don_ && !b && !suren && !this.sonuc && !taze();
    htm(ic, `${secim('is', 'Ne yapsın', [['paralel', 'Paralel'], ['dik', 'Dik'], ['donus', 'Yön çevir']], this.is, suren)}${satir('', '', false, ' data-d')}
      ${don_ ? '<p>Araç bir ileri bir geri giderek yönünü tersine çevirir. En az 2,2 m genişlik ister.</p>' : `<p>Aracı iki engelin yanından 25 cm açıkta, yavaşça ve düz geçir.</p><p>${this.is === 'dik' ? 'Dik park en az 95 cm boşluk ister.' : 'Paralel park en az 1,5 m boşluk ister.'}</p>`}`);
    const [d, y] = surus(this, K, don_ ? 'Basılı tut, dönsün' : 'Basılı tut, park etsin', K.say ? `Hareket ${K.hamle} / ${K.say}` : `${K.hamle}. hareket`);
    durumYaz(eksik ? [IK.ara, 'Boş yer aranıyor', false] : b && !suren && !this.sonuc && !taze() && !don_ && !d[2] ? [IK.tamam, b.yan > 0 ? `Sağda ${tr(b.boy, 2)} m boşluk bulundu` : `Solda ${tr(b.boy, 2)} m boşluk bulundu`, false] : d);
    return y;
  } },
  mesafe: { baslik: 'Mesafe ve konvoy', ...KEND, izle: 'mesafe', buyuk: true, var: (D) => D.as?.mesafe || D.as?.konvoy, kod: '', gir() { this.kod = ''; }, yanit(d) { if (d.tamam && d.kod) { this.kod = d.kod; const i = $('input', ic); if (i) i.value = ''; } }, ciz({ as: A }) {
    const M = A.mesafe, K = A.konvoy, g = taze();
    htm(ic, `${g ? satir(IK.dur, g, true) : ''}${M ? `<button class="ot-ac2" role="switch" data-mesafe aria-checked="${M.acik}"><span>Öndekine mesafe koru</span><i></i></button>
      <p>Hız sabitleme açıkken öndekine yaklaşınca yavaşlar, önü açılınca seçtiğin hıza döner. En çok 5 km/sa hızda açılır, direksiyon sendedir.</p>` : ''}
      ${K ? `${secim('rol', 'Konvoyda yerim', [['', 'Kapalı'], ['on', 'Önde'], ['arka', 'Arkada']], K.rol || '')}
      ${K.rol === 'arka' ? satir(K.duyuyor ? IK.tamam : IK.ara, K.duyuyor ? 'Öndeki araç duyuluyor' : 'Öndeki araç duyulmuyor, yalnız sensörle', false) : K.rol === 'on' ? satir(IK.tamam, 'Hız ve fren arkadakine söyleniyor', false) : ''}
      ${this.kod ? `<div>Konvoy kodu<br><output>${this.kod.match(/.{4}/g).join(' ')}</output></div>` : ''}
      <label class="as-ad" for="as-kod">Öteki aracın kodu</label><div class="as-kod"><input id="as-kod" maxlength="20" autocomplete="off" autocapitalize="characters" spellcheck="false" data-dil="yok"><button data-kodyaz>Kaydet</button></div>` : ''}`);
    return { alt: K ? [K.kodVar ? ['konvoyGoster', 'Kodu göster'] : null, K.kodVar && soru() === 'konvoyKod' ? ['konvoyKod', 'Evet, kodu değiştir'] : [K.kodVar ? '?konvoyKod' : 'konvoyKod', K.kodVar ? 'Yeni kod' : 'Kod oluştur']].filter(Boolean) : [] };
  } },
  engelGec: { baslik: 'Engelin yanından geç', ...KEND, var: (D) => D.as?.engelGec, gir() { this.onay = false; }, yerel(n) { if (n === 'onay') { this.onay = false; gonder('engelGec', { acik: true, onay: true }); } else this.onay = false; },
    cevir() { const D = veri().as, acik = !D.engelGec.acik; if (acik && D.dusmeYok) this.onay = true; else gonder('engelGec', { acik }); }, ciz({ as: A }) {
      const G = A.engelGec, g = taze();
      if (htm(ic, `${g ? satir(IK.dur, g, true) : this.onay ? satir(IK.dur, 'Düşme sensörü yok: merdiveni ve masa kenarını görmez', true) : ''}<button class="ot-ac2" role="switch" data-engelgec aria-checked="${G.acik}"><span>Engelin yanından geç</span><i></i></button>${G.goz ? '' : satir(IK.dur, 'Ön kamera şu an kişi ve araç tanımıyor', true)}
        <p>Gaza basarken önüne duran bir engel çıkarsa araç yavaşlar, direksiyonu kendi çevirip yanından geçer ve eski çizgisine döner. Direksiyona dokunursan sürüş sana geçer, gazı bırakırsan durur.</p>
        <p>En çok ${tr(G.enHizli * 3.6)} km/sa hızda çalışır, daha hızlıyken yalnız frenler. Yalnız duran engeller içindir. Kenarda, yasak bölgede ve kaygan zeminde geçmeye çalışmaz. Araç her açılışta bu ayar kapalı başlar.</p>
        <p>Ön kamera kişi, hayvan, araç ya da bisiklet görürse yanından geçmez, durur. Sık sık kaçırır: benzetimde hareketli engellerin yarısında yine geçmeye başladı. Hareketli engelde buna güvenme.</p>`)) ic.scrollTop = 0;
      return this.onay ? { ana: 'Yakında kenar yok', is: '!onay', alt: [['!vazgec', 'Vazgeç']] } : {};
    } },
  yasak: { baslik: 'Yasak bölgeler', ...KEND, izle: 'yasak', kam: true, var: (D) => D.as?.yasak, get buyuk() { return veri()?.oda?.durum !== 'bos'; }, tur_: 'alan', ilk: null, secili: -1, gir() { this.ilk = null; this.secili = -1; },
    yerel(n) { const A = veri().as; if (n === 'oda') git('oda'); else if (n === 'yer' && A.yer) { const [x, y, a] = A.yer, f = uyg.arka.hello.geometry.front_m, t = (a * Math.PI) / 180; this.nokta([x + f * Math.cos(t), y + f * Math.sin(t)]); } else if (n === 'sil') { gonder('yasakSil', { no: this.secili < 0 ? A.yasak.bolge.length - 1 : this.secili }); this.secili = -1; } else if (n === 'vazgec') this.ilk = null; },
    nokta(p) { p = p.map((v) => +v.toFixed(2)); if (!this.ilk) { this.ilk = p; this.secili = -1; } else { gonder('yasakEkle', { tur: this.tur_, nokta: [this.ilk, p] }); this.ilk = null; } ciz(); },
    dokun(c, px, py) {
      if (!this.ilk) { const L = veri().as.yasak.bolge, [a, b] = c.yer(px, py), [a2] = c.yer(px, py - 18), i = L.findIndex(([, P]) => yakin(P, a, b) < Math.abs(a2 - a)); if (i >= 0) { this.secili = this.secili === i ? -1 : i; ciz(); return; } }
      this.nokta(c.yer(px, py));
    },
    ciz(D) {
      const Y = D.as.yasak, g = taze(); if (D.oda?.durum === 'bos' || !D.oda) return odasiz('Yasak bölgeler oda haritasının üstüne çizilir.');
      const c = tuvalKur('Oda haritası ve yasak bölgeler', true, '<div data-tur></div><p>Bu bir uyarıdır, duvar değildir: araç yerini bilmezse çalışmaz. Merdiven için düşme sensörünün yerine geçmez.</p>');
      htm($('[data-tur]', ic), secim('cizim', 'Çizilecek', [['alan', 'Alan'], ['duvar', 'Duvar']], this.tur_));
      odaCiz(c, odaHali(D), { P: [...Y.bolge.flatMap((b) => b[1]), ...(this.ilk ? [this.ilk] : [])], ciz: (x, X) => { bolgeler(x, X, Y.bolge, this.secili); if (this.ilk) { x.fillStyle = '#eef1f5'; x.beginPath(); x.arc(...X(...this.ilk), 6, 0, 7); x.fill(); } } });
      durumYaz(g ? [IK.dur, g, true] : this.ilk ? [IK.ara, this.tur_ === 'alan' ? 'Karşı köşeye dokun' : 'Duvarın öbür ucuna dokun', false] : Y.durum === 'icerde' ? [IK.dur, Y.tur === 'duvar' ? 'Araç sanal duvarın dibinde' : 'Araç yasak bölgede', true]
        : this.secili >= 0 ? [IK.isaret, 'Çizim seçildi', false] : Y.durum === 'bilinmiyor' ? [IK.ara, 'Aracın yeri bilinmiyor, bölgeler denetlenmiyor', true] : [IK.isaret, this.tur_ === 'alan' ? 'Alanın iki karşı köşesine dokun' : 'Duvarın iki ucuna dokun', false]);
      return { alt: [D.as.yer ? ['!yer', 'Aracın burnunu işaretle'] : null, this.ilk ? ['!vazgec', 'Vazgeç'] : Y.bolge.length ? ['!sil', this.secili >= 0 ? 'Seçileni sil' : 'Son çizimi sil'] : null].filter(Boolean) };
    } },
  iz: { baslik: 'Oda taslağı', ...KEND, izle: 'iz', var: (D) => D.as?.iz, get buyuk() { return veri()?.as?.iz?.durum !== 'bos'; }, ciz(D) {
    const Z = D.as.iz, g = taze();
    if (Z.durum === 'bos') { htm(ic, `${g ? satir(IK.dur, g, true) : ''}<p>Çizmeyi başlat, aracı duvarların yanından yavaşça sür. Park sensörlerinin gördüğü yüzeyler kaba bir oda taslağına dönüşür, ölçü almak için uygun değildir.</p><p>Taslak yalnız araçta saklanır, istediğin an silersin.</p>`); return { ana: 'Çizmeye başla', is: 'izBasla' }; }
    const c = tuvalKur('Odanın kaba taslağı'), N = (Z.nokta || []).map(([a, b]) => [a * Z.goz, b * Z.goz]), O = odaHali(D);
    odaCiz(c, Z.oda ? O : { isaret: [], gorunen: [], x: null }, { P: N, ciz: (x, X, k) => { const b = Math.max(3, Z.goz * k); x.fillStyle = '#d5d9df'; for (const n of N) { const [px, py] = X(...n); x.fillRect(px - b / 2, py - b / 2, b, b); } cizgi(x, X, Z.yol || [], '#7d8590', 2); } });
    if (Z.durum === 'ciziyor') { durumYaz(g ? [IK.dur, g, true] : [IK.isaret, Z.oda && !D.as.yer ? 'Aracın yeri belirsiz, bir işarete yaklaş' : 'Çiziyor, aracı yavaşça sür', false]); return { ana: 'Bitir ve kaydet', is: 'izBitir', olmaz: N.length < 10, alt: [['izVazgec', 'Vazgeç']] }; }
    durumYaz([IK.tamam, 'Taslak araçta saklı', false]);
    return soru() === 'izSil' ? { alt: [['vazgec', 'Vazgeç'], ['izSil', 'Evet, taslağı sil']] } : soru() === 'izBasla' ? { alt: [['vazgec', 'Vazgeç'], ['izBasla', 'Evet, baştan çiz']] } : { alt: [['?izBasla', 'Baştan çiz'], ['?izSil', 'Taslağı sil']] };
  } },
  /* Oda taslağına sığan pistler. Hesap araçta (pi/pist_mimari.py), burada yalnız çizim ve seçim */
  pist: { baslik: 'Pist mimarı', ...KEND, izle: 'pist', var: (D) => D.as?.pist, pl: 0, gir() { this.pl = 0; }, get buyuk() { return veri()?.as?.iz?.durum === 'var'; }, yerel(n) { if (n === 'iz') git('iz'); }, ciz(D) {
    const K = D.as.pist, Z = D.as.iz, g = taze();
    if (Z?.durum !== 'var') {
      htm(ic, `${satir(IK.dur, Z?.durum === 'ciziyor' ? 'Oda taslağı daha bitmedi' : 'Odanın taslağı yok', true)}<p>Pist, park sensörleriyle çizilen oda taslağının boş yerine sığdırılır. Önce aracı odada gezdirip taslağı çiz.</p>`);
      return { ana: 'Oda taslağına git', is: '!iz' };
    }
    const L = K.durum === 'hazir' ? K.plan || [] : [], p = L[Math.min(this.pl, L.length - 1)];
    const c = tuvalKur('Odaya sığan pist ve işaret yerleri', false, '<div data-ek></div>'), N = (Z.nokta || []).map(([a, b]) => [a * Z.goz, b * Z.goz]);
    c.style.minHeight = '240px'; odaCiz(c, Z.oda ? { ...odaHali(D), isaret: [], gorunen: [] } : { isaret: [], gorunen: [], x: null }, { P: N, ciz: (x, X, k) => {
      if (N.length) { x.strokeStyle = '#22262c'; x.lineWidth = 1; const [A, B] = [0, 1].map((i) => [Math.floor(Math.min(...N.map((n) => n[i]))), Math.ceil(Math.max(...N.map((n) => n[i])))]); x.beginPath(); for (let a = A[0]; a <= A[1]; a++) { x.moveTo(...X(a, B[0])); x.lineTo(...X(a, B[1])); } for (let b = B[0]; b <= B[1]; b++) { x.moveTo(...X(A[0], b)); x.lineTo(...X(A[1], b)); } x.stroke(); }
      const b = Math.max(3, Z.goz * k); x.fillStyle = '#d5d9df'; for (const n of N) { const [px, py] = X(...n); x.fillRect(px - b / 2, py - b / 2, b, b); }
      if (Z.oda) bolgeler(x, X, D.as.yasak?.bolge || []);
      if (!p) return; cizgi(x, X, p.cizgi, '#ff3b2f', 4, true);
      const [q, r] = [X(...p.cizgi[0]), X(...p.cizgi[1])], t = Math.atan2(r[1] - q[1], r[0] - q[0]); x.save(); x.translate(...q); x.rotate(t); x.fillStyle = '#eef1f5'; x.beginPath(); x.moveTo(10, 0); x.lineTo(-7, 8); x.lineTo(-7, -8); x.fill(); x.restore();
      for (const [no, a, b2, yon] of p.isaret) { const [px, py] = X(a, b2), u = (yon * Math.PI) / 180, ux = Math.sin(u), uy = -Math.cos(u); x.strokeStyle = '#eef1f5'; x.lineWidth = 5; x.beginPath(); x.moveTo(px - uy * 9, py + ux * 9); x.lineTo(px + uy * 9, py - ux * 9); x.stroke(); x.fillStyle = '#eef1f5'; x.fillText(String(no), px - ux * 15, py - uy * 15); }
    } });
    if (K.durum === 'hesapliyor') { htm($('[data-ek]', ic), ''); durumYaz([IK.ara, 'Pist hesaplanıyor', false]); return { ana: 'Hesaplanıyor', olmaz: true, alt: [['pistSil', 'Vazgeç']] }; }
    if (K.durum === 'hazir' && !p) { durumYaz([IK.ara, 'Pistler alınıyor', false]); return {}; }
    if (!p) {
      htm($('[data-ek]', ic), '<p>Boş görülen yere en çok üç pist çizilir, kolaydan zora. Araç kendi gitmez, yalnız öneri görürsün.</p>');
      durumYaz(g ? [IK.dur, g, true] : K.durum === 'olmadi' ? [IK.dur, K.neden, true] : [IK.tamam, 'Oda taslağı hazır', false]);
      return { ana: K.durum === 'olmadi' ? 'Yeniden dene' : 'Pist çiz', is: 'pistCiz', alt: K.durum === 'olmadi' ? [['!iz', 'Taslağa git']] : [] };
    }
    htm($('[data-ek]', ic), `${L.length > 1 ? secim('plan', 'Pist seç', L.map((q, i) => [String(i), `Zorluk ${q.zorluk}`]), String(L.indexOf(p))) : `<p>Zorluk ${p.zorluk}, 10 üzerinden</p>`}
      <div class="is-iki"><div>Tur boyu<b>${tr(p.boy)} m</b></div><div>En dar viraj<b>${tr(p.dar, 2)} m</b></div></div>
      ${p.isaret.length ? `<p>Pist levhalarını sayılı yerlere, yüzü gelen araca bakacak biçimde dik. Karelerin kenarı 1 metredir.</p><p>Sanal pistte Sanal engeller’i kapat, engel duvarın dibine düşebilir.</p>` : '<p>Odada levhaya görecek mesafe kalmadı: çizgi sürülebilir, tur sayılmaz.</p>'}
      <p>Taslak 10 cm kadar şaşabilir. İnce sandalye ayağı, kumaş ve kablo görünmez: sürmeden önce yolu gözünle kontrol et.</p>${Z.oda ? '' : '<p>Taslak oda işaretleri olmadan çizilmiş, yasak bölgeler hesaba katılmadı.</p>'}`);
    durumYaz(g ? [IK.dur, g, true] : [IK.tamam, `Duvara en az ${Math.round(p.pay * 100)} cm kalıyor`, false]);
    return { alt: [['pistCiz', 'Yeniden hesapla'], ['pistSil', 'Pisti sil']] };
  } },
});
/* Noktanın çizime uzaklığı (m) */
const yakin = (P, a, b) => Math.min(...P.map((q, i) => { const p = P[(i + 1) % P.length], dx = p[0] - q[0], dy = p[1] - q[1], t = Math.max(0, Math.min(1, ((a - q[0]) * dx + (b - q[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(a - q[0] - t * dx, b - q[1] - t * dy); }));

ic.addEventListener('click', (e) => {
  const c = e.target.closest('canvas[data-dokun]'); if (c?.yer) { const k = c.getBoundingClientRect(); SAYFA.yasak.dokun(c, (e.clientX - k.left) * (c.clientWidth / k.width), (e.clientY - k.top) * (c.clientHeight / k.height)); return; }
  const b = e.target.closest('button'), d = b?.dataset; if (!b) return;
  if (d.is && SAYFA.yerPark.var(veri() || {})) { SAYFA.yerPark.is = d.is; SAYFA.yerPark.sonuc = null; } else if (d.bicim) gonder('gezintiBicim', { bicim: d.bicim }); else if (d.cizim) { SAYFA.yasak.tur_ = d.cizim; SAYFA.yasak.ilk = null; } else if (d.plan) SAYFA.pist.pl = +d.plan; else if ('engelgec' in d) SAYFA.engelGec.cevir(); else if ('mesafe' in d) gonder('mesafe', { acik: b.getAttribute('aria-checked') !== 'true' });
  else if ('rol' in d) gonder('konvoy', { rol: d.rol || null });
  else if ('kodyaz' in d) { const v = $('input', ic).value.trim(); if (v) gonder('konvoyKod', { kod: v }); else uyar('Öteki aracın kodunu yaz'); } else return;
  ciz();
});
ic.addEventListener('keydown', (e) => { if (e.target.id === 'as-kod') { e.stopPropagation(); if (e.key === 'Enter') $('[data-kodyaz]', ic).click(); } });

/* Sürerken görünen çip. Yasak bölge her şeyin önünde; hareketli engel ve öndeki araç yalnız başka çip yokken */
let bilT = 0, bil = '';
CIP.push(({ as: A }, now, q) => {
  if (!A) return null; const Y = A.yasak, H = A.hareketli;
  if (Y && Y.durum !== bil) { bil = Y.durum; bilT = now; }
  if (Y?.kisik) return [SIMGE.dur, Y.tur === 'duvar' ? 'Sanal duvara yakın' : 'Yasak bölge', Y.durum === 'bilinmiyor' ? 'Aracın yeri kayboldu, hız düşük kalıyor' : 'Hız düşürüldü'];
  const G = A.engelGec, yan = G?.durum === 'gec' || G?.durum === 'yokla' || G?.durum === 'don';
  if (yan) return [`<path d="${G.yan > 0 ? 'M14 35V27L26 17V6M19 12L26 5L33 12' : 'M26 35V27L14 17V6M7 12L14 5L21 12'}"></path>`, G.yazi, 'Direksiyona dokunursan sana geçer'];
  if (G?.durum === 'dur') return [SIMGE.dur, G.yazi, 'Gazı bırak, sonra sen sür'];
  if (G?.durum === 'hizli') return [SIMGE.hiz, 'Yalnız frenliyor', `Yanından geçmek için en çok ${tr(G.enHizli * 3.6)} km/sa`];
  if (q) return null;
  if (H) return [SIMGE.yok, YAN[H.yer], `${cm(H.d)}, ${H.yaklasiyor ? 'yaklaşıyor' : 'uzaklaşıyor'}`];
  if (A.mesafe?.izliyor) return [SIMGE.hiz, 'Öndekini izliyor', A.mesafe.d == null ? 'Konvoydan haber geldi' : `${tr(A.mesafe.d)} m arayla`];
  return Y?.durum === 'bilinmiyor' && now - bilT < 4000 ? [SIMGE.yok, 'Yasak bölgeler denetlenmiyor', 'Aracın yeri bilinmiyor'] : null;
});
