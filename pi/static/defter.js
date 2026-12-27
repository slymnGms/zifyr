/* Zifyr hayat defteri. Kayıt araçtadır (pi/hayat_defteri.py); burası gösterir, sahibi isterse siler. */
import { $, e, gun, satir, sayfa, sor, tr, yap } from './sayfa-ortak.js';

const dilde = () => (window.ZDIL?.dil === 'en' ? 'en-GB' : 'tr-TR');
const ayAdi = (k, yil = true) => new Date(+k.slice(0, 4), +k.slice(5) - 1, 1).toLocaleDateString(dilde(), { month: 'long', ...(yil && { year: 'numeric' }) });
const sure = (s) => (s < 3600 ? `${Math.round(s / 60)} dk` : `${Math.floor(s / 3600)} sa${Math.floor((s % 3600) / 60) ? ` ${Math.floor((s % 3600) / 60)} dk` : ''}`);
const tur = (ms) => { const s = ms / 1000, d = Math.floor(s / 60); return d ? `${d}:${(s - 60 * d).toFixed(2).padStart(5, '0').replace('.', ',')}` : `${s.toFixed(2).replace('.', ',')} sn`; };
const km = (x) => tr(x, x < 10 ? 2 : x < 100 ? 1 : 0);
const deger = (ad, v) => v != null && v !== false && e('div', {}, e('dt', {}, ad), e('dd', {}, v));
const ONAR = { direksiyon: 'direksiyon', teker: 'tekerler', sensor: 'sensörler' };

let secili = null, D = null;
const bakilan = new Set();

/* Ay kartı: ay başına bir tane. Biten ayın kartı değişmez, süren ayınki dolmaya devam eder. */
function kart() {
  const L = D.aylar; if (!L.length) return e('div.blok', {}, e('h2', {}, 'Ay kartı'), e('p.soluk', {}, D.saatVar ? 'İlk sürüşten sonra bu ayın kartı burada dolmaya başlar.' : 'Aracın saati henüz ayarlı değil. Bu sayfayı açmak saati telefondan ayarlar.'));
  const i = Math.max(0, L.findIndex((x) => x.ay === (secili ?? D.yeni ?? L[0].ay))), a = L[i];
  if (a.ay === D.yeni && !bakilan.has(a.ay)) { bakilan.add(a.ay); secili = a.ay; S?.iste({ is: 'goruldu', ay: a.ay }).catch(() => {}); }
  const gec = (y, ad, yol) => e('button.ok', { type: 'button', 'aria-label': ad, disabled: !L[i + y], 'data-od': 'ay' + y, onclick: () => { secili = L[i + y].ay; S.yenile(); } }, ok(yol));
  return e('div.blok', {}, e('article.kart', { 'aria-label': 'Ay kartı' }, e('div.kbas', {}, gec(1, 'Önceki ay', 'M12 4L6 10L12 16'), e('h2', { translate: 'no' }, ayAdi(a.ay)), gec(-1, 'Sonraki ay', 'M8 4L14 10L8 16')),
    e('div.arac', { 'aria-hidden': 'true' }, ['govde', 'kirmizi', 'beyaz'].map((k) => e('img', { src: `/s/gorsel/b0_${k}.webp`, alt: '' }))),
    a.km != null ? e('p.yol', {}, e('b', {}, km(a.km)), ' km') : e('p.yol', {}, e('b', {}, sure(a.sn))),
    e('p.ozet', {}, `${a.surus} sürüş, ${sure(a.sn)}`),
    e('dl.dort', {}, deger('En yüksek hız', a.hiz && `${tr(a.hiz)} km/sa`), deger('En iyi tur', a.enIyi && tur(a.enIyi)), D.carpmaVar && deger('Çarpma', String(a.carpma)), deger('Onarım ve bakım', String(a.onarim))),
    a.sureli && e('p.soluk', {}, 'Bu ay sürüyor, kart ay sonunda tamamlanır.')));
}
function ok(yol) { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); for (const [k, v] of Object.entries({ width: 20, height: 20, viewBox: '0 0 20 20', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v); const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', yol); s.append(p); return s; }

function ciz(d) {
  D = d; const ilk = d.ilk.filter((x) => x.oldu), kalan = d.ilk.filter((x) => !x.oldu && x.id !== 'carpma' && x.id !== 'onarim');
  return [(d.yazHata || d.bozuk) && e('p.bildirim', { role: 'alert' }, d.yazHata ? 'Defter hafıza kartına yazılamıyor. Bakım → Araç sağlığı → Hafıza sekmesine bak.' : 'Eski defter okunamadı, yenisi başlatıldı.'),
    kart(),
    e('div.blok', {}, e('h2', {}, 'Bugüne kadar'), e('dl.sayilar', {}, deger('Yol', d.km != null && `${km(d.km)} km`), deger('Sürüş süresi', sure(d.sn)), deger('En yüksek hız', d.hiz && `${tr(d.hiz)} km/sa`), deger('En iyi tur', d.tur && tur(d.tur.ms))),
      d.bas && e('p.soluk', {}, `Defter ${gun(d.bas)} günü başladı`)),
    e('div.blok', {}, e('h2', {}, 'İlkler'), ilk.map((x) => satir(x.ad, null, x.saat ? gun(x.saat) : 'Günü bilinmiyor')), kalan.length > 0 && satir(e('span.soluk', {}, 'Sıradaki'), null, kalan[0].ad)),
    e('div.blok', {}, e('h2', {}, 'Çarpma ve onarımlar'), d.olaylar.length ? d.olaylar.map((x) => (x.tur === 'bakim' ? satir(x.ad, 'Bakım', gun(x.saat)) : satir(x.onarilan.length ? `Çarptı, onarıldı: ${x.onarilan.map((a) => ONAR[a]).join(', ')}` : 'Çarptı, kontrol temiz', x.sayi > 1 ? `${x.sayi} darbe` : null, gun(x.saat))))
      : e('p.soluk', {}, 'Kayıtlı çarpma ya da onarım yok.')),
    e('div.blok', {}, e('h2', {}, 'Defterin yeri'), e('p.soluk', {}, 'Defter yalnız araçta durur, hiçbir yere gönderilmez. Konum ve isim içermez.'),
      e('button.ikincil.sil', { type: 'button', 'data-od': 'sil', onclick: () => sor('Hayat defteri silinsin mi?', 'İlkler, en iyi tur ve ay kartları silinir, geri alınamaz. Yol sayacı, bakım defteri ve çarpma kontrolü kayıtları kendi yerlerinde kalır.', 'Defteri sil', yapSil) }, 'Defteri sil'))];
}
async function yapSil() { secili = null; await S.iste({ is: 'sil', onay: true }); }
const S = sayfa('/api/defter', ciz, () => 5000);
window.ZDIL?.dinle(() => S.yenile());
