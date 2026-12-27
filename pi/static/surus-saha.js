/* Zifyr sürüş uygulaması, "Oyun sahası" penceresi (kapisma.md): atış oyunu, düello, bitiş kapısı, trafik ışığı, araç haberi,
   cepteki STOP düğmesi, arka işaret, oyun kodu ve kutu ekleme. Sürüş ayarı → Karakter altındaki satırdan açılır.
   Kurallar araçtadır (pi/saha.py): burası ister ve gösterir. Veri telemetrinin `saha` alanıdır, istekler WebSocket'ten gider. Görünüm konfor.css'teki kf- ve dn- sınıflarıdır. */
import { el } from './surus-konfor.js';
const AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo;
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
const KOPUK = 'Araca ulaşılamadı. Bağlantıyı kontrol et.', YOK = 'Ön kart yanıt vermiyor. Kartın oyun yazılımını ve kablosunu kontrol et.';
const KIP = [['Kapalı', 'Düğme kullanılmıyor'], ['Yalnız düğme', 'Basınca durur. Düğme duyulmazsa araç yürür, ekran uyarır'], ['Sinyal şart', 'Basınca ya da düğme 1 saniye duyulmazsa durur']];
const RENK = { kirmizi: 'Kırmızı', sari: 'Sarı', yesil: 'Yeşil' }, KUTU = { hedef: 'Hedef', kapi: 'Bitiş kapısı', isik: 'Trafik ışığı', stop: 'STOP düğmesi' };
export const sure = (ms) => { const s = ms / 1000; return s >= 60 ? `${Math.floor(s / 60)}.${String(Math.floor(s % 60)).padStart(2, '0')},${String(Math.round(ms % 1000)).padStart(3, '0')}` : `${tr(s, 3)} sn`; };
export const kodYaz = (k) => (k || '').replace(/(.{4})(?=.)/g, '$1 ');
const stopYazi = (s) => (!s.kip ? 'Kapalı' : s.basili ? 'Basılı' : s.duyuluyor ? 'Hazır' : 'Duyulmuyor');

/* Sayfa → özellik, başlık, ne işe yaradığı, listedeki değer, bölüm */
const SAYFA = {
  talim: ['atis_talimi', 'Atış oyunu', '60 saniyede kaç hedef vurursun', (d) => (d.talim?.eniyi ? `En iyi ${d.talim.eniyi}` : ''), 0],
  duello: ['duello', 'İki araçlı düello', 'Kızılötesi ışıkla vur, 5 can', (d) => (d.duello?.acik ? `${d.duello.can} can` : 'Kapalı'), 0],
  kapi: ['bitis_kapisi', 'Bitiş kapısı', 'Turu kapının kendi saati ölçer', (d) => (d.kapi?.eniyi ? sure(d.kapi.eniyi) : ''), 0],
  arka: ['yakalamaca', 'Arka işaret', 'Yakalamaca ve kral oyunu için', (d) => (d.arka ? `${d.arka}` : 'Seçilmedi'), 0],
  isik: ['trafik_isigi', 'Trafik ışığı', 'Kırmızıya yaklaşırken gazı azaltır', (d) => (d.isikAcik ? 'Açık' : 'Kapalı'), 1],
  haber: ['arac_haberi', 'Öndeki araçtan fren uyarısı', 'Araçlar hızını birbirine bildirir', (d) => (d.haberAcik ? 'Açık' : 'Kapalı'), 1],
  stop: ['kablosuz_stop', 'Cepteki STOP düğmesi', 'Telefonsuz da durdurur', (d) => (d.stop ? stopYazi(d.stop) : ''), 1],
  kod: ['arac_haberi', 'Oyun kodu', 'Birlikte oynayan araçlarda aynı olmalı', () => '', 2],
  esle: ['arac_haberi', 'Kutu ya da düğme ekle', 'USB ile bir kez tanıtılır', (d) => (d.kutular?.length ? `${d.kutular.length} kutu yakında` : ''), 2],
};

export class Saha {
  constructor(u) { this.u = u; this.k = null; this.bekle = null; this.nisan = 0; }
  iste(is, ek = {}) {
    const ws = this.u.arka.ws; if (ws?.readyState !== 1) return Promise.resolve({ hata: KOPUK });
    if (ws !== this.ws) { this.ws = ws; ws.addEventListener('message', (ev) => { const d = JSON.parse(ev.data); if (d.type === 'saha') this.bekle?.(d); }); }
    this.bekle?.({ hata: KOPUK });
    return new Promise((coz) => { const z = setTimeout(() => bit({ hata: KOPUK }), 4000), bit = (d) => { clearTimeout(z); if (this.bekle === bit) this.bekle = null; coz(d); }; this.bekle = bit; this.u.arka.gonder({ type: 'saha', is, ...ek }); });
  }
  ates() { if (this.u.arka.ws?.readyState !== 1) return this.u.soyle(KOPUK, 3200); if (this.u.state.dur) return this.u.soyle('Araç kilitli. Önce kilidi aç', 3200); this.u.arka.gonder({ type: 'fire' }); }
  oynuyor() { const k = this.k; return !!k?.radyo && (k.talim?.durum === 'suruyor' || !!k.duello?.acik); }
  oku(k) {
    if (DEMO) return;
    const o = k?.olay, ilk = !this.k; if (o && !ilk && o.no !== this.olayNo) this.u.soyle(o.metin, 3200); this.olayNo = o?.no;
    this.k = k || null;
    if (this.oynuyor() && this.u.arka.g.oz.nisan && Date.now() - this.nisan > 2000) { this.nisan = Date.now(); this.u.arka.gonder({ type: 'aim', on: true }); }      // nişan ışığı oyun boyunca yanık; araç 3 sn sonra kendi söndürür
    this.sayfa?.yenile();
  }
  var_() { const oz = this.u.arka.g.oz; return !DEMO && Object.values(SAYFA).some(([o]) => oz[o]); }
  deger() {
    const k = this.k, a = k && [k.duello?.acik && 'düello', k.haberAcik && 'fren uyarısı', k.isikAcik && 'trafik ışığı', k.stop?.kip > 0 && 'cepteki STOP'].filter(Boolean);
    return { v: this.var_(), not: a?.length ? `Açık: ${a.join(', ')}` : 'Atış, düello, bitiş kapısı, cepteki STOP', tap: () => this.ac() };
  }
  /* Sürüş ekranındaki şerit: önce güvenlik, sonra oyun */
  serit() {
    const k = this.k; if (DEMO || !k?.radyo) return null;
    const s = k.stop, i = k.isik, t = k.talim, d = k.duello;
    if (s?.kip > 0 && s.basili) return { v: true, yazi: 'STOP düğmesi basılı', alt: 'Düğmeyi bırak, sonra kilidi aç' };
    if (s?.kip > 0 && !s.duyuluyor) return { v: true, yazi: 'STOP düğmesi duyulmuyor', alt: s.kip === 2 ? 'Araç düğme duyulana kadar yürümez' : 'Araç yürür. Düğmeye güvenme' };
    if (k.uyari) return { v: true, yazi: 'Öndeki araç sert fren yaptı', alt: k.uyari.onde ? 'Gaz kısa süre azaltıldı' : 'Yavaşla' };
    if (t?.durum === 'suruyor') return { v: true, yazi: `${t.kalan} sn, ${t.isabet} isabet`, alt: `${t.atis} atış`, dugme: 'Ateş et', tap: () => this.ates() };
    if (d?.acik && d.can <= 0) return { v: true, yazi: 'Canın bitti', alt: `${d.puan} puan`, dugme: 'Düello', tap: () => this.ac('duello') };
    if (d?.acik) return { v: true, yazi: d.vuruldu ? 'Vuruldun' : `${d.can} can`, alt: d.vuruldu ? 'Gaz kısa süre azaldı' : `${d.puan} puan`, dugme: 'Ateş et', tap: () => this.ates() };
    if (i?.onde) return { v: true, yazi: `${RENK[i.renk]}, ${Math.ceil(i.kalan)} sn`, alt: i.yavas ? 'Işığa yaklaşıyorsun, gaz azaltılıyor' : i.sonra ? `Sonra ${RENK[i.sonra].toLocaleLowerCase('tr')}` : 'Trafik ışığı' };
    return null;
  }
  ac(sayfa = null) { this.u.birak(); (this.sayfa ||= new Pencere(this)).ac(sayfa); }
}

class Pencere {
  constructor(k) {
    this.k = k; this.y = ''; this.kod = null;
    document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }));
    this.ad = el('h1', { id: 'sh-ad', tabindex: '-1' }); this.geri = el('button', { type: 'button', class: 'dn-geri', 'aria-label': 'Listeye dön', onclick: () => this.git(null) });
    this.geri.innerHTML = '<svg aria-hidden="true" width="12" height="20" viewBox="0 0 12 20" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M10 2L2 10L10 18"></path></svg>';
    this.govde = el('div', { class: 'kf-govde' });
    this.d = el('dialog', { class: 'kf dn', 'aria-labelledby': 'sh-ad', onclose: () => { clearInterval(this.z); this.kod = null; } },
      el('header', {}, el('div', { class: 'dn-bas' }, this.geri, this.ad), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')), this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, input')) return; e.stopPropagation(); });     // boşluk yine STOP
    this.d.addEventListener('cancel', (e) => { if (this.sekme) { e.preventDefault(); this.git(null); } });                                          // Esc önce listeye döner
    document.body.append(this.d);
  }
  ac(sayfa) { if (!this.d.open) this.d.showModal(); clearInterval(this.z); this.z = setInterval(() => this.yenile(), 1000); this.git(sayfa); }
  git(id) {
    const once = this.sekme; this.sekme = id; this.hata = this.kod = this.bilgi = null; this.soru = false; this.geri.hidden = !id; this.ad.textContent = id ? SAYFA[id][1] : 'Oyun sahası'; this.ciz(); this.govde.scrollTop = 0;
    if (id === 'kod') this.emir('kod');
    if (once !== undefined && once !== id) (id ? this.ad : this.govde.querySelector(`[data-o="${once}"]`))?.focus();
  }
  kopuk() { return this.k.u.arka.ws?.readyState !== 1; }
  /* Yazılırken yeniden çizilmez: girilen kod silinmesin */
  yenile() { if (!this.d.open || document.activeElement?.tagName === 'INPUT' && this.govde.contains(document.activeElement)) return; const y = JSON.stringify([this.k.k, this.kopuk()]); if (y !== this.y) this.ciz(); }
  async emir(is, ek, tamam) {
    if (this.mesgul) return; this.mesgul = true; this.hata = this.bilgi = null; this.ciz();
    const d = await this.k.iste(is, ek); this.mesgul = false; this.hata = d.hata; if (d.kod) this.kod = d.kod; if (!d.hata) this.bilgi = tamam; this.ciz();
  }
  ciz() {
    this.y = JSON.stringify([this.k.k, this.kopuk()]);
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, ust = this.govde.scrollTop, giris = this.govde.querySelector('input')?.value, d = this.k.k;
    const ic = !d ? this.bekleme() : [this.hata && el('p', { role: 'alert' }, this.hata), this.bilgi && el('p', { role: 'status', class: 'kf-gri' }, this.bilgi), this.kopuk() && el('p', { role: 'alert' }, KOPUK, ' Son okunan değerler görünüyor.'),
      !this.sekme ? this.liste(d) : d.radyo == null && this.sekme !== 'arka' ? el('div', { class: 'kf-bos' }, el('h2', {}, 'Ön kartta oyun yazılımı yok'), el('p', {}, 'Bu özellik ön kartın radyosunu kullanır. Karta oyun yazılımı yüklenip araç profilinde açılınca çalışır.')) : [d.radyo === false && this.sekme !== 'arka' && el('p', { role: 'alert' }, YOK), this[this.sekme === 'kod' ? 'kodSayfa' : this.sekme](d)]];
    this.govde.replaceChildren(...[ic].flat(4).filter(Boolean)); this.govde.scrollTop = ust;
    const g = this.govde.querySelector('input'); if (g && giris != null) g.value = giris;
    if (o) (this.govde.querySelector(`[data-o="${o}"]`) || this.ad).focus({ preventScroll: true });
  }
  bekleme() {
    return this.kopuk() ? el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, KOPUK), el('p', { class: 'kf-gri' }, 'Bağlantı gelince burası kendiliğinden açılır.'))
      : el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, 'Araçtan okunuyor'));
  }
  dugme(o, yazi, f, tur = 'ikinci', kapali = false) { return el('button', { type: 'button', class: `kf-${tur}`, 'data-o': o, disabled: kapali || !!this.mesgul, onclick: f }, yazi); }
  secim(ad, L, simdi, f, kapali = () => false) {
    return el('div', { role: 'radiogroup', 'aria-label': ad, class: 'dn-secim' }, L.map(([id, a, alt]) => el('button', { type: 'button', role: 'radio', class: 'kf-satir', 'data-o': `s${id}`, 'aria-checked': id === simdi, disabled: kapali(id) || !!this.mesgul, onclick: () => { if (id !== simdi) f(id); } },
      el('span', {}, a, alt && el('small', {}, alt)), el('b', {}, id === simdi ? 'Seçili' : ''))));
  }
  acKapa(ad, simdi, f) { return this.secim(ad, [[false, 'Kapalı'], [true, 'Açık']], simdi, f); }

  liste(d) {
    const oz = this.k.u.arka.g.oz, L = [[], [], []];
    for (const [id, [o, ad, ne, deger, b]] of Object.entries(SAYFA)) if (oz[o]) L[b].push(el('button', { type: 'button', class: 'kf-satir', 'data-o': id, onclick: () => this.git(id) }, el('span', {}, ad, el('small', {}, ne)), el('b', { class: 'kf-sayi' }, d.radyo == null && id !== 'arka' ? 'Takılı değil' : deger(d))));
    return [L[0].length > 0 && el('h2', {}, 'Oyunlar'), L[0], L[1].length > 0 && el('h2', {}, 'Yol ve güvenlik'), L[1], L[2].length > 0 && el('h2', {}, 'Kurulum'), L[2]];
  }
  talim({ talim: t, kutular }) {
    const hedef = kutular.filter((q) => q.tur === 'hedef');
    if (t.durum === 'suruyor') return [el('p', { class: 'kf-deger', role: 'timer' }, el('b', {}, `${t.kalan}`), el('small', {}, 'saniye kaldı')), el('p', {}, `${t.isabet} isabet, ${t.atis} atış`), this.dugme('ates', 'Ateş et', () => this.k.ates(), 'ana'), this.dugme('bitir', 'Oyunu bitir', () => this.emir('talimBitir'), 'duz')];
    return [t.durum === 'bitti' && el('div', { class: 'dn-hak', role: 'status' }, el('p', { class: 'kf-deger' }, el('b', {}, `${t.isabet}`), el('small', {}, t.rekor ? 'isabet, yeni rekor' : `isabet, en iyin ${t.eniyi}`)), t.atis > 0 && el('p', { class: 'kf-gri' }, `${t.atis} atışın %${Math.round((100 * t.isabet) / t.atis)} kadarı isabet etti.`)),
      !hedef.length && el('p', { class: 'kf-not' }, 'Hedef kutusu duyulmuyor. Kutuyu aç ve araca yaklaştır.'), this.dugme('basla', t.durum === 'bitti' ? 'Yeniden oyna' : 'Oyunu başlat', () => this.emir('talimBasla'), 'ana', !hedef.length),
      el('p', {}, 'Hedefe dön ve Ateş et’e bas. Vurulan hedef 3 saniye yanar. Düğme oyun boyunca sürüş ekranında da durur.'), el('p', { class: 'kf-gri' }, 'Atış, gözle görünmeyen düşük güçlü kızılötesi ışıktır.')];
  }
  duello({ duello: x, komsu }) {
    const oyuncu = komsu.filter((q) => q.duello).length;
    return [x.acik && [el('p', { class: 'kf-deger' }, el('b', {}, `${x.can}`), el('small', {}, `can kaldı, ${x.puan} puan`)), el('p', {}, oyuncu ? `Düelloda ${oyuncu} araç daha var.` : 'Düelloda başka araç duyulmuyor.'), x.can > 0 ? this.dugme('ates', 'Ateş et', () => this.k.ates(), 'ana') : el('p', { role: 'status' }, 'Canın bitti. Yeni düello için kapatıp aç.')],
      this.dugme('ac', x.acik ? 'Düelloyu kapat' : 'Düelloyu aç', () => this.emir('duello', { on: !x.acik }), x.acik ? 'duz' : 'ana'), el('p', {}, 'Vurulan aracın gazı 2,5 saniye yarıya iner, 3 saniye yeniden vurulmaz. Fren, direksiyon ve STOP değişmez.'), el('p', { class: 'kf-gri' }, 'İki araçta da düello açık ve oyun kodu aynı olmalı. Güneşte alıcı zayıf görebilir.')];
  }
  kapi({ kapi: q, kutular }) {
    const k = kutular.find((x) => x.tur === 'kapi');
    if (!q.turlar.length) return el('div', { class: 'kf-bos' }, el('h2', {}, 'Tur yok'), el('p', {}, !k ? 'Kapı duyulmuyor. Kapıyı aç ve araca yaklaştır.' : q.bekliyor ? 'İlk geçiş alındı. Tur, kapıdan bir daha geçince yazılır.' : 'Kapı hazır. İlk geçişte süre başlar.'));
    return [k?.engel && el('p', { class: 'kf-not' }, 'Kapının ışını kesik. Önünde bir şey var mı bak.'), el('ul', { class: 'kf-sayi' }, [...q.turlar].reverse().map((t) => el('li', {}, el('span', {}, sure(t)), t === q.eniyi ? el('span', { class: 'kf-iyi' }, 'En iyi') : ''))),
      q.belirsiz > 0 && el('p', { class: 'kf-gri' }, `${q.belirsiz} geçişin hangi araca ait olduğu anlaşılamadı, sayılmadı.`), this.dugme('sil', 'Turları sil', () => this.emir('kapiSil'), 'duz')];
  }
  arka(d) {
    return [el('p', {}, 'Aracın arkasına 8 cm’lik işareti yapıştır ve üstündeki numarayı seç. Ebe bu işareti 1 metreden yakında görünce dokunmuş sayılır, araçlar çarpışmaz.'),
      this.secim('Arka işaret', [[0, 'Yok'], ...[3, 4, 5, 6, 7, 8, 9].map((n) => [n, `${n}`])], d.arka, (no) => this.emir('arka', { no })), el('p', { class: 'kf-gri' }, 'Her araçta ayrı numara olmalı. Oyunlar Zifyr Yarış uygulamasından başlatılır.')];
  }
  isik(d) {
    const i = d.isik;
    return [this.acKapa('Trafik ışığı', d.isikAcik, (on) => this.emir('isik', { on })), d.isikAcik && el('p', { role: 'status' }, !i ? 'Trafik ışığı duyulmuyor.' : i.belirsiz ? `${i.sayi} ışık duyuluyor. Hangisinin önünde olduğun işareti görünce anlaşılır.` : `${RENK[i.renk]}, ${Math.ceil(i.kalan)} saniye`),
      el('p', {}, 'Kırmızıya yaklaşırken yalnız gaz azalır. Araç fren yapmaz, durman gerekirse frene sen bas.'), el('p', { class: 'kf-gri' }, 'Işığın altındaki işaret kamerada görünmezse araç yavaşlamaz.')];
  }
  haber(d) {
    return [this.acKapa('Öndeki araçtan fren uyarısı', d.haberAcik, (on) => this.emir('haber', { on })),
      d.haberAcik && (d.komsu.length ? el('ul', {}, d.komsu.map((q) => el('li', {}, el('span', {}, `Araç ${q.no}`, q.onde && el('small', {}, 'Önünde')), el('span', { class: 'kf-sayi' }, q.dur ? 'STOP' : `${tr(q.kmh)} km/sa`)))) : el('p', { role: 'status' }, 'Yakında başka araç duyulmuyor.')),
      el('p', {}, 'Öndeki araç sert fren yapınca ekran uyarır. Araç o aracı kamerada da görüyorsa gazı 1,5 saniye azaltır. Fren yapmaz.'), el('p', { class: 'kf-gri' }, 'Yalnız oyun kodu aynı olan araçlar birbirini duyar.')];
  }
  stop({ stop: s }) {
    return [s.kip > 0 && el('p', { class: s.duyuluyor && !s.basili ? '' : 'kf-not', role: 'status' }, s.basili ? 'Düğme basılı. Bırakınca araç kendiliğinden yürümez, kilidi sen açarsın.' : s.duyuluyor ? 'Düğme duyuluyor.' : 'Düğme duyulmuyor. Pilini ve uzaklığını kontrol et.'), s.pil && el('p', { class: 'kf-not' }, 'Düğmenin pili azaldı.'),
      !s.esli && el('div', { class: 'kf-uyari' }, el('h2', {}, 'Eşleşmiş düğme yok'), el('p', {}, 'Düğmeyi bir kez USB ile araca tanıt.'), this.dugme('esle', 'Düğme ekle', () => this.git('esle'))),
      this.secim('Cepteki STOP düğmesi', KIP.map(([a, alt], i) => [i, a, alt]), s.kip, (kip) => this.emir('stopKip', { kip }), (i) => i > 0 && !s.esli),
      el('p', {}, 'Düğme aracı yalnız durdurur, hiç yürütmez. Ekrandaki STOP her zaman çalışır.'), el('p', { class: 'kf-gri' }, 'Bu bir güvenlik cihazı değildir ve gerçek araçta denenmedi. Aracın ana anahtarına ulaşabileceğin yerde sür.')];
  }
  kodSayfa(d) {
    const g = el('input', { id: 'sh-kod', autocomplete: 'off', autocapitalize: 'characters', spellcheck: 'false', maxlength: '24', 'data-o': 'giris', 'aria-describedby': 'sh-not' });
    return [this.kod ? el('p', { class: 'kf-deger', translate: 'no' }, kodYaz(this.kod)) : !this.hata && el('span', { class: 'kf-iskelet' }), el('p', {}, 'Birlikte oynayan araçlarda ve kutularda bu kod aynı olmalı. Kimse bu kodla aracını durduramaz.'),
      el('form', { class: 'kf-form', onsubmit: (e) => { e.preventDefault(); const kod = g.value; g.blur(); this.emir('kodYaz', { kod }, 'Kod kaydedildi. Kutuları yeniden ekle.'); } }, el('label', { for: 'sh-kod' }, 'Öbür aracın kodu'), el('div', { class: 'kf-form-ic' }, g, el('button', { type: 'submit', class: 'kf-ikinci', 'data-o': 'yaz', disabled: !!this.mesgul }, 'Kaydet')), el('p', { id: 'sh-not', class: 'kf-gri' }, '16 harf ve rakam. Boşluklar önemsizdir.')),
      this.soru ? el('div', { class: 'kf-uyari', role: 'group', 'aria-label': 'Kodu yenile' }, el('h2', {}, 'Kodu yenile'), el('p', {}, 'Öbür araçlar ve kutular, yeni kod onlara da verilene kadar bu aracı duymaz.'), el('div', { class: 'kf-iki' }, this.dugme('evet', 'Yenile', () => { this.soru = false; this.emir('kodYeni', {}, 'Yeni kod hazır.'); }), this.dugme('hayir', 'Vazgeç', () => { this.soru = false; this.ciz(); }, 'duz'))) : this.dugme('yeni', 'Yeni kod üret', () => { this.soru = true; this.ciz(); }, 'duz')];
  }
  esle(d) {
    const e = d.esle, ara = e?.durum === 'araniyor';
    return [e?.durum === 'tamam' && el('p', { role: 'status' }, `${KUTU[e.tur]} eklendi. Kabloyu çıkarabilirsin.`), e?.durum === 'hata' && el('p', { role: 'alert' }, e.metin),
      el('ol', {}, el('li', {}, 'Aracı durdur.'), el('li', {}, 'Kutuyu USB kablosuyla araca tak.'), el('li', {}, 'Kutuyu ara’ya bas.')), this.dugme('ara', ara ? 'Kutu aranıyor' : 'Kutuyu ara', () => this.emir('esle'), 'ana', ara),
      d.kutular.length > 0 && [el('h2', {}, 'Yakındaki kutular'), el('ul', {}, d.kutular.map((q) => el('li', {}, el('span', {}, KUTU[q.tur], el('small', {}, `No. ${q.no}`)), el('span', { class: 'kf-sayi' }, q.pil ? 'Pili azaldı' : q.engel ? 'Önü kapalı' : 'Hazır'))))],
      el('p', { class: 'kf-gri' }, 'Yeni STOP düğmesi eklenince eskisi geçersiz olur: kaybolan düğme aracını durduramaz.')];
  }
}
