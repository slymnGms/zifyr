/* Zifyr sürüş uygulaması, "Çekimler" penceresi (cekimler.md): az önceki an ve aracın kendi yaptığı videolar.
   Sürüş ekleri → Fotoğraf'taki satırdan açılır. Kareler, video ve disk pi/cekim.py'dedir: burası yalnız ister ve gösterir.
   Görünüm konfor.css'teki kf- sınıflarıdır; pencereye özel birkaç satır aşağıdadır. */
import { el } from './surus-konfor.js';
import { Goz, ALT_CSS } from './surus-alt.js';
import { Duzenle, MASKE_CSS } from './surus-maske.js';
const AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo;
const tr = (n, k = 1) => (n == null ? '—' : n.toFixed(k).replace('.', ','));
const TARIH = new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const zaman = (s) => (s == null ? 'Tarih bilinmiyor' : TARIH.format(new Date(s * 1000)));
const boy = (b) => (b < 1e6 ? `${Math.max(1, Math.round(b / 1e3))} KB` : `${tr(b / 1e6, b < 1e7 ? 1 : 0)} MB`);
const sure = (s) => (s < 60 ? `${Math.round(s)} sn` : `${Math.floor(s / 60)} dk ${Math.round(s % 60)} sn`);
const OZ = ['an_sakla', 'park_atlama', 'yol_video', 'isik_yazi', 'bahce', 'alt_bakis', 'akici_video', 'video_sabitleme', 'an_yakala', 'takip_cekimi', 'cekim_hareketi', 'hayvan_turu', 'gizlilik'], RENK = { kirmizi: ['Kırmızı', '#ff3b2f'], beyaz: ['Beyaz', '#fff1e0'], mavi: ['Mavi', '#4a7dff'], yesil: ['Yeşil', '#3ddc6e'], gokkusagi: ['Gökkuşağı', null] };
const TUR = { an: 'Az önceki an', park: 'Zaman atlama', yol: 'Yol videosu', klip: 'Yakalanan an', video: 'Sürüş videosu', vusb: 'Sürüş videosu' }, turAd = (x) => x.olay || TUR[x.tur];
const SORUN = { dolu: ['Diskte yer yok', 'Yeni çekim yapılamıyor. Birkaç çekimi indirip sil.'], disk: ['Çekim diske yazılamıyor', 'Aracın hafıza kartını kontrol et. Sürüş bundan etkilenmez.'] };
const CSS = `
.ck-liste{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 10px;margin-bottom:14px}
.ck-liste button{display:block;width:100%;text-align:left}
.ck-liste .ck-kapak{display:grid;place-items:center;aspect-ratio:4/3;margin-bottom:6px;padding:0 10px;box-sizing:border-box;overflow:hidden;background:var(--yuzey);font-size:14px;line-height:18px;text-align:center;color:var(--soluk)}
.ck-kapak img{width:calc(100% + 20px);height:100%;object-fit:cover}
.ck-liste b{display:block;font-size:16px;line-height:20px;font-weight:600}
.ck-git{display:flex;align-items:center;gap:12px;width:100%;min-height:62px;padding:8px 0;border-top:1px solid var(--cizgi);text-align:left;font-weight:600}
.ck-git>span{flex:1;min-width:0}.ck-git svg{flex:none}
.kf .ck-iz{display:block;width:100%;height:auto;margin:0 0 14px;background:#060708}
.ck-yan{display:grid;grid-template-columns:1fr 1fr;gap:4px;margin:0 0 14px}.ck-yan figure{margin:0;min-width:0}.ck-yan img,.ck-serit img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;background:var(--yuzey)}.ck-yan figcaption{padding-top:6px;font-size:15px;line-height:20px}
.ck-serit{display:flex;gap:8px;margin:0 0 14px;padding:4px 0 8px;overflow-x:auto;scrollbar-width:none}.ck-serit button{flex:0 0 96px;padding:0 0 8px;border-bottom:2px solid transparent;font-size:14px;line-height:18px}.ck-serit img{margin-bottom:4px}.ck-serit button[aria-pressed=true]{border-color:var(--vurgu,#ff3b2f)}
.ck-sar .kf-sec{flex-wrap:wrap}.ck-sar .kf-sec button{flex:1 1 28%}
.ck-kutu{display:block;font-weight:600}.ck-kutu input{display:block;box-sizing:border-box;width:100%;min-height:48px;margin:6px 0;padding:0 12px;border:1px solid var(--cizgi);background:var(--yuzey);color:inherit;font:inherit;font-size:18px}
.kf video.kf-buyuk{aspect-ratio:4/3;background:#060708}`;
const SATIR_ORAN = 1 / 3, UST = { saksi: 'bahce', duzenle: 'video' };
const GUN = new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'long' }), gunTarih = (g) => new Date(+g.slice(0, 4), g.slice(4, 6) - 1, +g.slice(6)), gun = (g) => GUN.format(gunTarih(g));
const ara = (a, b) => { const n = Math.round((gunTarih(b) - gunTarih(a)) / 864e5); return n < 14 ? `${n} gün` : `${Math.round(n / 7)} hafta`; };
const OK = () => { const d = document.createElement('div'); d.innerHTML = '<svg aria-hidden="true" width="8" height="14" viewBox="0 0 8 14" fill="none" stroke="#7d8590" stroke-width="1.7"><path d="M1 1L7 7L1 13"></path></svg>'; return d.firstChild; };

async function iste(yol, govde) {
  const dur = new AbortController(), z = setTimeout(() => dur.abort(), 8000);
  let r;
  try { r = await fetch(`/cekim/${yol}`, { signal: dur.signal, ...(govde ? { method: 'POST', headers: { 'X-Zifyr': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(govde) } : {}) }); }
  catch { throw new Error('Araca ulaşılamadı. Bağlantıyı kontrol et.'); } finally { clearTimeout(z); }
  if (!r.ok) throw new Error(r.status < 500 && r.status !== 401 ? await r.text() : r.status === 401 ? 'Bu telefon araca bağlı değil. Sayfayı yenile.' : 'Araç yanıt veremedi. Biraz sonra yeniden dene.');
  return r.json();
}

export class Cekimler {
  constructor(u) { this.u = u; this.k = null; }
  /* Telemetri */
  oku(k) {
    const n = k?.haber.no; if (k && this.no != null && n !== this.no && k.haber.yazi) { this.u.soyle(k.haber.yazi, 3200); this.sayfa?.al(); }
    if (k) this.no = n; this.k = k;
  }
  var_() { return !DEMO && !!this.k && !!OZ.some((x) => this.u.arka.g.oz[x]); }
  /* Sürüş ekranındaki şerit: süren çekim. Performans ölçümüyle aynı yer */
  serit() {
    const w = !DEMO && this.k?.yazi, son = (ne) => () => iste(ne, {}).catch((e) => this.u.soyle(e.message, 3200));
    if (w && w.durum !== 'kapali') return { v: true, dugme: 'Bitir', tap: son('yazi-bitir'), ...{
      hazir: { yazi: 'Işıkla yazı hazır', alt: 'Telefonda pozlamayı başlat, sonra düz ve yavaş git' },
      yaziyor: { yazi: w.hizli ? 'Yavaşla' : `Yazıyor, %${Math.round(w.oran * 100)}`, alt: w.hizli ? 'Bu hızda harfler dağılır' : 'Düz ve yavaş git' },
      bitti: { yazi: 'Yazı bitti', alt: 'Dur ve telefondaki pozlamayı bitir' } }[w.durum] };
    if (!DEMO && this.k?.alt?.acik) return { v: true, dugme: 'Yakından bak', tap: () => this.ac('alt'), yazi: 'Altı bakış açık', alt: 'Far yanıyor, araç yavaş gider' };
    const b = !DEMO && this.k?.bahce; if (b?.acik) return { v: true, dugme: 'Bitir', tap: son('bahce-bitir'), yazi: b.tarif || 'Bahçe günlüğü açık', alt: b.no ? b.ad || `${b.no - 30} numaralı saksı` : b.n ? `${b.n} fotoğraf çekildi, sıradaki işarete git` : 'Saksının önündeki işarete yaklaş' };
    const f = !DEMO && this.k?.akici; if (f?.acik && this.k.hareket?.durum !== 'gidiyor') return { v: true, yazi: `Sürüş videosu çekiliyor, ${DK(f.sure)}`, alt: f.atlanan > 30 ? `Bellek yavaş, ${f.atlanan} kare atlandı` : f.yer === 'usb' ? 'USB belleğe yazılıyor' : 'Araca yazılıyor', dugme: 'Bitir', tap: son('video-bitir') };
    const y = !DEMO && this.k?.yol; if (!y?.acik) return null;
    return { v: true, yazi: 'Yol videosu çekiliyor', alt: `${tr(y.m)} m, videoda ${tr(y.m / 3)} sn`, dugme: 'Bitir', tap: son('yol-bitir') };
  }
  ac(ne, id) { this.u.birak(); (this.sayfa ||= new Sayfa(this)).ac(ne, id); }
  /* Sürüş ekleri → Fotoğraf sayfasındaki satır */
  satir(kapat) { return this.var_() && el('button', { type: 'button', class: 'kf-satir', 'data-o': 'cekim', onclick: () => { kapat(); this.ac(); } }, el('span', {}, 'Çekimler', el('small', {}, 'Az önceki anı sakla, aracın yaptığı videolara bak')), OK()); }
}

const DK = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
class Sayfa {
  baslik = { park: 'Zaman atlama', yol: 'Yol videosu', yazi: 'Işıkla yazı', bahce: 'Bahçe günlüğü', saksi: 'Bahçe günlüğü', alt: 'Altı bakış', akici: 'Sürüş videosu', kendi: 'Kendiliğinden çekim', duzenle: 'Paylaşmaya hazırla' };
  kamera = 'on'; aralik = 5;
  constructor(k) {
    this.k = k; this.gorunum = 'ana'; this.v = null;
    document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }), el('style', {}, CSS + ALT_CSS + MASKE_CSS));
    this.govde = el('div', { class: 'kf-govde' }); this.ad = el('h1', { id: 'ck-ad', tabindex: '-1' });
    this.geri = el('button', { type: 'button', class: 'kf-duz', 'data-baglam': 'sayfa', onclick: () => this.git(UST[this.gorunum] || 'ana', this.id) }, 'Geri');
    this.d = el('dialog', { class: 'kf', 'aria-labelledby': 'ck-ad', onclose: () => { clearInterval(this.z); this.gozKapat(); this.dzKapat(); this.silinen = null; } },
      el('header', {}, this.ad, el('span', {}, this.stop = el('button', { type: 'button', class: 'ck-stop', hidden: true, 'aria-label': 'Motoru durdur', onclick: () => { this.k.u.durdur(); this.suruseDon(); } }, 'STOP'), this.geri, el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat'))), this.govde);
    this.d.addEventListener('cancel', (e) => { if (this.gorunum !== 'ana') { e.preventDefault(); this.git(UST[this.gorunum] || 'ana', this.id); } });      // Esc önce bir geri gider
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, video')) return; e.stopPropagation(); });     // boşluk yine STOP
    document.body.append(this.d);
  }
  dzKapat() { this.dz?.kapat(); this.dz = null; }
  ac(ne = 'ana', id) { if (!this.d.open) this.d.showModal(); clearInterval(this.z); this.z = setInterval(() => { if (!document.hidden && !this.mesgul) this.al(); }, 1500); this.git(ne, id); this.al(); }
  gozKapat() { if (this.goz) { this.goz.canli(false); this.goz = null; } }
  git(g, id) { if (g !== 'alt') this.gozKapat(); if (g !== 'duzenle') this.dzKapat(); this.gorunum = g; this.id = id; this.hata = null; this.geri.hidden = g === 'ana'; this.y = null; this.ciz(true); this.govde.scrollTop = 0; }
  async al() {
    if (this.alinan || !this.d.open) return; this.alinan = true;
    try { const d = await iste('liste'); if (!this.mesgul) this.koy(d); } catch (e) { if (this.kopuk !== e.message) { this.kopuk = e.message; this.ciz(); } } finally { this.alinan = false; }
  }
  koy(d) { this.kopuk = null; this.v = d; this.ciz(); }
  async emir(ne, govde = {}) {
    if (this.mesgul) return null; this.mesgul = true; this.hata = null; this.ciz(true);
    try { const d = await iste(ne, govde); this.mesgul = false; this.hata = d.hata; this.y = null; this.koy(d); return d; }
    catch (e) { this.mesgul = false; this.hata = e.message; this.ciz(true); return null; }
  }
  /* Oynayan video ve klavye odağı yenilemede kaybolmasın: yalnız değişen sayfa yeniden çizilir */
  ciz(zorla) {
    const d = this.v, x = d?.cekimler.find((c) => c.id === this.id);
    if (['video', 'duzenle'].includes(this.gorunum) && d && !x) { this.gorunum = 'ana'; this.geri.hidden = true; }
    const y = JSON.stringify([this.gorunum, ['video', 'duzenle'].includes(this.gorunum) ? x : this.gorunum === 'saksi' ? d?.bahceler : this.gorunum === 'alt' ? d?.alt : d && { ...d, haber: 0 }, this.hata, this.kopuk, this.silinen, this.mesgul]); if (!zorla && y === this.y) return; this.y = y;
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, kay = this.govde.scrollTop;
    this.stop.hidden = !(this.gorunum === 'alt' && d?.alt.acik);          // altı bakış sürüşün parçasıdır: pencere sürüş ekranındaki STOP'u örter
    this.ad.textContent = this.gorunum === 'video' && x ? turAd(x) : this.baslik?.[this.gorunum] || 'Çekimler';
    this.govde.replaceChildren(...[this.hata && el('p', { role: 'alert' }, this.hata), d && this.kopuk && el('p', { role: 'alert' }, this.kopuk, ' Son okunan değerler görünüyor.'), d ? (this.gorunum === 'video' ? this.videoCiz(x) : this.gorunum === 'duzenle' ? (this.dz ||= new Duzenle(x, ['video', 'vusb'].includes(x.tur))).kok : this[`${this.gorunum}Ciz`](d)) : this.bekle()].flat(3).filter(Boolean)); this.govde.scrollTop = kay;
    for (const s of this.govde.querySelectorAll('.ck-serit')) { const p = s.querySelector('[aria-pressed=true]'); if (p) s.scrollLeft = p.offsetLeft - s.offsetLeft - (s.clientWidth - p.clientWidth) / 2; }
    if (o) (this.govde.querySelector(`[data-o="${o}"]:not(:disabled)`) || this.govde.querySelector('[data-o="goz"]') || this.ad).focus?.();      // düğme gitti ya da sınıra geldi: altı bakışta odak görüntüde kalır
  }
  bekle() {
    return this.kopuk ? el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, this.kopuk), el('button', { type: 'button', class: 'kf-ana', 'data-o': 'yeniden', onclick: () => { this.kopuk = null; this.ciz(); this.al(); } }, 'Yeniden dene'))
      : el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, 'Araçtan okunuyor'));
  }
  dugme(o, yazi, f, tur = 'duz', kapali = false) { return el('button', { type: 'button', class: `kf-${tur}`, 'data-o': o, disabled: kapali || !!this.mesgul, onclick: f }, yazi); }
  secim(ad, liste, secili, f) { return el('div', { class: 'kf-sec', role: 'group', 'aria-label': ad }, liste.map(([v, yazi]) => el('button', { type: 'button', 'data-o': `${ad}${v}`, 'aria-pressed': v === secili, onclick: () => f(v) }, yazi))); }

  /* ---- Ana görünüm ---- */
  anaCiz(d) {
    const S = SORUN[d.sorun], a = d.an;
    return [S && el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, S[0]), el('p', {}, S[1])),
      !d.ffmpeg && el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, 'Video yapılamıyor'), el('p', {}, 'Araçta ffmpeg programı kurulu değil. Kareler saklanır, program kurulunca videoları araç kendisi yapar.')),
      this.oz('gizlilik') && el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'gizli', 'aria-checked': !this.gizli(), disabled: !!this.mesgul, onclick: () => this.gizle() }, el('span', {}, 'Kameralar', el('small', {}, this.gizli() ? 'Görüntü, kayıt ve fotoğraf yok. Araçta iki yanda mor ışık yanar.' : 'Kapatınca iki kamera da görmez, hiçbir şey kaydedilmez')), el('b', {}, this.gizli() ? 'Kapalı' : 'Açık')),
      a.var && !this.gizli() && [el('p', {}, `Güzel bir an mı oldu? Ön kameranın son ${a.sn} saniyesi video olur. Sürerken Sakla düğmesi de aynı işi yapar.`),
        this.secim('Süre', [[15, '15 saniye'], [30, '30 saniye']], a.sn, (sn) => sn !== a.sn && this.emir('an-sure', { sn })),
        this.dugme('an', 'Az önceki anı sakla', () => this.emir('an'), 'ana'),
        el('p', { class: 'kf-gri' }, 'Sen basana kadar görüntü aracın belleğinde döner, diske yazılmaz.')],
      el('div', {}, this.git_('akici', 'Sürüş videosu', d.akici.acik ? `Çekiliyor, ${DK(d.akici.sure)}` : 'Bastığın andan itibaren her şeyi akıcı kaydeder', this.oz('akici_video')),
        d.hareket && this.kendin('hareket', 'Çekim hareketi', 'Geri çekilme, yaklaşma ya da yay, araç giderken çeker', this.oz('cekim_hareketi')),
        d.hareket && this.kendin('hayvan', 'Evcil hayvan bakış turu', 'Yavaşça dolaşır, kıpırdayanı uzaktan fotoğraflar', this.oz('hayvan_turu')),
        this.git_('kendi', 'Kendiliğinden çekim', [d.yakala.acik && 'Atlama, hız ve tur anları', d.takip && 'Takip'].filter(Boolean).join(', ') || 'Kapalı', this.oz('an_yakala') || this.oz('takip_cekimi')),
        this.git_('park', 'Zaman atlama', d.park.acik ? `Çekiliyor, ${d.park.kare} kare` : 'Araç dururken aralıklı çeker, kısa video yapar', this.oz('park_atlama')),
        this.git_('yol', 'Yol videosu', d.yol.acik ? `Çekiliyor, ${tr(d.yol.m)} m` : 'Her 10 cm yolda bir kare, hızın değişse de akıcı', this.oz('yol_video')),
        this.git_('yazi', 'Işıkla yazı', d.yazi.durum !== 'kapali' ? 'Hazır, sürüş ekranından sürdür' : 'Karanlıkta geç, yan ışıklar fotoğrafta yazı bıraksın', this.oz('isik_yazi')),
        this.git_('bahce', 'Bahçe günlüğü', d.bahce.acik ? 'Açık, sürüş ekranından sürdür' : 'Aynı saksıyı haftalarca aynı yerden çek', this.oz('bahce')),
        this.git_('alt', 'Altı bakış', d.alt.acik ? 'Açık' : 'Araç ya da kanepe altında ne var, büyüt ve ölç', this.oz('alt_bakis'))),
      this.silinen && el('p', { role: 'status', class: 'kf-geri' }, 'Çekim silindi', this.dugme('geri', 'Geri al', () => { const s = this.silinen; this.silinen = null; this.emir(`${s}/geri`); })),
      el('h2', {}, 'Çekimlerin'), d.hazirlik ? this.bekle() : !d.cekimler.length ? el('p', { class: 'kf-gri' }, 'Henüz çekim yok. İlk video burada görünür.')
        : [el('div', { class: 'ck-liste' }, d.cekimler.map((x) => this.kart(x, d))), el('p', { class: 'kf-gri' }, `${d.cekimler.length} çekim, ${boy(d.boy)}. Toplam ${boy(d.kota)} olunca en eskiler silinir, “Silinmesin” dediklerin kalır.`)]];
  }
  oz(ad) { return this.k.u.arka.g.oz[ad]; }
  git_(id, ad, alt, var_) { return var_ && el('button', { type: 'button', class: 'ck-git', 'data-o': `git-${id}`, onclick: () => this.git(id) }, el('span', {}, ad, el('small', {}, alt)), OK()); }
  /* Gizlilik: durum telemetriden, istek /gizlilik ucuna */
  gizli() { return !!this.k.u.arka.son?.gizli; }
  async gizle() { const { gizle } = await import('./surus-gizli.js'); await gizle(!this.gizli()); this.ciz(true); this.al(); }
  kendin(id, ad, alt, var_) { return var_ && el('button', { type: 'button', class: 'ck-git', 'data-o': `git-${id}`, onclick: () => { this.d.close(); dispatchEvent(new CustomEvent('zifyr-hareket', { detail: id })); } }, el('span', {}, ad, el('small', {}, alt)), OK()); }
  suruseDon() { this.d.close(); const U = this.k.u; if (!['surus', 'kamera'].includes(U.state.ekran)) U.git('surus'); }

  /* ---- Sürüş videosu ---- */
  akiciCiz(d) {
    const f = d.akici;
    if (f.acik) return [el('p', { class: 'kf-deger', role: 'status' }, el('b', {}, DK(f.sure)), el('small', {}, `${f.kare} kare, ${f.yer === 'usb' ? 'USB belleğe yazılıyor' : 'araca yazılıyor'}`)), f.atlanan > 0 && el('p', {}, `Bellek yavaş kaldı, ${f.atlanan} kare atlandı. Sürüş bundan etkilenmez.`), this.dugme('don', 'Sürüşe dön', () => this.suruseDon(), 'ana'), this.dugme('bitir', 'Çekimi bitir', () => this.emir('video-bitir'), 'ikinci')];
    return [el('p', {}, 'Ön kameranın her karesi olduğu gibi yazılır, saniyede 30 kareye kadar. Hız ve g yazısını sonradan, paylaşırken eklersin.'),
      this.dugme('basla', 'Çekimi başlat', async () => { const r = await this.emir('video'); if (r && !r.hata) this.suruseDon(); }, 'ana', !!f.engel), f.engel && el('p', { role: 'status' }, f.engel),
      el('p', { class: 'kf-gri' }, f.usb ? 'Takılı USB belleğe yazılır. Belleği çekmeden önce Kayıtlar’dan “Güvenle çıkar”a dokun.' : 'USB bellek takılı değil, aracın hafıza kartına yazılır. Uzun çekim için ZIFYR adlı bir USB bellek tak.'),
      el('p', { class: 'kf-gri' }, 'Kayıt sürerken aracın önünde ortada kırmızı ışık yanar. En çok 20 dakika sürer.')];
  }
  /* ---- Kendiliğinden çekim ---- */
  kendiCiz(d) {
    const sat = (o, ad, alt, acik) => el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': o, 'aria-checked': !!acik, disabled: !!this.mesgul, onclick: () => this.emir(o, { acik: !acik }) }, el('span', {}, ad, el('small', {}, alt)), el('b', {}, acik ? 'Açık' : 'Kapalı'));
    return [this.oz('an_yakala') && sat('yakala', 'Güzel anları yakala', 'Atlayınca, hız rekoru kırınca ya da en iyi turda bir fotoğraf ve 8 saniyelik klip saklar. Sürüş özetinde görünür.', d.yakala.acik),
      this.oz('takip_cekimi') && sat('takip', 'Takip ederken çek', 'Beni takip et açılınca video başlar, takip bitince biter.', d.takip),
      el('p', { class: 'kf-gri' }, 'İkisi de aracı hareket ettirmez. Yakalanan her an ekranda yazar.')];
  }

  /* ---- Parkta zaman atlama ---- */
  parkCiz(d) {
    const p = d.park;
    if (p.acik) return [el('p', { class: 'kf-deger', role: 'status' }, el('b', {}, String(p.kare)), ' kare çekildi', el('small', {}, `${DK(p.sure)} geçti, videoda ${tr(p.kare / 24)} sn`)), this.dugme('bitir', 'Çekimi bitir', () => this.emir('park-bitir'), 'ana'), el('p', { class: 'kf-gri' }, 'Araç hareket edince, pil %35’e inince ya da 3 saat dolunca kendiliğinden biter. Bu sırada araç açık kalır.')];
    if (!p.kameralar.includes(this.kamera)) this.kamera = p.kameralar[0];
    const saat = { 5: '30 saniyelik', 15: '10 saniyelik', 60: '2,5 saniyelik' }[this.aralik];
    return [el('p', {}, 'Aracı bir yere park et. Aralıklarla kare çeker, bitince hepsini kısa bir videoya dönüştürür.'),
      p.kameralar.length > 1 && [el('h2', {}, 'Kamera'), this.secim('Kamera', [['on', 'Ön'], ['arka', 'Arka']], this.kamera, (v) => { this.kamera = v; this.ciz(true); })],
      el('h2', {}, 'Kaç saniyede bir'), this.secim('Kaç saniyede bir', [[5, '5 sn'], [15, '15 sn'], [60, '60 sn']], this.aralik, (v) => { this.aralik = v; this.ciz(true); }),
      el('p', { class: 'kf-gri' }, `Bir saatlik çekim ${saat} video olur.`),
      this.dugme('basla', 'Çekimi başlat', () => this.emir('park', { kamera: this.kamera, aralik: this.aralik }), 'ana', !!p.engel || !p.kameralar.length), p.engel && el('p', { role: 'status' }, p.engel),
      el('p', { class: 'kf-gri' }, 'Herkesin geçtiği bir yerde insanlar da görüntüye girer. Çekmeden önce haber ver.')];
  }

  /* ---- Yola göre video ---- */
  yolCiz(d) {
    const y = d.yol;
    if (y.acik) return [el('p', { class: 'kf-deger', role: 'status' }, el('b', {}, tr(y.m)), ' m', el('small', {}, `${y.kare} kare, videoda ${tr(y.m / 3)} sn`)), y.seyrek && el('p', {}, 'Biraz yavaşla: saatte 10 km’nin üstünde kamera her 10 cm’ye yetişemiyor.'), this.dugme('don', 'Sürüşe dön', () => this.suruseDon(), 'ana'), this.dugme('bitir', 'Çekimi bitir', () => this.emir('yol-bitir'), 'ikinci')];
    return [el('p', {}, 'Aracı sen sürersin. Ön kamera zamana göre değil, gidilen yola göre kare alır: yavaşlasan da dursan da video hep aynı hızda akar.'),
      this.dugme('basla', 'Çekimi başlat', async () => { const r = await this.emir('yol'); if (r && !r.hata) this.suruseDon(); }, 'ana', !!y.engel), y.engel && el('p', { role: 'status' }, y.engel),
      el('p', { class: 'kf-gri' }, '30 metre yol 10 saniyelik video olur. Dururken ve geri giderken kare alınmaz. Bitirmek için sürüş ekranındaki Bitir’e dokun.')];
  }
  /* ---- Işıkla yazı ---- */
  yaziAyar(x) { Object.assign(this.yz, x); clearTimeout(this.yzZ); this.yzZ = setTimeout(() => iste('yazi-ayar', this.yz).then((d) => { this.v = { ...this.v, yazi_ayar: d.yazi_ayar }; this.resimCiz(); }).catch((e) => { this.hata = e.message; this.ciz(true); }), 250); }
  /* Fotoğrafta görünecek ışık izi: sunucunun çizdiği 6 satırlık resim. Sütun 1,5 cm, satır 5 mm */
  resimCiz() {
    const T = this.tuval, a = this.v.yazi_ayar, r = a.resim, n = Math.max(r[0].length, 40), g = T.getContext('2d'), S = 3, w = T.width = 900, k = w / (n + 4), h = T.height = Math.round(Math.max(60, k * (SATIR_ORAN * (r.length + (a.cizgi ? 9 : 0)) + 3)));
    const bas = (w - r[0].length * k) / 2, ust = (h - k * SATIR_ORAN * r.length) / 2, renk = (i) => RENK[a.renk][1] || `hsl(${i / r[0].length * 306} 100% 60%)`; g.lineCap = 'round'; g.lineWidth = Math.max(S, k * SATIR_ORAN * 0.7);
    const iz = (i, y) => { g.strokeStyle = renk(i); g.beginPath(); g.moveTo(bas + i * k, y); g.lineTo(bas + (i + 0.95) * k, y); g.stroke(); };
    r.forEach((s, y) => [...s].forEach((c, i) => { if (c === '1') iz(i, ust + (y + 0.5) * k * SATIR_ORAN); }));
    if (a.cizgi) for (let i = 0; i < r[0].length; i++) for (const y of [ust - 3 * k * SATIR_ORAN, h - ust + 3 * k * SATIR_ORAN]) iz(i, y);
  }
  yaziCiz(d) {
    const w = d.yazi;
    if (w.durum !== 'kapali') return [el('p', { role: 'status' }, w.durum === 'hazir' ? 'Işıklar hazır. Telefonda pozlamayı başlat, sonra aracı düz ve yavaş sür.' : w.durum === 'yaziyor' ? 'Araç yazıyor. Düz ve yavaş git.' : 'Yazı bitti. Telefondaki pozlamayı bitir.'), this.dugme('don', 'Sürüşe dön', () => this.suruseDon(), 'ana'), this.dugme('bitir', 'Işıkları normale döndür', () => this.emir('yazi-bitir'), 'ikinci')];
    if (!this.yz) { const { resim, ...a } = d.yazi_ayar; this.yz = a; }
    const Y = this.yz, sec = (x) => { this.yaziAyar(x); this.ciz(true); };
    this.tuval ||= el('canvas', { class: 'ck-iz', role: 'img', 'aria-label': 'Fotoğrafta görünecek ışık izi' }); queueMicrotask(() => this.resimCiz());
    this.kutu ||= el('input', { type: 'text', id: 'ck-yazi', 'data-o': 'yazi', maxlength: '14', autocomplete: 'off', autocapitalize: 'characters', enterkeyhint: 'done', oninput: (e) => this.yaziAyar({ yazi: e.target.value }), onkeydown: (e) => { if (e.key === 'Enter') e.target.blur(); } });
    if (document.activeElement !== this.kutu) this.kutu.value = Y.yazi;
    return [el('p', {}, 'Karanlıkta sabit duran bir telefonla uzun pozlama yap. Araç önünden yavaşça geçerken yan ışıkları havaya yazı bırakır.'), this.tuval,
      el('h2', {}, 'Ne çizsin'), el('div', { class: 'ck-sar' }, this.secim('Ne çizsin', [['yazi', 'Yazı'], ['dalga', 'Dalgalı çizgi'], ['nabiz', 'Kalp atışı'], ['kalp', 'Kalpler'], ['serit', 'Kesik çizgi']], Y.tur, (tur) => sec({ tur }))),
      Y.tur === 'yazi' && el('label', { class: 'ck-kutu', for: 'ck-yazi' }, 'Yazı', this.kutu, el('small', {}, 'En çok 14 harf. Kısa yazı daha güzel çıkar.')),
      el('h2', {}, 'Renk'), el('div', { class: 'ck-sar' }, this.secim('Renk', Object.entries(RENK).map(([k, [ad]]) => [k, ad]), Y.renk, (renk) => sec({ renk }))),
      el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'cizgi', 'aria-checked': !!Y.cizgi, onclick: () => sec({ cizgi: !Y.cizgi }) }, el('span', {}, 'Altına ve üstüne çizgi çek'), el('b', {}, Y.cizgi ? 'Açık' : 'Kapalı')),
      this.dugme('hazirla', 'Işıkları hazırla', async () => { clearTimeout(this.yzZ); const r = await this.emir('yazi', Y); if (r && !r.hata) this.suruseDon(); }, 'ana', !!w.engel), w.engel && el('p', { role: 'status' }, w.engel),
      el('p', { class: 'kf-gri' }, `Yaklaşık ${tr(w.yol_cm / 100)} metre boş ve düz yol gerekir. Yazı yerden 5 cm yüksekte ve 3 cm boyundadır, telefonu yere yakın koy.`),
      el('p', { class: 'kf-gri' }, 'Araç bu sırada yavaş gider. Fren, sinyal ve uyarı ışıkları yine yanar. Yolda değil, boş bir alanda dene.')];
  }
  /* ---- Bahçe günlüğü ---- */
  saksiAd(b) { return b.ad || `${b.no - 30} numaralı saksı`; }
  bahceGeri() { return this.bahceSilinen && el('p', { role: 'status', class: 'kf-geri' }, 'Silindi', this.dugme('bgeri', 'Geri al', () => { this.bahceSilinen = false; this.emir('bahce-geri'); })); }
  bahceCiz(d) {
    const b = d.bahce, L = d.bahceler;
    return [b.acik ? [el('p', { role: 'status' }, b.tarif || 'Günlük açık. Aracı saksının önündeki işarete sür.'), this.dugme('don', 'Sürüşe dön', () => this.suruseDon(), 'ana'), b.no && this.dugme('yine', 'Yine de buradan çek', () => this.emir('bahce-yine'), 'ikinci'), this.dugme('bitir', 'Günlüğü bitir', () => this.emir('bahce-bitir'), 'ikinci')]
      : [el('p', {}, L.length ? 'Aracı saksıların önünden geçir. İşareti ilk günkü yerinden görünce durman yeter, fotoğrafı kendi çeker.' : 'Saksının önüne basılı bir işaret koy ve aracı karşısında durdur. Araç yeri aklında tutar, sonraki günler aynı yerden çeker.'),
        this.dugme('basla', 'Günlüğü aç', async () => { const r = await this.emir('bahce'); if (r && !r.hata) this.suruseDon(); }, 'ana', !!b.engel), b.engel && el('p', { role: 'status' }, b.engel)],
    this.bahceGeri(), L.length > 0 && [el('h2', {}, 'Saksıların'), el('div', { class: 'ck-liste' }, L.map((x) => el('button', { type: 'button', 'data-o': `saksi${x.no}`, onclick: () => { this.bas = this.son = null; this.git('saksi', x.no); } }, el('span', { class: 'ck-kapak' }, el('img', { src: `/cekim/bahce/${x.no}/${x.foto.at(-1)}`, alt: '', loading: 'lazy' })), el('b', {}, this.saksiAd(x)), el('small', {}, `${x.foto.length} fotoğraf, son ${gun(x.foto.at(-1))}`))))],
    el('p', { class: 'kf-gri' }, 'İşaretler 31’den 42’ye kadar numaralıdır, her saksıya bir tane yeter. Baskı dosyaları proje klasöründe: isaretler/bahce-31.pdf ve sonrası.'),
    el('p', { class: 'kf-gri' }, 'Aracı komşunun bahçesi görüntüye girmeyecek yönde durdur. Fotoğraflar yalnız araçta kalır.')];
  }
  saksiCiz(d) {
    const x = d.bahceler.find((q) => q.no === this.id); if (!x) { queueMicrotask(() => this.git('bahce')); return []; }
    const F = x.foto; if (!F.includes(this.bas)) this.bas = F[0]; if (!F.includes(this.son)) this.son = F.at(-1);
    const resim = (g) => el('figure', {}, el('img', { src: `/cekim/bahce/${x.no}/${g}`, alt: `${this.saksiAd(x)}, ${gun(g)}` }), el('figcaption', {}, gun(g)));
    const serit = (ad, secili, f) => el('div', { class: 'ck-serit', role: 'group', 'aria-label': ad }, F.map((g) => el('button', { type: 'button', 'data-o': `${ad}${g}`, 'aria-pressed': g === secili, 'aria-label': `${ad}: ${gun(g)}`, onclick: () => { f(g); this.ciz(true); } }, el('img', { src: `/cekim/bahce/${x.no}/${g}`, alt: '', loading: 'lazy' }), gun(g))));
    this.adKutu ||= el('input', { type: 'text', id: 'ck-saksi', 'data-o': 'ad', maxlength: '24', autocomplete: 'off', enterkeyhint: 'done', placeholder: 'Örneğin Domates', onkeydown: (e) => { if (e.key === 'Enter') e.target.blur(); }, onblur: (e) => { const q = this.v.bahceler.find((y) => y.no === this.adKutu.no); if (q && q.ad !== e.target.value.trim()) this.emir('bahce-ad', { no: q.no, ad: e.target.value }); } });
    if (this.adKutu.no !== x.no || document.activeElement !== this.adKutu) { this.adKutu.no = x.no; this.adKutu.value = x.ad; }
    const sil = async (govde) => { const tek = F.length === 1 || !govde.gun, r = await this.emir('bahce-sil', govde); if (r && !r.hata) { this.bahceSilinen = true; if (tek) this.git('bahce'); else this.ciz(true); } };
    return [F.length > 1 ? [el('div', { class: 'ck-yan' }, resim(this.bas), resim(this.son)), el('p', {}, this.bas === this.son ? 'İki farklı gün seç.' : `Aralarında ${ara(...[this.bas, this.son].sort())} var.`), el('h2', {}, 'Soldaki'), serit('Soldaki', this.bas, (g) => { this.bas = g; }), el('h2', {}, 'Sağdaki'), serit('Sağdaki', this.son, (g) => { this.son = g; })]
      : [el('div', { class: 'ck-yan', style: 'grid-template-columns:1fr' }, resim(F[0])), el('p', {}, 'İkinci fotoğraf çekilince iki gün yan yana görünür.')],
    this.bahceGeri(), el('label', { class: 'ck-kutu', for: 'ck-saksi' }, 'Adı', this.adKutu),
    el('div', { class: 'kf-iki' }, F.length > 1 && this.dugme('sil1', 'Sağdakini sil', () => sil({ no: x.no, gun: this.son }), 'ikinci'), this.dugme('sil', F.length > 1 ? 'Hepsini sil' : 'Sil', () => sil({ no: x.no }), 'ikinci'))];
  }
  /* ---- Araç ve kanepe altı ---- */
  altCiz(d) {
    if (!d.alt.acik) { this.gozKapat(); return [el('p', {}, 'Düşen vida, yağ damlası, kaybolan oyuncak: far yanar, araç yavaşlar, görüntüyü büyütüp yerdeki ölçekle bakarsın.'),
      this.dugme('basla', 'Altı bakışı aç', () => this.emir('alt'), 'ana', !!d.alt.engel), d.alt.engel && el('p', { role: 'status' }, d.alt.engel),
      el('p', { class: 'kf-gri' }, 'Araç 16 cm yüksek, en az 17 cm boşluk gerekir.'), el('p', { class: 'kf-gri' }, 'Yalnız tekerlekleri yerde duran arabanın altına gir. Krikodaki arabanın altına sürme.')]; }
    if (!this.goz) { this.goz = new Goz(d.alt_kamera, () => this.ciz(true)); this.goz.bilgi = el('span', { role: 'status' }); this.goz.canli(true); this.notKutu = el('input', { type: 'text', id: 'ck-not', 'data-o': 'not', maxlength: '80', autocomplete: 'off', enterkeyhint: 'done', placeholder: 'Örneğin sağ ön tekerin yanında vida', oninput: (e) => { this.goz.not = e.target.value; }, onkeydown: (e) => { if (e.key === 'Enter') e.target.blur(); } }); }
    const g = this.goz, dene = async (f) => { this.hata = null; try { await f(); } catch (e) { this.hata = e instanceof TypeError ? 'Araca ulaşılamadı. Bağlantıyı kontrol et.' : e.message; } this.ciz(true); };
    const kaydet = () => dene(async () => { const a = el('a', { href: URL.createObjectURL(await g.foto()), download: 'zifyr-alti-bakis.jpg' }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); this.k.u.soyle('Fotoğraf telefona kaydedildi', 2600); });
    queueMicrotask(() => g.ciz());
    return [g.kutu, el('div', { class: 'ck-zum' }, el('button', { type: 'button', 'data-o': 'kucult', 'aria-label': 'Uzaklaştır', disabled: g.z === 1, onclick: () => g.zum(-1) }, '−'), el('button', { type: 'button', 'data-o': 'buyut', 'aria-label': 'Yakınlaştır', disabled: g.z === 4, onclick: () => g.zum(1) }, '+'), g.bilgi),
      g.donuk ? [el('p', {}, g.isaret.length ? `${g.isaret.length} işaret kondu.` : 'Göstermek istediğin yere dokun, işaret koyar.', ' ', g.isaret.length > 0 && this.dugme('isil', 'İşaretleri sil', () => { g.isaret = []; g.ciz(); this.ciz(true); })),
        el('label', { class: 'ck-kutu', for: 'ck-not' }, 'Not', this.notKutu), this.dugme('kaydet', 'Telefona kaydet', kaydet, 'ana'), this.dugme('canli', 'Canlı görüntüye dön', () => { this.notKutu.value = ''; g.canli(true); this.ciz(true); }, 'ikinci')]
        : [this.dugme('dondur', 'Dondur ve not al', () => dene(() => g.dondur()), 'ana'), el('div', { class: 'kf-iki' }, this.dugme('don', 'Sürüşe dön', () => this.suruseDon(), 'ikinci'), this.dugme('bitir', 'Altı bakışı bitir', () => this.emir('alt-bitir'), 'ikinci'))],
      el('p', { class: 'kf-gri' }, 'Ölçek yaklaşıktır ve yalnız yerdeki şeyler için geçerlidir.', !g.donuk && ' Bakmak istediğin yere dokununca ortaya gelir.')];
  }
  ekBilgi(x) {
    const b = [x.metin, x.atlanan > 0 && `${x.atlanan} kare atlandı`, x.tur === 'vusb' && 'USB bellekte duruyor', x.tur === 'yol' && x.m != null && `${tr(x.m)} m yol`, x.tur === 'park' && x.aralik && `${x.kare ?? 0} kare, ${x.aralik} saniyede bir`, x.bitis && `Bitiş nedeni: ${x.bitis}`].filter(Boolean);
    return b.length > 0 && el('p', { class: 'kf-gri' }, b.join('. '));
  }
  durumYazi(x, d) {
    if (x.durum === 'hazir') return `${sure(x.sn)}, ${boy(x.boy)}`;
    if (x.durum === 'kaydediliyor') return 'Çekiliyor';
    if (d?.video?.id === x.id) return `Video yapılıyor, %${Math.round(d.video.oran * 100)}`;
    return x.durum === 'kare' ? 'Videosu yapılamadı' : 'Sırada, araç durunca yapılır';
  }
  kart(x, d) {
    const z = zaman(x.basla), yazi = this.durumYazi(x, d);
    return el('button', { type: 'button', 'data-o': x.id, 'aria-label': `${turAd(x)}, ${z}, ${yazi}`, onclick: () => this.git('video', x.id) },
      el('span', { class: 'ck-kapak' }, x.durum === 'hazir' || x.tur === 'klip' ? el('img', { src: `/cekim/${x.id}/kapak`, alt: '', loading: 'lazy' }) : yazi), el('b', {}, turAd(x)), el('small', {}, x.durum === 'hazir' ? `${z}, ${sure(x.sn)}` : z));
  }

  /* ---- Tek çekim ---- */
  videoCiz(x) {
    const hazir = x.durum === 'hazir', sil = async () => { const r = await this.emir(`${x.id}/sil`); if (r && !r.hata) { this.silinen = x.id; this.git('ana'); } };
    return [hazir ? el('video', { class: 'kf-buyuk', src: `/cekim/${x.id}/video`, poster: `/cekim/${x.id}/kapak`, controls: true, playsinline: true, preload: 'metadata', 'aria-label': turAd(x) })
      : el('div', { class: 'kf-bos', role: 'status' }, el('h2', {}, this.durumYazi(x, this.v)), el('p', {}, x.neden || 'Video araç dururken yapılır, sürüşü yavaşlatmaz.'), x.durum === 'kare' && this.dugme('yeniden', 'Yeniden dene', () => this.emir(`${x.id}/yeniden`), 'ana')),
    el('p', {}, `${zaman(x.basla)}, ${this.durumYazi(x, this.v)}`), this.ekBilgi?.(x),
    el('div', { class: 'kf-iki' }, hazir && el('a', { class: 'kf-ana', href: `/cekim/${x.id}/video?indir`, download: `zifyr-${x.id}.mp4`, 'data-o': 'indir' }, 'Telefona indir'), hazir && this.dugme('duzenle', 'Yazı ekle, yer kapat', () => this.git('duzenle', x.id), 'ikinci'), hazir && ['video', 'vusb'].includes(x.tur) && this.oz('video_sabitleme') && el('a', { class: 'kf-ikinci', href: `/cekim/${x.id}/olcum?ham`, download: `zifyr-${x.id}.olcum`, 'data-o': 'olcum' }, 'Hareket kaydı'), this.dugme('sil', 'Sil', sil, 'ikinci', x.durum === 'kaydediliyor')),
    el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'sakla', 'aria-checked': !!x.sakla, disabled: !!this.mesgul, onclick: () => this.emir(`${x.id}/sakla`, { acik: !x.sakla }) }, el('span', {}, 'Silinmesin', el('small', {}, 'Yer açmak için eskiler silinirken bu çekim kalır.')), el('b', {}, x.sakla ? 'Açık' : 'Kapalı'))];
  }
}
