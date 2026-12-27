/* Zifyr çarpma sonrası kontrol. Kurallar ve ölçüm araçtadır (pi/carpma_kontrol.py); burası sorar ve gösterir. */
import { $, e, gun, satir, sayfa, tr, yap } from './sayfa-ortak.js';

const ANLAT = {
  direksiyon: ['Direksiyonu oynat', 'Ön tekerlerden elini çek. Direksiyon önce sağa, sonra sola döner ve ortalanır. Motor çalışmaz.'],
  teker: ['Ölçümü başlat', 'Motor kilitli. Düğmeye bas, aracı elinle 30 cm ileri it. Teker sensörünün yolu saydığına bakılır.'],
  sensor: ['Sensörleri dinle', 'Aracı düz yere bırak ve elini çek. Park, hareket ve teker sensörleri iki saniye dinlenir.'],
};
const DURUM = { temiz: 'Temiz', kusur: 'Sorun var', simdi: 'Sürüyor', sirada: 'Sırada', bekliyor: 'Bekliyor', yok: 'Takılı değil' };
const ADIM = { direksiyon: 'direksiyon', teker: 'tekerler', sensor: 'sensörler' };
const dugme = (ad, f, sinif, od) => e(`button.${sinif}`, { type: 'button', onclick: yap(f), 'data-od': od, 'data-ilk': sinif === 'ana' ? '' : null }, ad);
const vurus = (x) => ({ önden: 'Önden çarptı', arkadan: 'Arkadan çarptı', sağdan: 'Sağdan çarptı', soldan: 'Soldan çarptı' }[x.yonAd] || 'Çarptı');

function simdi(D, a) {
  const s = D.asama, [ad, yazi] = ANLAT[a.id];
  if (!s) {
    return [e('p.not', {}, a.durum === 'kusur' ? 'Parçayı onar, sonra bu adımı yeniden dene.' : yazi), D.notu && e('p.uy', { role: 'alert' }, D.notu), D.engel && D.engel !== D.notu && e('p.uy', {}, D.engel),
      e('div.sira', {}, dugme(a.durum === 'kusur' ? 'Yeniden dene' : ad, () => S.iste({ is: 'basla' }), 'ana', 'bas'))];
  }
  if (s.evre === 'soru') {
    return [e('p.soru', {}, s.soru), e('div.sira', {}, dugme('Evet, sorunsuz', () => S.iste({ is: 'cevap', tamam: true }), 'ana', 'bas'), dugme('Hayır, sorun var', () => S.iste({ is: 'cevap', tamam: false }), 'ikincil', 'hayir'))];
  }
  const it = s.evre === 'it';
  return [e('p.not', {}, { hareket: 'Direksiyon dönüyor. Tekerleri izle.', it: 'Aracı elinle ileri it.', olcuyor: 'Sensörler dinleniyor. Araca dokunma.' }[s.evre]),
    it && e('div.ilerle', { role: 'progressbar', 'aria-label': 'Ölçülen yol', 'aria-valuemin': 0, 'aria-valuemax': 100, 'aria-valuenow': Math.round(100 * s.yol) }, e('i', { style: `transform:scaleX(${s.yol})` })),
    e('div.sira', {}, it && D.sim && dugme('Benzetimde it', () => S.iste({ is: 'it' }), 'ikincil', 'it'), dugme('Durdur', () => S.iste({ is: 'iptal' }), 'ikincil', 'dur'))];
}

function ciz(D) {
  const b = D.bekleyen, sorun = D.yazHata && e('p.bildirim', { role: 'alert' }, 'Kontrol hafıza kartına yazılamıyor. Bakım → Araç sağlığı → Hafıza sekmesine bak.');
  const gecmis = D.gecmis.length > 0 && e('div.blok', {}, e('h2', {}, 'Önceki kontroller'),
    D.gecmis.map((x) => satir(vurus(x), [gun(x.saat), x.sayi > 1 && `${x.sayi} darbe`].filter(Boolean).join(', '), x.onarilan.length ? `Onarıldı: ${x.onarilan.map((a) => ADIM[a]).join(', ')}` : 'Temiz')));
  if (!b) {
    return [sorun, e('div.durum', {}, e('h2.bas', { tabIndex: -1, 'data-ilk': '' }, onceki ? 'Kontrol temiz, sürüş açıldı' : 'Bekleyen kontrol yok'),
      e('p', {}, onceki ? 'Sonuç kayda geçti. Gazı bırakıp yeniden basınca araç yürür.' : 'Araç sert çarparsa durur, dörtlüleri yakar ve kontrol burada açılır.'), onceki && e('div.sira', {}, e('a.ana', { href: '/' }, 'Sürüşe dön'))), gecmis];
  }
  onceki = true;
  const son = D.adimlar.filter((a) => a.durum !== 'yok'), biten = son.filter((a) => a.durum === 'temiz').length;
  return [sorun, e('div.durum', {}, e('h2.bas', {}, vurus(b)), e('p', {}, `Hızı bir anda ${tr(b.hiz * 3.6, 0)} km/sa değişti. Motor kilitli, üç adım temiz çıkınca açılır.`)),
    e('ol.adimlar', { 'aria-label': `${son.length} adımın ${biten} tanesi temiz` }, D.adimlar.map((a, i) => {
      const acik = a.id === D.sira;
      return e(`li.${a.durum}`, { 'aria-current': acik ? 'step' : null }, e('span.no', { 'aria-hidden': 'true' }, a.durum === 'temiz' ? '✓' : String(i + 1)), e('div', {}, e('div.bas2', {}, e('h3', {}, a.ad), e('span' + (a.durum === 'kusur' ? '.uy' : '.soluk'), {}, DURUM[a.durum])),
        a.metin && e('p.uy', {}, a.metin), a.onceki.length > 0 && e('p.soluk', {}, `Çarpmadan önce de ölçmüyordu: ${a.onceki.join(', ')}`), acik && simdi(D, a)));
    })), gecmis];
}
let onceki = false;                                                   // bu sayfada bir kontrol görüldü mü: bitince sonuç gösterilir
const S = sayfa('/api/carpma', ciz, (D) => (D?.asama ? 350 : 1500));
