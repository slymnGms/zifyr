/* Zifyr sürüş uygulaması, "Sürüş dinamiği" penceresinin kayma, kalkış ve kit sayfaları (surus-dinamigi.md § 8–14). surus-dinamik.js bunları
   Pencere'ye ekler; this odur. Kurallar araçtadır (pi/gcember.py, kayma_puan.py, kalkis_kipi.py, kayma_kontrol.py, kendi_karakter.py, savrulma.py, kit_davranis.py). */
import { el } from './surus-konfor.js';
const tr = (n, k = 1) => (n == null ? '—' : n.toFixed(k).replace('.', ','));
const GUC = { kapali: ['Kapalı', 'Araç direksiyona karışmaz'], dusuk: ['Düşük', 'Direksiyonun en çok %6’sı. Önce bununla dene'], orta: ['Orta', 'Direksiyonun en çok %10’u'], yuksek: ['Yüksek', 'Direksiyonun en çok %15’i'] };
const ZEMIN = { kaygan: ['Kaygan', 'Parke, ıslak ya da tozlu yer'], normal: ['Normal', 'Düz beton, kuru asfalt'], tutan: ['Tutan', 'Pürüzlü kuru asfalt'] };
const KIT = { yok: 'Kit yok', guc: 'Güç kiti', hiz: 'Hız kiti', gizlilik: 'Gizlilik kiti' };
const SAV = { kapali: 'Kapalı', yok: 'Yanıt yok', bekliyor: 'Sensör oturuyor', hazir: 'Hazır', duzeltiyor: 'Düzeltiyor', supheli: 'Sensör şüpheli', birakti: 'Bıraktı' };
const KAYDIR = [['hizlanma', 'Hızlanma', 'Yavaş', 'Normal'], ['direksiyon', 'Direksiyon hızı', 'Yavaş', 'Normal'], ['savrulma', 'Savrulma düzeltmesi', 'Yok', 'Yüksek'], ['birakma', 'Bırakma freni', 'Yok', 'Tek pedal']];
const HEDEF = { suruyor: 'Yumuşak sür', yumusat: 'Daha yumuşak, puanın düştü', tamam: 'Yumuşak sürdün, hedef tamam' };

/* [özellik, başlık, açıklama, satırdaki değer, bölüm] */
export const SAYFALAR = {
  gcember: ['g_cemberi', 'g çemberi', 'Fren ve virajın ne kadar sert', (d) => `${d.puan} puan`, 1],
  kaymapuani: ['kayma_puani', 'Kayma puanı', 'Arkayı kaydırdıkça puan', (d) => (d.eniyi ? `En iyi ${d.eniyi}` : ''), 1],
  kalkis: ['kalkis_kipi', 'Kalkış denemesi', 'Patinaj yapmadan 0–10 km/sa', (d) => (d.eniyi == null ? '' : `${tr(d.eniyi, 2)} sn`), 1],
  kit: ['kit_davranisi', 'Takılı kit', 'Kite göre ışık, karakter ve ölçü', (d) => KIT[d.uygulanan], 0],
  kendi: ['kendi_karakteri', 'Kendi karakterin', 'Dört ayarla kendi sürüşün', (d) => d.ad || '', 2],
  savrulma: ['savrulma_duzeltme', 'Savrulma düzeltmesi', 'Arka kayınca küçük ters direksiyon', (d) => GUC[d.seviye][0], 2],
  kayma: ['kayma_kontrolu', 'Kayma kontrolü', 'Patinajda gazı, kilitlenmede freni azaltır', (d) => (d.cekis || d.abs ? 'Açık' : 'Kapalı'), 2],
};

export const sayfalar = {
  anahtar(o, ad, alt, acik, f, kapali = false) {
    return el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': o, 'aria-checked': String(!!acik), disabled: kapali || !!this.mesgul, onclick: f }, el('span', {}, ad, el('small', {}, alt)), el('b', {}, acik ? 'Açık' : 'Kapalı'));
  },

  gcember(d) {
    const G = d.gorev;
    return [G && el('p', { class: 'kf-not', role: 'status' }, HEDEF[G.durum], el('small', {}, `${G.yol} / ${G.gerek} metre, en az ${G.puan} puan`)),
      el('p', { class: 'kf-deger' }, el('b', {}, String(d.puan)), ' puan', el('small', {}, `${d.yol} metre. Sert fren ${d.sert}, ani direksiyon ${d.ani}.`)), this.gCizim(d),
      el('p', {}, 'Nokta yukarı gidince hızlanma, aşağı gidince fren, yana gidince viraj. Dış halka 0,6 g.'),
      el('ul', {}, [['En sert hızlanma', 'gaz'], ['En sert fren', 'fren'], ['En sert viraj', 'viraj']].map(([ad, k]) => el('li', {}, el('span', {}, ad), el('span', { class: 'kf-sayi' }, `${tr(d.tepe[k], 2)} g`)))),
      this.anahtar('hedef', 'Yumuşak sürüş hedefi', 'Çocuk ve misafir sürerken hep açıktır', d.hedef, () => this.emir('ayar', { hedef: !d.hedef })),
      d.once && el('p', { class: 'kf-gri' }, `Önceki sürüş ${d.once.puan} puan, ${d.once.yol} metre.`),
      el('p', { class: 'kf-gri' }, 'Puan 100’den başlar, sertlikte düşer, 10 metre yumuşak yol 1 puan geri getirir. Hız puan kazandırmaz. Asistanın ve STOP’un freni sayılmaz.')];
  },
  gCizim(d) {
    const NS = 'http://www.w3.org/2000/svg', R = 0.6, k = (ad, oz) => { const e = document.createElementNS(NS, ad); for (const [a, v] of Object.entries(oz)) e.setAttribute(a, v); return e; };
    const yer = ([yan, boy]) => { const n = Math.hypot(yan, boy), s = n > R ? R / n : 1; return { cx: -yan * s, cy: -boy * s }; };      // g_yan + sola: ekranda sola
    const g = k('svg', { viewBox: '-0.7 -0.7 1.4 1.4', class: 'dn-g', role: 'img', 'aria-label': d.g ? `Şu an yana ${tr(Math.abs(d.g[0]))}, ileri geri ${tr(Math.abs(d.g[1]))} g` : 'Şu an ölçüm yok' });
    for (const r of [0.2, 0.4, 0.6]) g.append(k('circle', { r, class: 'dn-g-halka' }));
    g.append(k('path', { d: 'M-0.6 0H0.6M0 -0.6V0.6', class: 'dn-g-halka' }));
    for (const q of d.nokta) g.append(k('circle', { ...yer(q), r: 0.012, class: 'dn-g-iz' }));
    if (d.g) g.append(k('circle', { ...yer(d.g), r: 0.035, class: 'dn-g-simdi' }));
    return g;
  },

  kaymapuani(d) {
    const S = d.son, SON = { yazildi: 'Son seri puana yazıldı', duvar: 'Çarptın, seri silindi', spin: 'Araç döndü, seri silindi' };
    return [el('p', { class: 'kf-deger' }, el('b', {}, String(d.puan)), ' puan', el('small', {}, d.eniyi ? `En iyi ${d.eniyi}` : 'İlk kaymanla başlar')),
      d.engel && el('p', { class: 'kf-not', role: 'status' }, d.engel),
      d.zincir > 0 ? el('p', { role: 'status' }, `Seri ${d.zincir} × ${d.kat}, açı ${d.aci}°`) : S && el('p', { role: 'status' }, SON[S.neden], S.puan > 0 && el('small', {}, `${S.puan} puan, ${tr(S.sn)} sn`)),
      el('p', {}, 'Açı, hız ve süre puan olur. Art arda kaymalar puanı en çok 5’e katlar. Bir buçuk saniye kaymazsan seri puana yazılır.'),
      el('p', {}, 'Duvara değersen ya da araç dönerse süren seri silinir. Asistan kapalıyken puan yazılmaz.'),
      el('p', { class: 'kf-gri' }, 'Kayma açısı jiroskoptan tahmin edilir. Hızın katkısı 14 km/sa’te durur.'), this.dugme('sifirla', 'Puanı sıfırla', () => this.emir('sifirla'), 'ikinci', !d.puan && !d.zincir)];
  },

  kalkis(d) {
    const U = this.k.u, R = d.sonuc, suren = ['hazir', 'kurulu', 'kosu'].includes(d.durum);
    const basla = async () => { const r = await this.emir('hazirla', { bos: true }); this.bos = false; if (r && !r.hata) { this.d.close(); if (!['surus', 'kamera'].includes(U.state.ekran)) U.git('surus'); } };
    return [d.durum === 'iptal' && el('div', { class: 'kf-uyari', role: 'status' }, el('h2', {}, 'Kalkış iptal'), el('p', {}, `${d.neden}. Gaz kolunu ortaya getirip yeniden hazırla.`)),
      R && el('p', { class: 'kf-deger', role: 'status' }, el('b', {}, tr(R.sn, 2)), ' sn', el('small', {}, R.kaydi ? 'Teker kaydı, en iyi sayılmaz. Daha kaygan bir zemin seç.' : `0–10 km/sa, ± ${tr(R.bel, 2)} sn`)),
      suren ? [el('p', { role: 'status' }, 'Kalkış hazır. Sürüş ekranına dön.'), this.dugme('vazgec', 'Vazgeç', () => this.emir('vazgec'), 'ikinci')] : [
        el('p', {}, 'Hazırla, sürüş ekranında Tut’a bas ve tam gaz ver. Tut’u bırakınca araç gazı kendisi kademeli açar. Oyun kolunda Tut yerine fren tetiğini kullan.'),
        el('h2', {}, 'Zemin'), this.secim('Zemin', ZEMIN, d.zemin, 'zemin'),
        this.anahtar('bos', 'Önüm ve çevrem boş', 'İnsan, hayvan ve basamak yok', this.bos, () => { this.bos = !this.bos; this.ciz(); }),
        d.engel && el('p', { class: 'kf-not' }, d.engel), this.dugme('hazirla', 'Kalkışı hazırla', basla, 'ana', !!d.engel || !this.bos)],
      d.gecmis.length > 0 && [el('h2', {}, 'Denemeler'), el('ul', { class: 'kf-liste' }, d.gecmis.map((x) => el('li', {}, el('span', {}, ZEMIN[x.zemin][0], x.kaydi && el('small', {}, 'Teker kaydı')), el('span', { class: 'kf-sayi' }, `${tr(x.sn, 2)} sn`)))), this.sor === 'sil' ? this.sorgu('Denemeler silinsin mi?', 'En iyi süre de silinir, geri alınamaz.', 'Sil', () => this.emir('sil')) : this.dugme('sil', 'Denemeleri sil', () => { this.sor = 'sil'; this.ciz(); })],
      el('p', { class: 'kf-gri' }, 'En yüksek hız değişmez. Asistan önde engel görürse kalkışı durdurur.')];
  },

  kit(d) {
    const u = d.uygulanan, cap = d.cap[u];
    return [el('h2', {}, KIT[u]), d.bekliyor && el('p', { class: 'kf-not', role: 'status' }, `${KIT[d.kit]} algılandı. Ayarların değişmesi için aracı durdurup kilitle.`),
      d.uyusmaz && el('p', { class: 'kf-not' }, 'Araçtaki kit ayarda yazandan farklı. Bakım ekranından düzelt.'),
      u === 'yok' && !d.bekliyor && el('p', {}, d.oto ? 'Güç, Hız ya da Gizlilik kitini takınca araç onu kendisi tanır.' : 'Kit elle seçiliyor. Kendiliğinden tanıması için bakım ekranında Otomatik’i seç.'),
      d.uyari.map((x) => el('p', { class: 'kf-not' }, x)),
      el('ul', {}, [['Teker çapı', `${tr(d.teker, 0)} mm`], ['Gövde genişliği', `${tr(d.genislik, 0)} cm`], ['Devrilme uyarısı', `${tr(d.devrilme, 0)}°`]].map(([a, b]) => el('li', {}, el('span', {}, a), el('span', { class: 'kf-sayi' }, b)))),
      this.anahtar('isik', 'Işığı kite göre değiştir', 'Kit çıkınca önceki ışığın geri gelir', d.isik, () => this.emir('ayar', { isik: !d.isik })),
      this.anahtar('karakter', 'Karakteri kite göre değiştir', 'Seçtiğin karakteri hızlandırmaz', d.karakter, () => this.emir('ayar', { karakter: !d.karakter })),
      u !== 'yok' && el('label', { class: 'dn-surus' }, el('small', {}, `${KIT[u]} takılıyken teker çapı`), el('select', { 'data-o': 'cap', disabled: !!this.mesgul, onchange: (e) => { const c = { ...d.cap }; if (e.target.value) c[u] = Number(e.target.value); else delete c[u]; this.emir('ayar', { cap: c }); } },
        el('option', { value: '', selected: !cap }, 'Aynı teker'), Array.from({ length: 21 }, (_, i) => 80 + 2 * i).map((x) => el('option', { value: String(x), selected: x === cap }, `${x} mm`)))),
      el('p', { class: 'kf-gri' }, 'Hız kiti dahil hiçbir kit en yüksek hızı artırmaz. Ölçüler hesaplandı, araç üretilince ölçülecek.')];
  },

  kendi(d) {
    const V = { ad: '', ...d.varsayilan }, D = this.duz;
    if (!D) return [d.liste.length ? el('div', { role: 'radiogroup', 'aria-label': 'Karakter', class: 'dn-secim' }, el('button', { type: 'button', role: 'radio', class: 'kf-satir', 'data-o': 'yok', 'aria-checked': String(!d.secili), disabled: !!this.mesgul, onclick: () => d.secili && this.emir('ayar', { secili: null }) }, el('span', {}, 'Hazır karakter', el('small', {}, 'Sürüş ayarında seçili olan')), el('b', {}, d.secili ? '' : 'Seçili')),
        d.liste.map((x) => el('button', { type: 'button', role: 'radio', class: 'kf-satir', 'data-o': x.id, 'aria-checked': String(x.id === d.secili), disabled: !!this.mesgul, onclick: () => x.id !== d.secili && this.emir('ayar', { secili: x.id }) }, el('span', { translate: 'no' }, x.ad), el('b', {}, x.id === d.secili ? 'Seçili' : ''))))
        : el('div', { class: 'kf-bos' }, el('h2', {}, 'Henüz karakterin yok'), el('p', {}, 'Dört kaydırıcıyı ayarla, bir ad ver ve kaydet.')),
      this.dugme('yeni', 'Yeni karakter', () => { this.duz = { ...V }; this.ciz(); }, d.liste.length ? 'ikinci' : 'ana', d.liste.length >= d.en_cok),
      d.liste.length >= d.en_cok && el('p', { class: 'kf-gri' }, `En çok ${d.en_cok} karakter saklanır. Yenisi için birini sil.`),
      d.secili && this.dugme('duzenle', 'Seçili karakteri düzenle', () => { this.duz = { ...d.liste.find((x) => x.id === d.secili) }; this.ciz(); }),
      d.geri && el('p', { role: 'status', class: 'kf-geri' }, 'Karakter silindi', this.dugme('geri', 'Geri al', () => this.emir('geri'))),
      el('p', { class: 'kf-gri' }, 'Hiçbir ayar aracı Normal’den hızlı yapmaz. Hazır bir karakter seçersen seninki bırakılır.')];
    const kaydet = async () => { const r = await this.emir('kaydet', D); if (r && !r.hata) { this.duz = null; this.ciz(); } };
    return [el('div', { class: 'kf-form' }, el('label', { for: 'dn-kad' }, 'Karakterin adı'), el('input', { id: 'dn-kad', 'data-o': 'kad', value: D.ad, maxlength: 20, autocomplete: 'off', style: 'width:100%;margin:8px 0 14px', oninput: (e) => { D.ad = e.target.value; } })),
      KAYDIR.map(([k, ad, az, cok]) => { const b = el('b', {}, `%${D[k]}`); return el('label', { class: 'kf-kaydir' }, el('span', {}, ad, b), el('input', { type: 'range', min: 0, max: 100, step: 5, value: D[k], 'data-o': k, oninput: (e) => { D[k] = Number(e.target.value); b.textContent = `%${D[k]}`; } }), el('small', { class: 'dn-uclar' }, el('i', {}, az), el('i', {}, cok))); }),
      this.dugme('kaydet', 'Kaydet ve kullan', kaydet, 'ana'),
      el('div', { class: 'kf-iki' }, this.dugme('sifirla', 'Varsayılana dön', () => { Object.assign(D, d.varsayilan); this.ciz(); }, 'ikinci'), this.dugme('vazgec', 'Vazgeç', () => { this.duz = null; this.ciz(); }, 'ikinci')),
      D.id && this.dugme('ksil', 'Karakteri sil', async () => { const r = await this.emir('sil', { id: D.id }); if (r && !r.hata) { this.duz = null; this.ciz(); } }),
      el('p', { class: 'kf-gri' }, 'Bırakma freni önce fren ölçümü ister. Savrulma düzeltmesi yalnız çalışan jiroskopla ve onun kurallarıyla çalışır.')];
  },

  savrulma(d) {
    return [d.engel && el('p', { class: 'kf-not' }, `${d.engel}.`), !d.engel && d.neden && el('p', { class: 'kf-not', role: 'status' }, `${d.neden}.`),
      el('p', {}, 'Arka kaymaya başlayınca araç direksiyonu kaymaya karşı biraz çevirir. Direksiyon sende kalır, düzeltme sınırı aşamaz.'),
      this.secim('Savrulma düzeltmesi', GUC, d.seviye, 'seviye', (id) => (!!d.engel && id !== 'kapali') || (d.seviye === 'kapali' && ['orta', 'yuksek'].includes(id))),
      this.anahtar('gaz_kes', 'Düzeltirken gazı da azalt', 'İleri gaz %40 azalır, fren değişmez', d.gaz_kes, () => this.emir('ayar', { gaz_kes: !d.gaz_kes })),
      this.anahtar('her_hiz', 'Bütün hız modlarında çalış', 'Kapalıyken yalnız Sakin modda çalışır', d.her_hiz, () => this.emir('ayar', { her_hiz: !d.her_hiz })),
      el('ul', {}, [['Durum', SAV[d.durum]], ['Bu açılışta düzeltme', String(d.say)]].map(([a, b]) => el('li', {}, el('span', {}, a), el('span', { class: 'kf-sayi' }, b)))),
      el('p', { class: 'kf-gri' }, 'Gerçek araçta denenmedi. Araç sağa sola sallanırsa hemen kapat. STOP, kopan bağlantı ve şüpheli sensör düzeltmeyi sıfırlar.')];
  },

  kayma(d) {
    return [d.engel && el('div', { class: 'kf-uyari' }, el('h2', {}, 'Bu araçta açılamıyor'), el('p', {}, `${d.engel}.`)),
      this.anahtar('cekis', 'Patinajı azalt', 'Teker boşa dönünce gazı azaltır', d.cekis, () => this.emir('ayar', { cekis: !d.cekis }), !!d.engel && !d.cekis),
      this.anahtar('abs', 'Frende kilitlenmeyi azalt', 'Teker kilitlenince freni çok kısa süre azaltır', d.abs, () => this.emir('ayar', { abs: !d.abs }), !!d.engel && !d.abs),
      !d.engel && el('ul', {}, [['Patinaj', d.say.cekis], ['Kilitlenme', d.say.abs]].map(([a, b]) => el('li', {}, el('span', {}, a), el('span', { class: 'kf-sayi' }, `${b} kez`)))),
      el('p', {}, 'Dört teker birlikte ölçülür, tek bir teker ayrı frenlenemez. Yalnız senin gazın ve frenin azaltılır.'),
      el('p', { class: 'kf-gri' }, 'Asistanın ve STOP’un freni hiçbir zaman azaltılmaz.')];
  },
};

/* Sürüş ekranındaki kalkış kutusu. Tut basılıyken saniyede 7 kez haber gider; araç 0,5 sn haber alamazsa kalkışı iptal eder.
   Yalnız parmağı kaldırmak kalkışı başlatır: arama, sekme değişimi ya da kopma başlatmaz. */
export class KalkisKutu {
  constructor(k) {
    this.k = k; this.basili = false; this.sira = Promise.resolve();
    this.yazi = el('b', {}); this.alt = el('small', {}); this.tut = el('button', { type: 'button', class: 'kf-ana', 'data-basma': 'yok' }, 'Tut');
    this.e = el('section', { class: 'kf dn dn-kalkis koyu', 'aria-label': 'Kalkış denemesi', hidden: true }, el('p', { role: 'status' }, this.yazi, this.alt), el('div', { class: 'dn-kalkis-iki' }, this.tut, el('button', { type: 'button', class: 'kf-duz', onclick: () => { this.birak(false); this.yolla('vazgec'); } }, 'Vazgeç')));
    const t = this.tut;
    t.addEventListener('pointerdown', (e) => { if (e.button) return; try { t.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } this.bas(); });
    t.addEventListener('pointerup', () => this.birak(true));
    for (const o of ['pointercancel', 'lostpointercapture', 'blur']) t.addEventListener(o, () => this.birak(false));
    t.addEventListener('keydown', (e) => { if (e.code === 'Enter' && !e.repeat) { e.preventDefault(); this.bas(); } }); t.addEventListener('keyup', (e) => { if (e.code === 'Enter') this.birak(true); });
    t.addEventListener('contextmenu', (e) => e.preventDefault());
    document.addEventListener('visibilitychange', () => { if (document.hidden) this.birak(false); }); addEventListener('blur', () => this.birak(false)); addEventListener('pagehide', () => this.birak(false));
    if (!document.querySelector('link[href$="konfor.css"]')) document.head.append(el('link', { rel: 'stylesheet', href: `${(window.ZIFYR || {}).taban || ''}konfor.css` }));      // pencere açılmadan da biçimli olsun
    document.body.append(this.e);
  }
  yolla(ne) { return (this.sira = this.sira.then(() => this.k.istek(`/kalkis/${ne}`)).then((d) => { if (d?.hata) this.k.u.soyle(d.hata, 3200); }, () => {})); }      // sırayla: "bırak" son "tut"u geçmesin
  bas() { if (this.basili) return; this.basili = true; this.tut.classList.add('basili'); this.dongu(); }
  async dongu() { while (this.basili) { await this.yolla('tut'); await new Promise((r) => { setTimeout(r, 140); }); } }
  birak(kalk) { if (!this.basili) return; this.basili = false; this.tut.classList.remove('basili'); this.yolla(kalk ? 'birak' : 'vazgec'); }
  goster(d, ekranda) {
    const v = !!d && ekranda && ['hazir', 'kurulu'].includes(d.durum);
    if (!v) this.birak(false);
    this.e.hidden = !v; if (!v) return;
    const [a, b] = d.durum === 'kurulu' ? ['Hazır', 'Tut’u bırakınca araç kalkar'] : this.basili ? ['Tam gaz ver', 'Gaz sonuna kadar açık olmalı'] : ['Tut’a bas', 'Basılı tutarken tam gaz ver'];
    if (this.yazi.textContent !== a) { this.yazi.textContent = a; this.alt.textContent = b; }
  }
}
