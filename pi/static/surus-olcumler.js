/* Zifyr sürüş uygulaması, "Ölçümler" penceresi: zemin tutuşu, pil karnesi, titreşim, sürüş kayıtları (olcum-kaydi.md).
   Tanılama → Arızalar altındaki düğmeden açılır. Araçtaki kurallar pi/olcumler.py, zemin.py, pil_saglik.py, mekanik.py, olcum_kaydi.py'dedir:
   burası yalnız ister ve gösterir. Görünüm konfor.css'teki kf- sınıflarıdır. */
import { el } from './surus-konfor.js';
import { TUR_AD } from './surus-ongoz.js';
import * as ruya from './surus-ruya.js';
const AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo;
const tr = (n, k = 1) => (n == null ? '—' : n.toFixed(k).replace('.', ','));
const TARIH = new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const zaman = (s) => (s == null ? 'Tarih bilinmiyor' : TARIH.format(new Date(s * 1000)));
const boy = (b) => (b < 1e6 ? `${Math.max(1, Math.round(b / 1e3))} KB` : `${tr(b / 1e6, b < 1e7 ? 1 : 0)} MB`);
const sure = (s) => (s < 60 ? `${Math.round(s)} sn` : `${Math.floor(s / 60)} dk ${Math.round(s % 60)} sn`);
const TUR = { fren: 'Zemin tutuşu', yavaslama: 'Yuvarlanma', hiz: 'Tam gaz hızı' };
const NASIL = {
  fren: 'Aracı sen sürersin: hızlan, sonra gaz kolunu sonuna kadar geri çek ve araç durana dek tut. Üç geçerli fren gerekir.',
  yavaslama: 'Aracı sen sürersin: hızlan, gazı bırak ve araç kendi kendine yavaşlasın. Üç kez yap.',
  hiz: 'Aracı sen sürersin: gazı bir saniye sabit tut, sonra dur. Üç kez yap, birinde gazı belirgin farklı tut.',
};
const KARAKTER = { normal: 'Normal', hali: 'Halı', kaygan: 'Kaygan' };
const EGILIM = {
  sabit: ['Belirgin değişim yok', 'Son üç sürüşün direnci ilk ölçümlere yakın.'],
  artiyor: ['Direnç artıyor', 'Pil yaşlanıyor olabilir. Fişi ve kabloyu da kontrol et, gevşek fiş de direnci artırır.'],
  cok: ['Direnç çok arttı', 'Önce fişi ve kabloyu kontrol et. Onlar sağlamsa pili değiştirmeyi düşün.'],
  sicaklik: ['Karşılaştırılamıyor', 'Soğuk pilin direnci yüksek çıkar. Benzer sıcaklıkta üç sürüş daha gerekir.'],
};
const IZ = {
  ogreniyor: ['Sağlam titreşim izi öğreniliyor', 'Tekerler sıkı ve düzgünken sür. Uyarı, iz tamamlanınca çalışmaya başlar.'],
  izliyor: ['Belirgin artış yok', 'Bu sonuç aracın sağlam olduğunu kanıtlamaz. Tekerleri yine gözünle kontrol et.'],
  olculmez: ['Bu araçta ölçülemiyor', 'Hareket sensörü bu titreşimi görecek hızda okunmuyor. Tekerleri elle kontrol et.'],
};
const DONEN = { teker: ['Teker turuyla yinelenen titreşim arttı', 'Dur ve kontrol et: teker somunları sıkı mı, teker yalpalıyor mu, lastik janttan ayrılmış mı, mil eğik mi?'], mil: ['Orta mil turuyla yinelenen titreşim arttı', 'Dur ve kontrol et: orta mil eğik mi, bağlantı vidaları sıkı mı, dişlilere bir şey takılmış mı?'] };
const HATA = { dolu: ['Disk dolu, yeni kayıt yapılmıyor', 'Birkaç kaydı sil ya da aracın diskinde yer aç.'], disk: ['Kayıt diske yazılamıyor', 'Aracın hafıza kartını kontrol et. Sürüş bundan etkilenmez.'] };

async function iste(yol, govde) {
  const dur = new AbortController(), z = setTimeout(() => dur.abort(), 6000);
  let r;
  try { r = await fetch(`/olcumler/${yol}`, { signal: dur.signal, ...(govde ? { method: 'POST', headers: { 'X-Zifyr': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : {}) }); }
  catch { throw new Error('Araca ulaşılamadı. Bağlantıyı kontrol et.'); } finally { clearTimeout(z); }
  if (!r.ok) throw new Error(r.status < 500 && r.status !== 401 ? await r.text() : r.status === 401 ? 'Bu telefon araca bağlı değil. Sayfayı yenile.' : 'Araç yanıt veremedi. Biraz sonra yeniden dene.');
  return r.json();
}

export class Olcumler {
  constructor(u) { this.u = u; this.k = null; this.gizli = true; }
  /* Telemetri: zemin ölçümünün durumu ve kayıt */
  oku(k) {
    const once = this.k?.zemin.durum; this.k = k; if (!k) return;
    if (once && once !== k.zemin.durum && k.zemin.durum !== 'bos') this.gizli = false;
    if (k.kayit.hata && !this.uyardi) { this.uyardi = true; this.u.soyle(HATA[k.kayit.hata][0], 3200); }
  }
  deger() {
    const oz = this.u.arka.g.oz, v = !DEMO && ['zemin_olcumu', 'pil_sagligi', 'titresim_izi', 'olcum_kaydi'].some((a) => oz[a]);
    return { v, not: this.k?.kayit.hata ? HATA[this.k.kayit.hata][0] : this.k?.titresim ? 'Titreşim arttı, tekerleri kontrol et' : [oz.zemin_olcumu && 'zemin tutuşu', oz.pil_sagligi && 'pil karnesi', oz.titresim_izi && 'titreşim', oz.olcum_kaydi && 'sürüş kayıtları'].filter(Boolean).join(', ').replace(/^./, (c) => c.toLocaleUpperCase('tr')), tap: () => this.ac() };
  }
  /* Sürüş ekranındaki şerit; performans ölçümüyle aynı yer, ikisi aynı anda çalışmaz */
  serit() {
    const z = this.k?.zemin; if (DEMO || !z || this.gizli || z.durum === 'bos') return null;
    const vazgec = () => { this.gizli = true; iste('zemin/iptal', {}).catch(() => { this.gizli = false; this.u.soyle('Araca ulaşılamadı. Bağlantıyı kontrol et.', 3200); }); this.u.setState({}); };
    if (z.durum === 'bitti') return { v: true, yazi: 'Ölçüm tamamlandı', alt: 'Dur ve sonuca bak', dugme: 'Sonuç', tap: () => { this.gizli = true; this.ac('zemin'); } };
    if (z.durum === 'gecersiz') return { v: true, yazi: 'Ölçüm bitmedi', alt: z.yazi, dugme: 'Kapat', tap: vazgec };
    return { v: true, yazi: z.yazi, alt: `${TUR[z.tur]}: ${z.n} / ${z.gerek}`, dugme: 'Vazgeç', tap: vazgec };
  }
  ac(sekme) { this.u.birak(); (this.sayfa ||= new Sayfa(this)).ac(sekme); }
}

class Sayfa {
  constructor(k) {
    const { oz } = k.u.arka.g;
    this.k = k; this.tur = 'fren'; this.v = {}; this.onay = false; this.sor = null;
    document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }));
    this.govde = el('div', { class: 'kf-govde' });
    this.sekmeler = [['zemin', 'Zemin', oz.zemin_olcumu], ['pil', 'Pil', oz.pil_sagligi], ['titresim', 'Titreşim', oz.titresim_izi], ['kayit', 'Kayıtlar', oz.olcum_kaydi]].filter((s) => s[2]).map(([id, ad]) => el('button', { type: 'button', 'data-id': id, onclick: () => this.git(id) }, ad));
    this.sekme = this.sekmeler[0].dataset.id;
    this.d = el('dialog', { class: 'kf', 'aria-labelledby': 'ol-ad', onclose: () => { clearInterval(this.z); this.onay = false; this.sor = this.ruya = null; } },
      el('header', {}, el('h1', { id: 'ol-ad' }, 'Ölçümler'), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')),
      this.sekmeler.length > 1 && el('div', { class: 'kf-sekme', role: 'group', 'aria-label': 'Bölüm' }, this.sekmeler), this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a')) return; e.stopPropagation(); });     // boşluk yine STOP
    document.body.append(this.d);
  }
  ac(sekme) { if (!this.d.open) this.d.showModal(); clearInterval(this.z); this.z = setInterval(() => { if (!document.hidden && this.sekme !== 'kayit' && !this.mesgul) this.al(); }, 1500); this.git(this.sekmeler.some((b) => b.dataset.id === sekme) ? sekme : this.sekme); }
  git(id) { this.sekme = id; this.hata = this.sor = this.ruya = null; for (const b of this.sekmeler) b.setAttribute('aria-pressed', b.dataset.id === id); this.ciz(); this.al(); }
  yol() { return this.sekme === 'zemin' ? `zemin?tur=${this.tur}` : this.sekme; }
  async al() {
    const s = this.sekme, y = this.yol(); if (this.alinan === y) return; this.alinan = y;
    try { const d = await iste(y); if (y === this.yol() && !this.mesgul) this.koy(s, d); } catch (e) { if (y === this.yol()) this.koptu(e); } finally { if (this.alinan === y) this.alinan = null; }
  }
  koy(s, d) { const y = JSON.stringify(d), degisti = this.v[s]?.y !== y || this.kopuk; this.kopuk = null; this.v[s] = { d, y }; if (degisti && this.sekme === s && this.d.open) this.ciz(); }
  koptu(e) { if (this.kopuk === e.message) return; this.kopuk = e.message; if (this.d.open) this.ciz(); }
  async emir(ne, govde = {}) {
    if (this.mesgul) return null; this.mesgul = true; this.hata = null; const s = this.sekme; this.ciz();
    try { const d = await iste(`${s}/${ne}`, govde); this.mesgul = false; this.sor = null; this.hata = d.hata; this.v[s] = null; this.koy(s, d); return d; }
    catch (e) { this.mesgul = false; this.hata = e.message; this.ciz(); return null; }
  }
  ciz() {
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, y = this.govde.scrollTop, d = this.v[this.sekme]?.d;
    const uygun = d && (this.sekme !== 'zemin' || d.tur === this.tur);
    this.govde.replaceChildren(...[this.sekme === 'zemin' && this.turSec(), this.hata && el('p', { role: 'alert' }, this.hata), uygun && this.kopuk && el('p', { role: 'alert' }, this.kopuk, ' Son okunan değerler görünüyor.'), uygun ? this[`${this.sekme}Ciz`](d) : this.bekle()].flat(3).filter(Boolean)); this.govde.scrollTop = y;
    if (o) (this.govde.querySelector(`[data-o="${o}"]`) || this.d).focus?.();
  }
  bekle() {
    return this.kopuk ? el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, this.kopuk), el('button', { type: 'button', class: 'kf-ana', 'data-o': 'yeniden', onclick: () => { this.kopuk = null; this.ciz(); this.al(); } }, 'Yeniden dene'))
      : el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, 'Araçtan okunuyor'));
  }
  dugme(o, yazi, f, tur = 'duz', kapali = false) { return el('button', { type: 'button', class: `kf-${tur}`, 'data-o': o, disabled: kapali || !!this.mesgul, onclick: f }, yazi); }
  /* Geri alınamayan işler: aynı yerde, ne olacağını söyleyen ikinci adım */
  sorgu(baslik, yazi, evet, f) { return el('div', { class: 'kf-uyari', role: 'group', 'aria-label': baslik }, el('h2', {}, baslik), el('p', {}, yazi), el('div', { class: 'kf-iki' }, this.dugme('evet', evet, f, 'ikinci'), this.dugme('hayir', 'Vazgeç', () => { this.sor = null; this.ciz(); }, 'ikinci'))); }
  sorDugme(o, yazi, tur) { return this.dugme(o, yazi, () => { this.sor = o; this.ciz(); this.govde.querySelector('[data-o="hayir"]')?.focus(); }, tur); }

  /* ---- Zemin ---- */
  turSec() { return el('div', { class: 'kf-sec', role: 'group', 'aria-label': 'Ölçüm türü' }, Object.entries(TUR).map(([id, ad]) => el('button', { type: 'button', 'data-o': id, 'aria-pressed': id === this.tur, onclick: () => { this.tur = id; this.git('zemin'); } }, ad))); }
  zeminSonuc(r, d) {
    const U = this.k.u, ad = KARAKTER[r.oneri], secili = d.secili === r.oneri;
    return [el('p', { class: 'kf-deger' }, el('b', {}, tr(r.deger)), ` ${r.birim}${r.bel ? ` ± ${tr(r.bel)}` : ''}`, el('small', {}, r.tur !== 'fren' ? TUR[r.tur] : r.kaydi ? 'Lastik bu yavaşlamada kaymaya başladı' : 'Lastik kaymadı, zemin en az bu kadar tutuyor')),
      r.cok_kaygan && el('div', { class: 'kf-uyari' }, el('h2', {}, 'Bu zemin çok kaygan'), el('p', {}, 'Kaygan karakteri bile bu tutuşa göre sert frenliyor. Çok yavaş sür ya da başka yerde sür.')),
      r.tur === 'fren' && !r.kaydi && el('p', {}, 'Kayma sınırı görülmediği için karakter önerilmiyor.'),
      ad && [el('h2', {}, `Bu zemin için öneri: ${ad}`), el('p', {}, secili ? 'Bu karakter zaten seçili.' : 'Karakter kendiliğinden değişmez. İstersen buradan seç.'), !secili && this.dugme('sec', `${ad} karakterini seç`, () => { U.arka.gonder({ type: 'karakter', ad: r.oneri }); U.soyle(`Karakter: ${ad}`); setTimeout(() => this.al(), 300); }, 'ikinci')],
      r.araca != null && (r.yazildi ? el('p', { role: 'status' }, 'Değer araca yazıldı, araç yeniden başlayınca geçerli olur.')
        : !d.yazilir ? el('p', { class: 'kf-gri' }, 'Bu bir benzetim, ölçülen değer araca yazılmaz.')
          : this.sor === 'yaz' ? this.sorgu('Değer araca yazılsın mı?', `Fren ve hız hesapları ${tr(r.araca, 2)} ${r.birim} ile yapılır, araç yeniden başlayınca geçerli olur. Eski değerin yedeği araçta kalır.`, 'Araca yaz', () => this.emir('araca-yaz', { tur: this.tur }))
            : this.sorDugme('yaz', 'Ölçülen değeri araca yaz', 'duz'))];
  }
  zeminCiz(d) {
    const engel = d.kosul.find((q) => !q.tamam), sonuc = d.sonuc && d.sonuc.tur === d.tur ? d.sonuc : null, suruyor = d.durum === 'hazir', U = this.k.u;
    const satir = (q) => el('li', { class: q.tamam ? '' : 'kf-eksik' }, el('span', {}, q.ad), el('span', {}, q.tamam ? '' : 'Eksik: ', q.yazi));
    const basla = async () => { const r = await this.emir('basla', { tur: this.tur, onay: this.onay }); if (r && !r.hata) { this.k.gizli = false; this.d.close(); if (!['surus', 'kamera'].includes(U.state.ekran)) U.git('surus'); } };
    if (suruyor) return [el('h2', {}, `${TUR[d.olculen]} ölçülüyor`), el('p', { role: 'status' }, `${d.yazi}: ${d.n} / ${d.gerek}`), this.dugme('don', 'Sürüşe dön', () => { this.d.close(); if (!['surus', 'kamera'].includes(U.state.ekran)) U.git('surus'); }, 'ana'), this.dugme('iptal', 'Ölçümden vazgeç', () => this.emir('iptal', { tur: this.tur }), 'duz')];
    return [sonuc && this.zeminSonuc(sonuc, d), sonuc && el('h2', {}, 'Yeniden ölç'), el('p', {}, NASIL[this.tur]), el('ul', { class: 'kf-kosul' }, d.kosul.map(satir)),
      el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'onay', 'aria-checked': this.onay, onclick: () => { this.onay = !this.onay; this.ciz(); } }, el('span', {}, 'Alan boş ve geniş', el('small', {}, 'Önünde en az 10 metre açıklık var, yakında insan, hayvan ya da merdiven yok.')), el('b', {}, this.onay ? 'Onaylandı' : 'Onayla')),
      this.dugme('basla', this.mesgul ? 'Başlatılıyor' : 'Ölçümü başlat', basla, 'ana', !!engel || !this.onay),
      el('p', { class: 'kf-gri' }, engel ? 'Önce eksik koşulu tamamla.' : this.onay ? 'STOP ölçümü her an keser. Hız sınırın ve asistan aynen çalışır.' : 'Başlatmak için alanın boş olduğunu onayla.'),
      el('h2', {}, 'Geçmiş'), d.gecmis.length ? el('ul', { class: 'kf-liste' }, d.gecmis.map((r) => el('li', {}, el('span', {}, el('b', {}, `${tr(r.deger)} ${r.birim}`), r.bel ? ` ± ${tr(r.bel)}` : '', el('small', {}, [zaman(r.saat), r.tur === 'fren' && (r.kaydi ? 'lastik kaydı' : 'lastik kaymadı'), r.oneri && `öneri ${KARAKTER[r.oneri]}`].filter(Boolean).join(', '))))))
        : el('p', { class: 'kf-gri' }, 'Bu türde ölçüm yok. İlk sonuç burada görünür.'),
      d.geri ? el('p', { role: 'status', class: 'kf-geri' }, 'Bütün ölçümler silindi', this.dugme('sil', 'Geri al', () => this.emir('geri', { tur: this.tur }))) : d.gecmis.length > 0 && this.dugme('sil', 'Üç türün bütün ölçümlerini sil', () => this.emir('sil', { tur: this.tur }))];
  }

  /* ---- Pil ---- */
  pilCiz(d) {
    const r = d.direnc, e = d.egilim, E = EGILIM[e.durum], kalan = d.gerek - d.surus, ad = `Pil ${d.no}`;
    const satir = (a, b, alt) => el('li', {}, el('span', {}, a, alt && el('small', {}, alt)), el('span', { class: 'kf-sayi' }, b));
    return [d.kayit === 'bozuk' && el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, 'Pil geçmişi okunamadı'), el('p', {}, 'Dosya bozulmuş, yeni geçmiş başlatıldı. Eski dosya araçta duruyor.')), d.yazHata && el('p', { role: 'alert' }, 'Pil geçmişi diske yazılamıyor. Aracın hafıza kartını kontrol et.'),
      d.piller.length > 1 && el('div', { class: 'kf-piller', role: 'group', 'aria-label': 'Takılı pil' }, d.piller.map((p) => el('button', { type: 'button', 'data-o': `p${p.no}`, 'aria-pressed': p.no === d.no, onclick: () => p.no !== d.no && this.emir('sec', { no: p.no }) }, `Pil ${p.no}`))),
      r ? el('p', { class: 'kf-deger' }, el('b', {}, tr(r.r, 0)), ` mΩ ± ${tr(r.bel, 0)}`, el('small', {}, `${ad} iç direnci, kablo ve fiş dahil. Tahmindir.`))
        : el('div', {}, el('h2', {}, 'Yeterli ölçüm yok'), el('p', {}, d.surus ? `${ad} için ${kalan} sürüş daha gerekiyor. Ölçüm sürerken kendiliğinden yapılır.` : `${ad} henüz ölçülmedi. ${d.gerek} sürüşten sonra karnesi burada çıkar, ölçüm sürerken kendiliğinden yapılır.`), d.simdi.n > 0 && el('p', { class: 'kf-gri' }, `Bu sürüşte ${Math.min(d.simdi.n, d.simdi.gerek)} / ${d.simdi.gerek} ölçüm alındı.`)),
      r && (E ? [el('h2', {}, E[0]), el('p', {}, E[1])] : [el('h2', {}, 'Değişim henüz belli değil'), el('p', {}, `Karşılaştırma için ${e.kalan} sürüş daha gerekiyor.`)]),
      e.oran != null && e.sicaklik === false && el('p', { class: 'kf-gri' }, 'Pil sıcaklığı ölçülmüyor. Soğuk havada direnç yüksek çıkar, tek başına yaşlanma demek değildir.'),
      el('ul', {}, e.oran != null && satir('Direnç değişimi', e.oran < 0 ? `%${-e.oran} azaldı` : `%${e.oran} arttı`, 'İlk üç sürüşe göre'),
        satir('Kapasite', d.kapasite ? `yaklaşık ${d.kapasite.mah} mAh` : 'Yeterli ölçüm yok', d.kapasite ? `Üstünde yazan ${d.anma} mAh değerinin %${d.kapasite.yuzde} kadarı` : 'Dolu pille başlayıp yarıdan aza inen iki sürüş gerekir'),
        satir('Hücreler arası fark', d.fark == null ? 'Ölçülmedi' : `${d.fark} mV`, d.fark == null ? 'Araç açıkken 20 saniye durunca okunur' : d.fark > 30 ? 'Yüksek: şarj cihazında dengeli şarj et' : 'Normal')),
      el('p', {}, 'Karne şişmeyi ve darbeyi göremez. Pili her sürüşten önce gözünle kontrol et; şişmiş ya da ezilmiş pili kullanma.'),
      el('h2', {}, 'Sürüşler'), d.gecmis.length ? el('ul', { class: 'kf-liste' }, d.gecmis.map((x) => el('li', {}, el('span', {}, zaman(x.saat), el('small', {}, [`${x.n} ölçüm`, x.c != null && `${tr(x.c, 0)} °C`].filter(Boolean).join(', '))), el('span', { class: 'kf-sayi' }, `${tr(x.r, 0)} mΩ`)))) : el('p', { class: 'kf-gri' }, 'Ölçüme yeten sürüşler burada sıralanır.'),
      this.sor === 'pilsil' ? this.sorgu(`${ad} geçmişi silinsin mi?`, `${d.surus} sürüşün ölçümü silinir, geri alınamaz.`, 'Geçmişi sil', () => this.emir('sil', { no: d.no }))
        : el('div', { class: 'kf-iki' }, this.dugme('yeni', 'Yeni pil taktım', () => this.emir('yeni'), 'ikinci', !d.surus && !d.kapasite), d.surus > 0 && this.sorDugme('pilsil', `${ad} geçmişini sil`, 'duz')),
      el('p', { class: 'kf-gri' }, 'Araç hangi pilin takılı olduğunu bilemez. Pil değiştirince buradan seç ya da etiketini okut.'), el('a', { class: 'kf-duz', href: '/saglik#pil', style: 'display:inline-flex;align-items:center;min-height:44px;text-decoration:underline;text-underline-offset:.2em' }, 'Pil etiketleri')];
  }

  /* ---- Titreşim ---- */
  titresimCiz(d) {
    const u = d.uyari, [baslik, yazi] = u ? DONEN[u.ad] : IZ[d.durum], kalan = d.gerek - d.surus, teker = d.satir.filter((x) => x.ad === 'teker'), kat = (k) => `${tr(k, k < 10 ? 1 : 0)} kat`;
    const deger = (x) => (x.sonuc === 'artti' ? kat(x.kat) : x.sonuc === 'normal' ? 'Normal' : x.sonuc ? 'Belirsiz' : !x.temel ? 'İz yok' : 'Ölçülmedi');
    return [d.kayit === 'bozuk' && el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, 'Titreşim izi okunamadı'), el('p', {}, 'Dosya bozulmuş, iz baştan öğreniliyor. Eski dosya araçta duruyor.')), d.yazHata && el('p', { role: 'alert' }, 'Titreşim izi diske yazılamıyor. Aracın hafıza kartını kontrol et.'),
      el('div', u ? { class: 'kf-uyari', role: 'alert' } : {}, el('h2', {}, baslik), el('p', {}, yazi),
        u && el('p', { class: 'kf-gri' }, `${u.hiz}–${u.hiz + 1} m/sn hızda, sağlam izin yaklaşık ${tr(u.kat, u.kat < 10 ? 1 : 0)} katı. Ölçüm neyin bozuk olduğunu bilmez.`)),
      d.durum === 'ogreniyor' && el('p', { class: 'kf-gri' }, kalan > 0 ? `${kalan} sürüş daha gerekiyor.` : 'Aynı hızda biraz daha düz sür, ölçüm yetmedi.'),
      u && this.dugme('kontrol', 'Kontrol ettim', () => this.emir('kontrol'), 'ana'),
      d.durum !== 'olculmez' && [el('h2', {}, 'Hıza göre'), teker.length ? el('ul', {}, teker.map((x) => el('li', {}, el('span', {}, `${x.hiz}–${x.hiz + 1} m/sn`), el('span', { class: 'kf-sayi' }, deger(x))))) : el('p', { class: 'kf-gri' }, 'Düz ve sabit hızla sürünce ölçümler burada görünür.'),
        el('p', { class: 'kf-gri' }, 'Bu sürüşün sağlam izle karşılaştırması. Zemin çok bozuksa belirsiz kalır.'),
        d.gecmis.length > 0 && [el('h2', {}, 'Sürüşler'), el('ul', { class: 'kf-liste' }, d.gecmis.map((x) => el('li', {}, el('span', {}, zaman(x.saat), x.uyari && el('small', {}, 'Uyarı verdi')), el('span', { class: 'kf-sayi' }, x.uyari ? kat(x.kat) : 'Normal'))))],
        this.sor === 'yeniiz' ? this.sorgu('Titreşim izi baştan öğrenilsin mi?', 'Eski iz silinir, geri alınamaz. Yeni iz tamamlanana kadar uyarı çalışmaz.', 'Baştan öğren', () => this.emir('yeni')) : d.surus > 0 && this.sorDugme('yeniiz', 'Teker ya da lastik değiştirdim', 'duz')]];
  }

  /* ---- Kayıtlar ---- */
  /* ---- Rüya sonucu: dosya yalnız burada okunur, araca gitmez ---- */
  ruyaSec() {
    const g = el('input', { type: 'file', accept: '.json,application/json' });
    g.addEventListener('change', async () => {
      const f = g.files[0]; if (!f) return; this.hata = null;
      try { if (f.size > ruya.EN_BUYUK) throw new Error('Bu dosya rüya sonucu değil. Bilgisayarda oluşan ruya.json dosyasını seç.'); this.ruya = ruya.oku(await f.text()); this.govde.scrollTop = 0; } catch (e) { this.hata = e.message; }
      this.ciz(); this.govde.querySelector(this.ruya ? 'h2' : '[data-o="ruya"]')?.focus();
    });
    g.click();
  }
  ruyaCiz(d) {
    const o = ruya.ozet(d), s = el('div', {}); s.innerHTML = ruya.sekil(d);
    return [el('h2', { tabindex: '-1' }, o.baslik), el('p', {}, o.alt), s, el('div', { class: 'kf-aciklama' }, el('span', {}, 'Önerilen çizgi'), el('span', {}, 'Senin çizgin')),
      o.viraj.length > 0 && [el('h2', {}, 'Nerede ne değişiyor'), el('ul', {}, o.viraj.map(([no, yon, L, k]) => el('li', {}, el('span', {}, yon === 'sola' ? `${no}. viraj, sola` : `${no}. viraj, sağa`, L.map((c) => el('small', {}, c))), el('span', { class: 'kf-sayi' }, k))))],
      el('h2', {}, 'Bu bir tahmindir'), el('p', {}, `Hesap bilgisayardaki ikizde yapıldı, gerçek araçta denenmedi. Çizginin yeri ${Math.round(d.yer_m * 100)} cm kadar şaşabilir. Araca ayar yazılmadı.`), el('p', {}, 'Engeli ve pist kenarını bilmez, önce yavaş dene.'),
      o.uyari.map((u) => el('p', { class: 'kf-gri' }, u)), el('h2', {}, 'Sayılar'), el('ul', {}, o.sayi.map(([a, b]) => el('li', {}, el('span', {}, a), el('span', { class: 'kf-sayi' }, b)))),
      this.dugme('ruyaKapat', 'Kayıtlara dön', () => { this.ruya = null; this.ciz(); this.govde.querySelector('[data-o="ruya"]')?.focus(); }, 'ikinci')];
  }
  kayitCiz(d) {
    if (this.ruya) return this.ruyaCiz(this.ruya);
    const sil = d.kayitlar.filter((k) => !k.suruyor), H = HATA[d.hata];
    const satir = (k) => el('li', {}, el('span', {}, k.bozuk ? 'Okunamayan kayıt' : zaman(k.basla), el('small', {}, k.suruyor ? 'Şimdi kaydediliyor' : [!k.bozuk && sure(k.sn), k.yol != null && `${tr(k.yol, 0)} m`, k.hiz != null && `en çok ${tr(k.hiz * 3.6)} km/sa`, k.gor?.length && `önde ${k.gor.map((t) => (TUR_AD[t] || t).toLocaleLowerCase('tr')).join(', ')}`, boy(k.boy)].filter(Boolean).join(', '))),
      !k.suruyor && el('span', { class: 'kf-iki' }, !k.bozuk && el('a', { class: 'kf-duz', href: `/olcumler/kayit/${k.id}/indir`, download: `zifyr-${k.id}.csv`, 'data-o': `i${k.id}`, 'aria-label': `İndir: ${zaman(k.basla)}` }, 'İndir'), this.sorDugme(k.id, 'Sil', 'duz')));
    return [H && el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, H[0]), el('p', {}, H[1])),
      el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'acik', 'aria-checked': d.acik, disabled: !!this.mesgul, onclick: () => this.emir('ayar', { acik: !d.acik }) }, el('span', {}, 'Her sürüşü kaydet', el('small', {}, 'Hız, dönüş, ivme, gerilim, akım ve önde görülenin türü. Görüntü ve konum kaydedilmez.')), el('b', {}, d.acik ? 'Açık' : 'Kapalı')),
      !d.kayitlar.length ? el('div', { class: 'kf-bos' }, el('h2', {}, 'Henüz kayıt yok'), el('p', {}, d.acik ? 'Araç hareket edince kayıt kendiliğinden başlar, kapanınca biter.' : 'Kayıt kapalı. Açınca sonraki sürüşler burada görünür.'))
        : [el('ul', { class: 'kf-liste' }, d.kayitlar.map((k) => (this.sor === k.id ? el('li', { class: 'kf-soru' }, this.sorgu('Kayıt silinsin mi?', `${k.bozuk ? 'Okunamayan kayıt' : zaman(k.basla)} silinir, geri alınamaz.`, 'Kaydı sil', () => this.emir('sil', { id: k.id }))) : satir(k)))),
          el('p', { class: 'kf-gri' }, `${d.kayitlar.length} kayıt, ${boy(d.boy)}. Toplam ${boy(d.kota)} olunca en eskiler silinir. İndirilen dosya Excel ve Numbers’ta açılır.`),
          sil.length > 1 && (this.sor === 'hepsi' ? this.sorgu('Bütün kayıtlar silinsin mi?', `${sil.length} sürüş kaydı silinir, geri alınamaz.`, 'Hepsini sil', () => this.emir('sil', { hepsi: true })) : this.sorDugme('hepsi', 'Bütün kayıtları sil', 'duz'))],
      this.k.u.arka.g.oz.ruya_kipi && [el('h2', {}, 'Rüya kipi'), el('p', {}, 'İndirdiğin kaydı bilgisayardaki ikize ver: aynı pisti binlerce kez dener, zaman kazandıran çizgiyi bulur. Çıkan ruya.json dosyasını burada aç.'), this.dugme('ruya', 'Rüya sonucunu aç', () => this.ruyaSec(), 'ikinci')]];
  }
}
