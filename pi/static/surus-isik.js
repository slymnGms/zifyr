/* Zifyr sürüş uygulaması, Işıklar ekranındaki "Daha fazla" sayfası: pil düzeyi, ışıkların dili, araç adı, paketler, kamp lambası.
   Araç tarafı pi/isik_merkez.py: kurallar ve engeller oradadır, burası ister ve gösterir. Görünüm konfor.css'teki kf- sınıflarıdır. */
import { el } from './surus-konfor.js';
const uyg = window.__zifyr, AYAR = window.ZIFYR || {};
const gonder = (is, ek = {}) => uyg.arka.gonder({ type: 'isik', is, ...ek });
const oz = () => uyg.arka.g?.oz || {};
const bagli = () => !!uyg.arka.hello && !!uyg.state.on && uyg.arka.ws?.readyState === 1;

/* Bölümler: [kimlik, ad, özellik açık mı, çizen(D, S)]. S: sayfa. Başka dosyalar da ekleyebilir (surus-gosteri.js). */
export const BOLUM = [['genel', 'Genel', () => true, genel], ['paket', 'Paketler', () => oz().isik_paketi !== false, paket], ['kamp', 'Kamp', () => !!oz().kamp, kamp], ['dil', 'Anlamları', () => true, dil]];

const satir = (ad, alt, on, tap) => el('button', { type: 'button', class: 'kf-satir', role: 'switch', 'aria-checked': String(on), 'data-o': ad, onclick: tap }, el('span', {}, ad, alt && el('small', {}, alt)), el('b', {}, on ? 'Açık' : 'Kapalı'));
const secim = (D, k, ad, alt) => satir(ad, alt, D.ayar[k], () => gonder('ayar', { ad: k, acik: !D.ayar[k] }));

function adFormu(D, S) {
  const alan = el('input', { type: 'text', id: 'ik-adalan', name: 'arac-adi', maxlength: 20, autocomplete: 'off', autocapitalize: 'words', spellcheck: false, enterkeyhint: 'done', translate: 'no', 'data-o': 'ad', placeholder: D.profilAd, value: S.v.ad ?? D.ad, 'aria-describedby': 'ik-adhata', oninput: (e) => { S.v.ad = e.target.value; S.v.adHata = ''; } });
  const hata = S.v.adHata || '';
  if (hata) alan.setAttribute('aria-invalid', 'true');
  return el('form', { class: 'kf-form', onsubmit: (e) => {
    e.preventDefault(); S.cevap = (m) => { if (m.is !== 'ad') return; S.cevap = null; if (m.tamam) { S.v.ad = undefined; S.v.adHata = ''; S.soyle(''); uyg.soyle('Araç adı kaydedildi'); } else { S.v.adHata = m.yazi; S.soyle(''); } S.ciz(); if (!m.tamam) S.d.querySelector('#ik-adalan')?.focus(); };
    S.iste('ad', { ad: alan.value }); } },
    el('label', { for: 'ik-adalan' }, 'Araç adı', el('small', {}, 'Telefonda, davette, videoda ve burun ekranında görünür')),
    el('div', { class: 'kf-form-ic' }, alan, el('button', { type: 'submit', class: 'kf-ikinci', 'data-o': 'adkaydet' }, 'Kaydet')),
    el('p', { id: 'ik-adhata', class: 'kf-hata', role: 'alert' }, hata));
}
const RUH = [['saskin', 'Şaşkın', 'Engelde durunca'], ['yorgun', 'Yorgun', 'Pil azalınca'], ['mutlu', 'Mutlu', 'En iyi turda']];
function genel(D, S) {
  return [
    adFormu(D, S),
    oz().pil_isigi && [el('h2', {}, 'Pil düzeyi'),
      el('p', { class: 'kf-gri' }, 'Stop bandı soldan sağa pil kadar dolar, dört saniye sonra söner. Yalnız araç dururken.'),
      el('button', { type: 'button', class: 'kf-ana', 'data-o': 'pil', onclick: () => S.iste('pil') }, 'Pili araçta göster'),
      oz().egim && secim(D, 'dokun', 'Dokununca göster', 'Duran aracın üstüne parmağınla bir kez vur')],
    oz().viraj_fari && [el('h2', {}, 'Virajda'), secim(D, 'viraj', 'Viraj farı', 'Direksiyonun döndüğü yandaki ışıklar parlar')],
    oz().ruh_hali && [el('h2', {}, 'Ruh hâli'),
      secim(D, 'ruh', 'Işıkla tepki ver', 'Yalnız dururken, uyarı yokken, en çok iki saniye'),
      el('p', { class: 'kf-gri' }, 'Dokun ve araçta gör'),
      el('div', { class: 'kf-uc' }, RUH.map(([k, ad, alt]) => el('button', { type: 'button', class: 'kf-ikinci', 'data-o': `r-${k}`, onclick: () => S.iste('ruh', { ad: k }) }, el('span', {}, ad, el('small', {}, alt)))))],
  ];
}

/* Işıkların dili: önce biçim, renk yalnız yardımcı. Sıra önceliktir: üstteki yanarken alttaki ona yol verir. */
const DIL = [
  ['Dörtlü', 'Dört köşe birlikte yanıp söner', 'dortlu'], ['Fren', 'Arka bant boydan boya parlar', 'fren_isigi'], ['Ani fren', 'Arka bant ve kaput art arda üç kez çakar', 'otomatik_fren'],
  ['Dönüş', 'Köşedeki ışık dışa doğru akar', 'sinyal'], ['Geri gidiyor', 'Arka bandın ortası beyaz yanar', 'geri_isigi'], ['Önde engel', 'Burnun altı yanıp söner', 'otomatik_fren'], ['Pil az', 'Burnun altında yalnız orta yanıp söner', 'pil'],
  ['Kendi gidiyor', 'Yan çizgi kesik kesik, yavaşça parlayıp kısılır', 'kendi_isigi'], ['Park ederken', 'Kaput çizgileri yaklaştıkça azalır, çok yakında yanıp söner', 'park_modu'], ['Kilitli', 'Öndeki ışık sağa sola gezer', 'surus'],
];
const HALKA = [['Kapak açık', 'Yarım halka'], ['Fiş bağlı', 'Bir yanık, bir sönük'], ['Doluyor', 'Tam halka, yavaşça parlayıp kısılır'], ['Doldu', 'Tam halka, sabit'], ['Sorun var', 'Tam halka, yanıp söner']];
const liste = (L) => el('ul', { class: 'kf-kosul' }, L.map(([ad, m]) => el('li', {}, el('span', {}, ad), el('span', {}, m))));
function dil(D) {
  return [
    el('p', { class: 'kf-gri' }, 'Her ışık biçiminden de tanınır, rengi seçmen gerekmez.'),
    liste(DIL.filter(([, , o]) => oz()[o] !== false)),
    oz().sarj && [el('h2', {}, 'Şarj girişi'), liste(HALKA)],
    oz().kendi_isigi && secim(D, 'ayirt', 'Ayırt etmesi kolay renk', 'Kendi gidiyor ışığı turkuaz yerine mavi yanar'),
  ];
}

/* Paketler: görünüm tek dokunuşla gelir; yenisi araçta o an görünen ışıklardan yapılır */
const SARJ = [['kapali', 'Kapalı'], ['beyaz', 'Beyaz'], ['kirmizi', 'Kırmızı'], ['yesil', 'Yeşil']];
const ornek = (R) => { const k = el('span', { class: 'kf-ornek', 'aria-hidden': 'true' }); R.forEach((c) => { const i = el('i'); if (c) i.style.background = c; else i.className = 'yok'; k.append(i); }); return k; };
function paket(D, S) {
  const kisisel = (p) => /^k\d+$/.test(p.id), hata = S.v.paketHata || '';
  const alan = el('input', { type: 'text', id: 'ik-paket', name: 'paket-adi', maxlength: 20, autocomplete: 'off', autocapitalize: 'words', enterkeyhint: 'done', 'data-o': 'paketad', value: S.v.paket ?? '', 'aria-describedby': 'ik-pakethata', oninput: (e) => { S.v.paket = e.target.value; } });
  if (hata) alan.setAttribute('aria-invalid', 'true');
  return [
    el('p', { class: 'kf-gri' }, 'Fren, dönüş ve uyarı ışıkları her pakette aynı çalışır.'),
    el('ul', { class: 'kf-paketler' }, D.paketler.map((p) => el('li', {},
      el('button', { type: 'button', class: 'kf-paket', 'aria-pressed': String(p.id === D.paket), 'data-o': `p-${p.id}`, onclick: () => S.iste('paket', { id: p.id }) }, ornek(p.renk), el('span', { translate: kisisel(p) ? 'no' : null }, p.ad, p.alt && el('small', {}, p.alt)), p.id === D.paket && el('b', {}, 'Seçili')),
      kisisel(p) && el('button', { type: 'button', class: 'kf-duz', 'aria-label': `${p.ad}, sil`, onclick: () => S.iste('paketSil', { id: p.id }) }, 'Sil')))),
    D.geri && el('p', { class: 'kf-geri', role: 'status' }, 'Paket silindi', el('button', { type: 'button', class: 'kf-duz', onclick: () => S.iste('paketGeri') }, 'Geri al')),
    oz().sarj !== false && [el('h2', { id: 'ik-sarj' }, 'Şarj ışığı'), el('p', { class: 'kf-gri' }, 'Fiş takılıyken yan çizgi önden arkaya pil kadar dolar.'),
      el('div', { class: 'kf-sec', role: 'group', 'aria-labelledby': 'ik-sarj' }, SARJ.map(([k, ad]) => el('button', { type: 'button', 'aria-pressed': String(D.sarj === k), 'data-o': `sj-${k}`, onclick: () => S.iste('sarjIsik', { renk: k }) }, ad)))],
    el('form', { class: 'kf-form', onsubmit: (e) => {
      e.preventDefault(); S.cevap = (m) => { if (m.is !== 'paketEkle') return; S.cevap = null; S.v.paketHata = m.tamam ? '' : m.yazi; if (m.tamam) { S.v.paket = ''; S.soyle(m.yazi || ''); uyg.soyle('Paket saklandı'); } else S.soyle(''); S.ciz(); if (!m.tamam) S.d.querySelector('#ik-paket')?.focus(); };
      S.iste('paketEkle', { ad: alan.value }); } },
      el('label', { for: 'ik-paket' }, 'Şu anki ışıkları sakla', el('small', {}, 'Önce Işıklar ekranında ayarla, sonra buraya bir ad yaz')),
      el('div', { class: 'kf-form-ic' }, alan, el('button', { type: 'submit', class: 'kf-ikinci', 'data-o': 'paketkaydet' }, 'Sakla')),
      el('p', { id: 'ik-pakethata', class: 'kf-hata', role: 'alert' }, hata)),
  ];
}

/* Kamp lambası */
const sureYaz = (s) => { const dk = Math.round(s * 60 / 5) * 5; return dk < 60 ? `${dk} dakika` : `${Math.floor(dk / 60)} saat${dk % 60 ? ` ${dk % 60} dakika` : ''}`; };
function kamp(D, S) {
  const K = D.kamp; let z = null;
  return [
    el('p', { class: 'kf-gri' }, 'Duran araç çevresine sıcak beyaz ışık verir. Araç yürüyünce kapanır.'),
    el('p', { role: 'status' }, K.acik ? `Yanıyor, yaklaşık ${sureYaz(K.saat)} daha` : K.engel || `Yaklaşık ${sureYaz(K.saat)} yanar`),
    el('button', { type: 'button', class: K.acik ? 'kf-ikinci' : 'kf-ana', 'data-o': 'kamp', disabled: !K.acik && !!K.engel, onclick: () => S.iste('kamp', { acik: !K.acik }) }, K.acik ? 'Lambayı kapat' : 'Lambayı yak'),
    el('p', { class: 'kf-uyari' }, 'Aracı çadırın dışında tut. Lityum pil çadırda bırakılmaz, çadırda şarj edilmez.'),
    el('label', { class: 'kf-kaydir' }, el('span', {}, 'Parlaklık', el('b', {}, `%${Math.round(K.parlak * 100)}`)), el('input', { type: 'range', min: 10, max: 100, step: 5, value: Math.round(K.parlak * 100), 'data-o': 'kparlak', oninput: (e) => { const v = +e.target.value; e.target.previousSibling.lastChild.textContent = `%${v}`; clearTimeout(z); z = setTimeout(() => S.iste('kamp', { parlak: v / 100 }), 250); } })),
    oz().park_sensorleri && satir('Yaklaşınca parlasın', 'Kimse yokken kısılır, biri gelince yarım dakika parlar', K.yaklas, () => S.iste('kamp', { yaklas: !K.yaklas })),
    el('h2', { id: 'ik-sinir' }, 'Dönüş için pil bırak'), el('p', { class: 'kf-gri' }, 'Pil buraya inince lamba kendi kapanır.'),
    el('div', { class: 'kf-sec', role: 'group', 'aria-labelledby': 'ik-sinir' }, K.sinirlar.map((n) => el('button', { type: 'button', 'aria-pressed': String(K.sinir === n), 'data-o': `ks-${n}`, onclick: () => S.iste('kamp', { sinir: n }) }, `%${n}`))),
  ];
}

class Sayfa {
  constructor() {
    document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }));
    this.D = null; this.sekme = 'genel'; this.hata = false; this.yazi = ''; this.v = {}; this.n = 0; setInterval(() => this.tazele(), 1000);
    this.not = el('p', { class: 'kf-not', role: 'status' });
    this.govde = el('div', { class: 'kf-govde' }); this.seritler = el('div', { class: 'kf-sekme', role: 'group', 'aria-label': 'Bölüm' });
    this.d = el('dialog', { class: 'kf', 'aria-labelledby': 'ik-ad', onclose: () => { clearTimeout(this.z); this.kapandi?.(); } },
      el('header', {}, el('h1', { id: 'ik-ad' }, 'Işıklar'), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')), this.seritler, this.not, this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, input, select')) return; e.stopPropagation(); });      // boşluk yine STOP
    document.body.append(this.d);
  }
  /* Süre ve engel zamanla değişir: Kamp açıkken yarım dakikada bir, engel varken 2 saniyede bir okunur */
  tazele() { if (this.d.open && !document.hidden && bagli() && this.sekme === 'kamp' && this.D && ++this.n % (this.D.kamp.engel ? 2 : 30) === 0 && document.activeElement?.type !== 'range') gonder('oku'); }
  ac() { uyg.birak?.(); this.yazi = ''; if (!this.d.open) this.d.showModal(); this.oku(); }
  oku() { this.hata = false; clearTimeout(this.z); this.z = setTimeout(() => { if (!this.D) { this.hata = true; this.ciz(); } }, 4000); if (bagli()) gonder('oku'); else { this.D = null; this.hata = true; } this.ciz(); }
  iste(is, ek) { if (!bagli()) { this.soyle('Araca ulaşılamadı. Bağlantıyı kontrol et.'); return; } this.soyle(''); gonder(is, ek); }
  soyle(m) { this.yazi = m || ''; this.not.textContent = this.yazi; this.not.hidden = !this.yazi; if (!this.d.open && m) uyg.soyle(m, 3200); }
  mesaj(m) {
    if (m.type === 'isikDurum') { this.D = m; this.hata = false; if (uyg.arka.g) uyg.arka.g.ad = m.ad || m.profilAd; if (this.d.open) this.ciz(); }
    if (m.type === 'isikYanit') { this.soyle(m.yazi || ''); this.cevap?.(m); }
  }
  ciz() {
    const L = BOLUM.filter(([, , v]) => v()), odak = this.d.contains(document.activeElement) ? document.activeElement.dataset?.o : null, kay = this.govde.scrollTop;
    if (!L.some(([k]) => k === this.sekme)) this.sekme = L[0][0];
    this.seritler.hidden = L.length < 2;
    this.seritler.replaceChildren(...L.map(([k, ad]) => el('button', { type: 'button', 'data-o': `s-${k}`, 'aria-pressed': String(k === this.sekme), onclick: () => { this.kapandi?.(); this.sekme = k; this.soyle(''); this.ciz(); this.govde.scrollTop = 0; } }, ad)));
    this.not.hidden = !this.yazi;
    if (this.hata) this.govde.replaceChildren(el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, 'Işık ayarları okunamadı. Aracın açık ve bağlı olduğunu kontrol et.'), el('button', { type: 'button', class: 'kf-ana', onclick: () => this.oku() }, 'Yeniden dene')));
    else if (!this.D) this.govde.replaceChildren(...[0, 1, 2].map(() => el('span', { class: 'kf-iskelet', 'aria-hidden': 'true' })), el('p', { class: 'gizli', role: 'status' }, 'Işık ayarları okunuyor'));
    else this.govde.replaceChildren(...[L.find(([k]) => k === this.sekme)[3](this.D, this)].flat(4).filter((x) => x));
    this.govde.scrollTop = kay;
    if (odak && !['adkaydet', 'paketkaydet'].includes(odak)) this.d.querySelector(`[data-o="${CSS.escape(odak)}"]`)?.focus({ preventScroll: true });
  }
}

let sayfa = null, ws = null;
uyg.isikSayfa = () => (sayfa ||= new Sayfa()).ac();
const mesaj = (e) => { let m; try { m = JSON.parse(e.data); } catch { return; } if (m.type === 'isikDurum' || m.type === 'isikYanit') { sayfa?.mesaj(m); } };
setInterval(() => { if (uyg.arka.ws === ws) return; ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); }, 250);
