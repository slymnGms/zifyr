/* Zifyr sürüş uygulaması, "Sürüş dinamiği" penceresi (surus-dinamigi.md): viraj sınırı, gazı bırakınca yavaşlama, enerji bütçesi,
   sürücüye göre denge, madalyalı slalom, yol sarsıntı haritası, metre başına enerji; öbür sayfalar surus-kontrol.js’te. Sürüş ayarı → Karakter altındaki satırdan açılır.
   Araçtaki kurallar pi/dinamik.py ve parçalarındadır: burası yalnız ister ve gösterir. Görünüm konfor.css'teki kf- ve dn- sınıflarıdır. */
import { el } from './surus-konfor.js';
import { KalkisKutu, SAYFALAR, sayfalar } from './surus-kontrol.js';
import { modAdi } from './surus-mod.js';
const AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo;
const tr = (n, k = 1) => (n == null ? '—' : n.toFixed(k).replace('.', ','));
const TARIH = new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const zaman = (s) => (s == null ? 'Tarih bilinmiyor' : TARIH.format(new Date(s * 1000)));
const KOPUK = 'Araca ulaşılamadı. Bağlantıyı kontrol et.';
const VIRAJ = { kapali: ['Kapalı', 'Gaz virajda kısılmaz'], sakin: ['Sakin', 'Virajı yavaş alır'], orta: ['Dengeli', 'Yavaş ve hızlı arası'], sert: ['Sert', 'Yalnız çok hızlı girersen kısar'] };
const BIRAK = { serbest: ['Serbest', 'Araç kendi hâlinde yuvarlanır'], orta: ['Yumuşak', 'Gazı bırakınca hafifçe yavaşlar'], tek: ['Tek pedal', 'Gazı bırakınca belirgin yavaşlar'] };
const HAK = { kapali: ['Kapalı', 'Güçlü gaz sınırsız'], az: ['Az', 'Tur başına 8 saniye'], orta: ['Normal', 'Tur başına 15 saniye'], cok: ['Çok', 'Tur başına 25 saniye'] };
const LASTIK = { yol: 'Asfalt', toprak: 'Toprak', drift: 'Drift' }, KARAKTER = { normal: 'Normal', eco: 'Eco', hali: 'Halı', kaygan: 'Kaygan' };
const MADALYA = { altin: 'Altın', gumus: 'Gümüş', bronz: 'Bronz' };
const SONUC = { ilk: 'Ölçüt koşusu tamam', altin: 'Altın madalya', gumus: 'Gümüş madalya', bronz: 'Bronz madalya', yok: 'Bu kez madalya yok' };
const kademe = (h, e) => (h >= e[1] ? 2 : h >= e[0] ? 1 : 0);
const koniYazi = (n) => (n ? `${n} koni, +${n * 2} sn` : 'Devrilen koni yok');
const dengeYazi = (x) => [x.tavan < 1 && `en çok %${Math.round(x.tavan * 100)}`, x.gecikme > 0 && `${x.gecikme} sn geç kalkış`].filter(Boolean).join(', ');

/* Sayfa → telemetri anahtarı, özellik, başlık, ne işe yaradığı, listede görünen şu anki değer */
const SAYFA = {
  viraj: ['viraj_siniri', 'Virajda hız sınırı', 'Çok hızlı girersen gazı önceden azaltır', (d) => VIRAJ[d.seviye][0]],
  birakma: ['gaz_birakma', 'Gazı bırakınca yavaşlama', 'Araç ne kadar çabuk yavaşlasın', (d) => BIRAK[d.seviye][0]],
  butce: ['enerji_butcesi', 'Enerji bütçesi', 'Oyun: tur başına sınırlı güçlü gaz', (d) => HAK[d.hak][0]],
  denge: ['surucu_dengesi', 'Sürücüye göre denge', 'Yarışta hızlı sürücüye düşük hız ya da geç kalkış', (d) => (d.kisiler?.some((k) => dengeYazi(k)) ? 'Açık' : 'Kapalı')],
  slalom: ['slalom', 'Madalyalı slalom', 'Koni parkurunda süre ve üç hedef', (d) => (d.en_iyi == null ? '' : `${tr(d.en_iyi, 2)} sn`)],
  sarsinti: ['sarsinti_haritasi', 'Yol sarsıntı haritası', 'Yolun hangi yeri bozuk', (d) => (d.surusler?.length ? `${d.surusler.length} sürüş` : '')],
  enerji: ['metre_enerji', 'Metre başına enerji', 'Tüketim ve kalan menzil', (d) => (d.wh_km == null ? '' : `${tr(d.wh_km)} Wh/km`)],
  ...SAYFALAR,
};
const BOLUM = { viraj: 0, birakma: 0, denge: 0 };      // 0 sürüş, 1 oyun ve ölçüm (yazılmayan), 2 ileri ayarlar

async function iste(yol = '', govde) {
  const dur = new AbortController(), z = setTimeout(() => dur.abort(), 6000);
  let r;
  try { r = await fetch(`/dinamik${yol}`, { signal: dur.signal, ...(govde ? { method: 'POST', headers: { 'X-Zifyr': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : {}) }); }
  catch { throw new Error(KOPUK); } finally { clearTimeout(z); }
  if (!r.ok) throw new Error(r.status === 401 ? 'Bu telefon araca bağlı değil. Sayfayı yenile.' : r.status < 500 ? await r.text() : 'Araç yanıt veremedi. Biraz sonra yeniden dene.');
  return r.json();
}

export class Dinamik {
  constructor(u) { this.u = u; this.k = null; this.gizli = false; }
  istek(yol, govde = {}) { return iste(yol, govde); }
  oku(k) { if (!DEMO && k?.kalkis) (this.kutu ||= new KalkisKutu(this)).goster(k.kalkis, ['surus', 'kamera'].includes(this.u.state.ekran) && !this.sayfa?.d.open); if (k?.slalom && k.slalom.durum !== this.k?.slalom?.durum) { this.gizli = false; this.bas = Date.now(); } if (k?.slalom?.durum === 'bitti' && Date.now() - this.bas > 15000) this.gizli = true; this.k = k; }
  /* Sürüş ayarındaki satır */
  deger() {
    const oz = this.u.arka.g.oz, k = this.k, v = !DEMO && Object.values(SAYFA).some(([o]) => oz[o]);
    const acik = k && [k.viraj?.seviye && k.viraj.seviye !== 'kapali' && 'viraj sınırı', k.birakma?.seviye && k.birakma.seviye !== 'serbest' && 'gazı bırakınca yavaşlama', k.butce?.sn > 0 && 'enerji bütçesi', k.savrulma?.guc > 0 && 'savrulma düzeltmesi', k.kendi?.ad].filter(Boolean);
    return { v, not: acik?.length ? `Açık: ${acik.join(', ')}` : 'Viraj sınırı, yavaşlama, slalom, yol haritası', tap: () => this.ac() };
  }
  async emir(yol, govde = {}) { try { const d = await iste(yol, govde); if (d.hata) this.u.soyle(d.hata, 3200); return d; } catch (e) { this.u.soyle(e.message, 3200); return null; } }
  /* Sürüş ekranındaki şerit. Ölçümler şeridi varsa o görünür */
  serit() {
    const k = this.k; if (DEMO || !k) return null;
    const s = k.slalom, d = k.denge, b = k.butce, koni = () => this.emir('/slalom/koni', { ek: 1 });
    if (s?.durum === 'hazir') return { v: true, yazi: 'Başlangıç işaretine sür', alt: s.hedef ? `Altın için ${tr(s.hedef.altin, 2)} sn` : 'İlk koşu ölçüt olur', dugme: 'Vazgeç', tap: () => this.emir('/slalom/bitir') };
    if (s?.durum === 'kosu') return { v: true, yazi: `${tr(s.sure)} sn`, alt: koniYazi(s.koni), dugme: 'Koni devrildi', tap: koni };
    if (s && !this.gizli && s.durum === 'bitti') return { v: true, yazi: `${tr(s.toplam, 2)} sn, ${SONUC[s.madalya].toLocaleLowerCase('tr')}`, alt: koniYazi(s.koni), dugme: 'Sonuç', tap: () => { this.gizli = true; this.ac('slalom'); } };
    if (s && !this.gizli && s.durum === 'gecersiz') return { v: true, yazi: 'Koşu sayılmadı', alt: s.neden, dugme: 'Kapat', tap: () => { this.gizli = true; this.emir('/slalom/bitir'); } };
    if (d?.yaris && d.bekle > 0) return { v: true, yazi: `Kalkışa ${tr(d.bekle)} sn`, alt: `${d.ad}: ${dengeYazi(d)}` };
    if (b?.sn && b.bitti) return { v: true, yazi: 'Güçlü gaz hakkı bitti', alt: 'Yumuşak sür ya da yavaşla, dolsun' };
    if (d?.yaris && dengeYazi(d)) return { v: true, yazi: `${d.ad}: ${dengeYazi(d)}`, alt: b?.sn ? `Güçlü gaz hakkı %${Math.round(b.oran * 100)}` : 'Yarış bitene kadar değişmez' };
    const q = k.kaymapuani, g = k.gcember?.gorev, r = k.kalkis;
    if (r?.durum === 'kosu') return { v: true, yazi: 'Kalkış', alt: 'Gazı bırakma, araç kendisi açıyor' };
    if (r?.yeni && r.durum === 'bitti' && r.sonuc) return { v: true, yazi: `${tr(r.sonuc.sn, 2)} sn`, alt: r.sonuc.kaydi ? 'Teker kaydı, en iyi sayılmaz' : r.sonuc.sn <= r.eniyi ? 'En iyi kalkışın, 0–10 km/sa' : '0–10 km/sa', dugme: 'Yeniden', tap: () => this.ac('kalkis') };
    if (r?.yeni && r.durum === 'iptal') return { v: true, yazi: 'Kalkış iptal', alt: r.neden };
    if (q?.zincir > 0) return { v: true, yazi: `${q.zincir} × ${q.kat}`, alt: `Kayma açısı ${q.aci}°` };
    if (g) return { v: true, yazi: g.durum === 'tamam' ? 'Yumuşak sürdün' : g.durum === 'yumusat' ? 'Daha yumuşak sür' : 'Yumuşak sür', alt: `${g.yol} / ${g.gerek} metre, ${k.gcember.puan} puan` };
    if (b?.sn) return { v: true, yazi: `Güçlü gaz hakkı %${Math.round(b.oran * 100)}`, alt: 'Oyun hakkı, pil değil' };
    return null;
  }
  ac(sayfa) { this.u.birak(); (this.sayfa ||= new Pencere(this)).ac(sayfa); }
}

class Pencere {
  constructor(k) {
    this.k = k; this.v = null; this.y = ''; this.sor = null; this.secili = 0;
    document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }));
    this.ad = el('h1', { id: 'dn-ad', tabindex: '-1' }); this.geri = el('button', { type: 'button', class: 'dn-geri', 'aria-label': 'Listeye dön', onclick: () => this.git(null) }); this.geri.innerHTML = '<svg aria-hidden="true" width="12" height="20" viewBox="0 0 12 20" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 2L2 10L10 18"/></svg>';
    this.govde = el('div', { class: 'kf-govde' });
    this.d = el('dialog', { class: 'kf dn', 'data-baglam': 'dinamik', 'aria-labelledby': 'dn-ad', onclose: () => { clearInterval(this.z); this.sor = null; } },
      el('header', {}, el('div', { class: 'dn-bas' }, this.geri, this.ad), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')), this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, select')) return; e.stopPropagation(); });     // boşluk yine STOP
    this.d.addEventListener('cancel', (e) => { if (this.sekme) { e.preventDefault(); this.git(null); } });                                          // Esc önce listeye döner
    document.body.append(this.d);
  }
  ac(sayfa = null) { if (!this.d.open) this.d.showModal(); clearInterval(this.z); this.z = setInterval(() => { if (!document.hidden && !this.mesgul) this.al(); }, 1500); this.git(sayfa); this.al(); }
  git(id) {
    const once = this.sekme; this.sekme = id; this.hata = this.sor = this.duz = null; this.bos = false; this.geri.hidden = !id; this.ad.textContent = id ? SAYFA[id][1] : 'Sürüş dinamiği'; this.ciz(); this.govde.scrollTop = 0;
    if (once !== undefined && once !== id) (id ? this.ad : this.govde.querySelector(`[data-o="${once}"]`))?.focus();
  }
  async al() { if (this.alinan) return; this.alinan = true; try { const d = await iste(); if (!this.mesgul) this.koy(d); } catch (e) { if (this.kopuk !== e.message) { this.kopuk = e.message; this.ciz(); } } finally { this.alinan = false; } }
  koy(d, zorla) { const y = JSON.stringify(this.sekme ? d[this.sekme] : d), degisti = zorla || y !== this.y || this.kopuk; this.kopuk = null; this.v = d; this.y = y; if (degisti && (zorla || (!this.duz && document.activeElement?.tagName !== 'SELECT'))) this.ciz(); }
  async emir(ne, govde = {}, sayfa = this.sekme) {
    if (this.mesgul) return null; this.mesgul = true; this.hata = null; this.ciz();
    try { const d = await iste(`/${sayfa}/${ne}`, govde); this.mesgul = false; this.sor = null; this.hata = d.hata; this.koy(d, true); return d; }
    catch (e) { this.mesgul = false; this.hata = e.message; this.ciz(); return null; }
  }
  ciz() {
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, y = this.govde.scrollTop, d = this.sekme ? this.v?.[this.sekme] : this.v;
    const ic = !this.v ? this.bekle() : [this.hata && el('p', { role: 'alert' }, this.hata), this.kopuk && el('p', { role: 'alert' }, this.kopuk, ' Son okunan değerler görünüyor.'),
      !this.sekme ? this.liste(d) : !d || d.bozuk ? el('div', { class: 'kf-bos', role: 'alert' }, el('h2', {}, 'Bu özellik kapandı'), el('p', {}, 'Araçta bir hata oldu. Sürüş bundan etkilenmez, aracı yeniden başlatınca yeniden dener.')) : this[this.sekme](d)];
    this.govde.replaceChildren(...[ic].flat(4).filter(Boolean)); this.govde.scrollTop = y;
    if (o) (this.govde.querySelector(`[data-o="${o}"]`) || this.ad).focus({ preventScroll: true });
  }
  bekle() {
    return this.kopuk ? el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, this.kopuk), el('button', { type: 'button', class: 'kf-ana', 'data-o': 'yeniden', onclick: () => { this.kopuk = null; this.ciz(); this.al(); } }, 'Yeniden dene'))
      : el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, 'Araçtan okunuyor'));
  }
  dugme(o, yazi, f, tur = 'duz', kapali = false) { return el('button', { type: 'button', class: `kf-${tur}`, 'data-o': o, disabled: kapali || !!this.mesgul, onclick: f }, yazi); }
  sorgu(baslik, yazi, evet, f) { return el('div', { class: 'kf-uyari', role: 'group', 'aria-label': baslik }, el('h2', {}, baslik), el('p', {}, yazi), el('div', { class: 'kf-iki' }, this.dugme('evet', evet, f, 'ikinci'), this.dugme('hayir', 'Vazgeç', () => { this.sor = null; this.ciz(); }, 'ikinci'))); }
  /* Silinenler geri alınabilir: soru yerine geri al */
  sil(d, var_, yazi, silindi) { return d.geri ? el('p', { role: 'status', class: 'kf-geri' }, silindi, this.dugme('sil', 'Geri al', () => this.emir('geri'))) : var_ && this.dugme('sil', yazi, () => this.emir('sil')); }
  secim(ad, T, simdi, alan, kapali = () => false) {
    return el('div', { role: 'radiogroup', 'aria-label': ad, class: 'dn-secim' }, Object.entries(T).map(([id, [a, alt]]) => el('button', { type: 'button', role: 'radio', class: 'kf-satir', 'data-o': id, 'aria-checked': id === simdi, disabled: !!this.mesgul || kapali(id), onclick: () => id !== simdi && this.emir('ayar', { [alan]: id }) },
      el('span', {}, a, el('small', {}, alt)), el('b', {}, id === simdi ? 'Seçili' : ''))));
  }

  liste(v) {
    const oz = this.k.u.arka.g.oz;
    const satir = ([id, [, ad, ne, deger]]) => el('button', { type: 'button', class: 'kf-satir', 'data-o': id, onclick: () => this.git(id) }, el('span', {}, ad, el('small', {}, ne)), el('b', { class: 'kf-sayi' }, v[id].bozuk ? 'Kapandı' : deger(v[id])));
    const L = [[], [], []]; for (const x of Object.entries(SAYFA)) if (oz[x[1][0]] && v[x[0]]) L[x[1][4] ?? BOLUM[x[0]] ?? 1].push(x);
    const ileri = L[2].length > 0 && el('details', { class: 'dn-ileri', open: !!this.ileri, ontoggle: (e) => { this.ileri = e.target.open; } }, el('summary', { 'data-o': 'ileri' }, 'İleri ayarlar'), L[2].map(satir));
    return [L[0].map(satir), L[1].length > 0 && el('h2', {}, 'Oyun ve ölçüm'), L[1].map(satir), ileri];
  }

  viraj(d) {
    return [el('p', {}, 'Direksiyonu çok kırdığında araç gazı kendisi azaltır. Fren yapmaz, direksiyona dokunmaz ve yolu görmez.'), this.secim('Virajda hız sınırı', VIRAJ, d.seviye, 'seviye'),
      d.konuk ? el('p', { class: 'kf-not' }, 'Şu an çocuk ya da misafir sürüyor, en çok Sakin geçerli.') : el('p', { class: 'kf-gri' }, 'Çocuk ve misafir sürerken bu ayar kapalı olsa da Sakin geçerlidir.'),
      d.zeminden && el('p', { class: 'kf-not' }, `Ölçülen zemin tutuşu düşük, sınır ${tr(d.sinir)} m/sn² oldu.`),
      el('p', { class: 'kf-gri' }, 'Sınırlar hesapla seçildi, gerçek lastikle ölçülmedi. İlk denemeyi boş ve geniş alanda yap.')];
  }
  birakma(d) {
    return [d.engel && el('div', { class: 'kf-uyari' }, el('h2', {}, 'Önce freni ölç'), el('p', {}, 'Bu aracın fren gücü ölçülmedi. Ölçmeden açılırsa araç ne kadar sert yavaşlayacağını bilemez.'), this.dugme('olc', 'Zemin ölçümünü aç', () => { this.d.close(); this.k.u.olcumler.ac('zemin'); }, 'ikinci')),
      this.secim('Gazı bırakınca yavaşlama', BIRAK, d.seviye, 'seviye', (id) => !!d.engel && id !== 'serbest'),
      el('p', {}, 'Araç çok yavaşlayınca fren biter, son birkaç santimetreyi kendi yuvarlanır. Geri vitese geçmez ve yokuşta aracı tutmaz.'),
      el('p', { class: 'kf-gri' }, 'Hız ölçülemediğinde ve geri giderken çalışmaz. Acil durumda yine STOP’a bas.')];
  }
  butce(d) {
    return [d.sn > 0 && el('div', { class: 'dn-hak' }, el('p', { class: 'kf-deger' }, el('b', {}, `%${Math.round(d.oran * 100)}`), el('small', {}, d.bitti ? 'Güçlü gaz hakkı bitti, hız bir kademe düşük' : 'Kalan güçlü gaz hakkı')), el('div', { class: 'dn-cubuk', 'aria-hidden': 'true' }, el('span', { style: `transform:scaleX(${d.oran})` }))),
      this.secim('Enerji bütçesi', HAK, d.hak, 'hak'),
      el('p', {}, 'Bir alt hız modunun sınırını aşan gaz haktan yer. Yumuşak sürüş ve yavaşlama doldurur. Hak bitince en yüksek hız bir kademe iner.'),
      el('p', { class: 'kf-gri' }, 'Bu bir oyun hakkıdır, gerçek pille ilgisi yoktur. Hak, tur sayacı açıksa her turda yenilenir.')];
  }
  denge(d) {
    if (!d.kisiler.length) return el('div', { class: 'kf-bos' }, el('h2', {}, 'Sürücü profili yok'), el('p', {}, 'Denge sürücüye göre ayarlanır. Önce her sürücü için bir profil ekle.'), this.dugme('ekle', 'Profillere git', () => { this.d.close(); this.k.u.setState({ aSek: 0 }); }, 'ana'));
    const sec = (k, alan, ad, D) => el('label', {}, el('small', {}, ad), el('select', { 'data-o': `${k.id}${alan}`, disabled: d.yaris || !!this.mesgul, onchange: (e) => this.emir('ayar', { kim: k.id, tavan: k.tavan, gecikme: k.gecikme, [alan]: Number(e.target.value) }) }, D.map(([x, yazi]) => el('option', { value: String(x), selected: x === k[alan] }, yazi))));
    return [d.yaris && el('p', { class: 'kf-not', role: 'status' }, 'Yarış sürüyor, bitene kadar değişmez.', d.ad && dengeYazi(d) && el('small', {}, `${d.ad}: ${dengeYazi(d)}`)),
      el('p', {}, 'Hızlı sürücünün en yüksek hızını düşür ya da onu geç başlat. Yalnız tur sayacı ya da kalkış ışığı açıkken geçerlidir ve sürüş ekranında yazar.'),
      el('ul', { class: 'dn-kisi' }, d.kisiler.map((k) => el('li', {}, el('b', { translate: 'no' }, k.ad), el('div', { class: 'kf-iki' }, sec(k, 'tavan', 'En yüksek hız', [1, 0.9, 0.8, 0.7, 0.6, 0.5].map((x) => [x, x === 1 ? 'Kısma yok' : `%${Math.round(x * 100)}`])), sec(k, 'gecikme', 'Kalkış', [0, 1, 2, 3, 5].map((x) => [x, x ? `${x} sn geç` : 'Zamanında'])))))),
      el('p', { class: 'kf-gri' }, 'Sürücüyü yarıştan önce Profiller’den seç. Zifyr Yarış’ta dengeyi yarışı kuran kişi lobide verir.')];
  }
  slalom(d) {
    const U = this.k.u, surus = () => { this.d.close(); if (!['surus', 'kamera'].includes(U.state.ekran)) U.git('surus'); }, basla = async () => { const r = await this.emir('basla'); if (r && !r.hata) surus(); };
    if (d.durum === 'hazir' || d.durum === 'kosu') return [el('h2', {}, d.durum === 'hazir' ? 'Başlangıç işaretine sür' : `Koşu sürüyor, ${tr(d.sure)} sn`), el('p', { role: 'status' }, koniYazi(d.koni)), this.dugme('don', 'Sürüşe dön', surus, 'ana'), this.dugme('bitir', 'Koşudan vazgeç', () => this.emir('bitir'), 'ikinci')];
    const bitti = d.durum === 'bitti', [a, b] = d.levha || [10, 13], en = d.en_iyi, H = bitti && d.hedef ? d.hedef : en != null && { altin: en, gumus: en * 1.05, bronz: en * 1.12 };
    return [bitti && el('div', { role: 'status', class: `dn-sonuc ${d.madalya}` }, el('p', { class: 'kf-deger' }, el('b', {}, tr(d.toplam, 2)), ' sn', el('small', {}, `${SONUC[d.madalya]}. ${koniYazi(d.koni)}.`)),
        el('div', { class: 'kf-iki' }, this.dugme('arti', 'Koni ekle, +2 sn', () => this.emir('koni', { ek: 1 }), 'ikinci'), this.dugme('eksi', 'Koni çıkar', () => this.emir('koni', { ek: -1 }), 'ikinci', !d.koni))),
      d.durum === 'gecersiz' && el('div', { class: 'kf-uyari', role: 'alert' }, el('h2', {}, 'Koşu sayılmadı'), el('p', {}, `${d.neden}. Yeniden başlatabilirsin.`)),
      H ? [el('h2', {}, bitti && d.hedef ? 'Bu koşunun hedefleri' : 'Sıradaki hedefler'), el('ul', {}, Object.entries(MADALYA).map(([k, ad]) => el('li', {}, el('span', {}, ad), el('span', { class: 'kf-sayi' }, `${tr(H[k], 2)} sn`)))), el('p', { class: 'kf-gri' }, 'Hedefler kendi en iyi süreden hesaplanır. Altın için ona yetişmen gerekir.')]
        : el('p', {}, 'Konileri diz ve bir kez sür. İlk koşu ölçüt olur, üç hedef ondan çıkar.'),
      el('p', {}, `${a} numaralı işareti ilk koninin önüne, ${b} numaralı işareti son koninin arkasına koy. Araç konileri görmez: devrilen her koni için düğmeye bas, 2 saniye eklenir.`),
      d.engel && el('p', { class: 'kf-not' }, d.engel), this.dugme('basla', bitti || d.gecmis.length ? 'Yeniden koş' : 'Koşuyu başlat', basla, 'ana', !!d.engel),
      d.gecmis.length > 0 && [el('h2', {}, 'Koşular'), el('ul', { class: 'kf-liste' }, d.gecmis.map((x) => el('li', {}, el('span', {}, zaman(x.saat), x.koni > 0 && el('small', {}, koniYazi(x.koni))), el('span', { class: 'kf-sayi' }, `${tr(x.toplam, 2)} sn`))))],
      this.sil(d, d.gecmis.length > 0, 'Parkur değişti, süreleri sil', 'Süreler silindi')];
  }
  sarsinti(d) {
    if (!d.olculur) return el('div', { class: 'kf-bos' }, el('h2', {}, 'Bu araçta ölçülemiyor'), el('p', {}, 'Hareket sensörü titreşimi görecek hızda okunmuyor.'));
    if (!d.surusler.length) return [el('div', { class: 'kf-bos' }, el('h2', {}, 'Henüz harita yok'), el('p', {}, 'Yürüyüş hızının üstünde biraz sür, geçtiğin yol burada görünür.')), this.sil(d, false, '', 'Haritalar silindi')];
    this.secili = Math.min(this.secili, d.surusler.length - 1);
    const s = d.surusler[this.secili], n = s.n, E = d.esik, say = [0, 0, 0]; for (const q of n) say[kademe(q[2], E)]++;
    const kotu = say[2], pay = (x) => `%${Math.round((100 * x) / n.length)}`;
    return [d.surusler.length > 1 && el('label', { class: 'dn-surus' }, el('small', {}, 'Sürüş'), el('select', { 'data-o': 'surus', onchange: (e) => { this.secili = Number(e.target.value); this.ciz(); } }, d.surusler.map((x, i) => el('option', { value: String(i), selected: i === this.secili }, x.simdi ? 'Şimdiki sürüş' : zaman(x.saat))))),
      this.harita(n, E, kotu), el('ul', { class: 'dn-acik' }, [['Düzgün', 0], ['Pürüzlü', 1], ['Bozuk', 2]].map(([ad, i]) => el('li', {}, el('span', {}, el('i', { class: `dn-n${i}`, 'aria-hidden': 'true' }), ad), el('span', { class: 'kf-sayi' }, pay(say[i]))))),
      s.eksik && el('p', { class: 'kf-not' }, 'Hız ölçümü kesildi, harita orada durdu.'),
      el('p', {}, `${tr(s.yol, 0)} metre yol. Harita aracı açtığın yerden, burnun baktığı yön sağa gelecek biçimde başlar.`),
      el('p', { class: 'kf-gri' }, 'Pürüz tahmindir, yer ise tekerden hesaplanır: yol uzadıkça birkaç metre kayabilir.'), this.sil(d, true, 'Bütün haritaları sil', 'Haritalar silindi')];
  }
  harita(n, E, kotu) {
    const X = n.map((q) => q[0]), Y = n.map((q) => -q[1]), x0 = Math.min(0, ...X), y0 = Math.min(0, ...Y), en = Math.max(4, Math.max(0, ...X) - x0), boy = Math.max(2, Math.max(0, ...Y) - y0), b = Math.max(en, boy * 1.2) / 46;      // b: nokta boyu
    const NS = 'http://www.w3.org/2000/svg', e = (ad, oz) => { const k = document.createElementNS(NS, ad); for (const [a, v] of Object.entries(oz)) k.setAttribute(a, v); return k; };
    const g = e('svg', { viewBox: `${x0 - 3 * b} ${y0 - 3 * b} ${en + 6 * b} ${boy + 6 * b}`, class: 'dn-harita', role: 'img', 'aria-label': kotu ? `Yol haritası, ${kotu} bozuk nokta` : 'Yol haritası, bozuk nokta yok' });
    let yol = ''; n.forEach((q, i) => { yol += `${i && Math.hypot(q[0] - n[i - 1][0], q[1] - n[i - 1][1]) < 3 ? 'L' : 'M'}${q[0]} ${-q[1]}`; });
    g.append(e('path', { d: yol, class: 'dn-yol', 'stroke-width': b * 0.5 }));
    for (const k of [0, 1, 2]) for (const q of n) if (kademe(q[2], E) === k) g.append(e('circle', { cx: q[0], cy: -q[1], r: b * [0.35, 0.65, 0.95][k], class: `dn-n${k}`, 'stroke-width': b * 0.3 }));
    g.append(e('path', { d: `M${-b} ${-b}L${b} 0L${-b} ${b}Z`, class: 'dn-bas-yer' })); return g;
  }
  enerji(d) {
    if (!d.pil) return el('div', { class: 'kf-bos' }, el('h2', {}, 'Bu araçta ölçülemiyor'), el('p', {}, 'Pil akımını ölçen parça takılı değil.'));
    const tam = d.satir.filter((s) => s.wh_km != null), en = Math.max(...tam.map((s) => s.wh_km), 1), kalan = Math.max(0, d.gerek - d.yol);
    return [d.wh_km != null ? el('p', { class: 'kf-deger' }, el('b', {}, tr(d.wh_km)), ' Wh/km', el('small', {}, d.menzil != null ? `Kalan pille yaklaşık ${tr(d.menzil / 1000)} km. Tahmindir.` : 'Kalan menzil için pil ölçümü bekleniyor.'))
        : el('div', {}, el('h2', {}, 'Bu ayarla yeterli yol yok'), el('p', {}, `Sonuç için ${kalan} metre daha sür. Ölçüm kendiliğinden yapılır.`)),
      el('div', { class: 'kf-sec', role: 'group', 'aria-label': 'Takılı lastik' }, d.lastikler.map((l) => el('button', { type: 'button', 'data-o': l, 'aria-pressed': l === d.lastik, disabled: !!this.mesgul, onclick: () => l !== d.lastik && this.emir('lastik', { lastik: l }) }, LASTIK[l]))),
      el('p', { class: 'kf-gri' }, 'Araç hangi lastiğin takılı olduğunu bilemez. Değiştirince buradan seç.'),
      d.satir.length > 0 && [el('h2', {}, 'Karşılaştırma'), el('ul', { class: 'dn-enerji' }, d.satir.map((s) => el('li', {}, el('span', {}, `${modAdi(s.mod)}, ${KARAKTER[s.karakter] || s.karakter}, ${LASTIK[s.lastik] || s.lastik}`, el('small', {}, s.wh_km == null ? `${s.yol} m sürüldü, ${d.gerek} m gerekiyor` : `Motor ${tr(s.wh_km - s.elektronik)}, elektronik ${tr(s.elektronik)} Wh/km`)), el('span', { class: 'kf-sayi' }, s.wh_km == null ? '—' : tr(s.wh_km)),
        s.wh_km != null && el('div', { class: 'dn-pay', 'aria-hidden': 'true' }, el('span', { style: `width:${(100 * (s.wh_km - s.elektronik)) / en}%` }), el('span', { style: `width:${(100 * s.elektronik) / en}%` }))))),
        el('p', { class: 'kf-gri' }, 'Çubuğun sol bölümü motor, sağ bölümü elektronik. Elektroniğin payı araç dururken ölçülür. 1 Wh/km, metre başına 1 mWh demektir.')],
      this.sil(d, d.satir.length > 0, 'Bütün tüketim ölçümlerini sil', 'Ölçümler silindi')];
  }
}
Object.assign(Pencere.prototype, sayfalar);
