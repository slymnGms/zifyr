/* Zifyr sürüş uygulaması, konfor: hız sabitleme ve otomatik far düğmelerinin değerleri, eğerek direksiyon, performans ölçümü,
   fotoğraflar (surus-konforu.md). Sürüş ekranındaki parçaların çizimi pi/panel/konfor_parca.py; "Daha fazla" sayfası burada.
   Araçtaki kurallar (ne zaman bırakır, ne zaman ölçer) pi/konfor.py'dedir: burası yalnız ister ve gösterir. */
import { DUZENLER, oku as duzenOku, yaz as duzenYaz, yerler } from './surus-duzen.js';
import { modAdi } from './surus-mod.js';
import { gercekBolumu } from './surus-gercek.js';
const RED = '#ff3b2f', AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo;
const tr = (n, k = 1) => (n == null ? '—' : n.toFixed(k).replace('.', ','));
const kis = (x, a, b) => Math.max(a, Math.min(b, x));
const TUR = { hizlanma: '0–20 km/sa', fren: 'Fren mesafesi', tepe: 'En yüksek hız' }, BIRIM = { hizlanma: 'sn', fren: 'm', tepe: 'km/sa' };

/* ---------- Eğerek direksiyon (yalnız telefonda) ---------- */
const OLU = 3, TAM = 26, YUMUSA = 70, BAYAT = 400;            // derece, derece, ms, ms
/* Ekranın sağ kenarı ne kadar aşağıda (derece). beta/gamma'dan yerçekimi yönü bulunur; telefon yatık da dik de tutulsa
   aynı hareket aynı sonucu verir (yalnız gamma'ya bakmak dik tutuşta 90° civarında sıçrar). ekran: screen.orientation.angle */
export function sagaEgim(beta, gamma, ekran) {
  const D = Math.PI / 180, x = -Math.cos(beta * D) * Math.sin(gamma * D), y = Math.sin(beta * D), a = ekran * D;
  return -Math.asin(kis(x * Math.cos(a) - y * Math.sin(a), -1, 1)) / D;
}
/* Ölü bölge ve tam sapma: −1…1 */
export function direksiyon(fark) { const m = Math.abs(fark) - OLU; return m <= 0 ? 0 : Math.sign(fark) * Math.min(1, m / (TAM - OLU)); }

export class Egim {
  constructor() { this.durum = 'kapali'; this.merkez = null; this.aci = null; this.t = 0; this.dinle = (e) => this.olay(e); }
  get acik() { return this.durum === 'acik'; }
  ekranAci() { return screen.orientation?.angle ?? ((window.orientation || 0) + 360) % 360; }
  /* Dokunuştan çağrılır: iOS izni yalnız böyle sorar */
  async ac() {
    if (!isSecureContext) return this.bitti('https');
    const D = window.DeviceOrientationEvent; if (!D) return this.bitti('yok');
    if (D.requestPermission) { this.durum = 'izin'; try { if (await D.requestPermission() !== 'granted') return this.bitti('red'); } catch { return this.bitti('red'); } }
    this.durum = 'bekle'; this.merkez = this.aci = null; addEventListener('deviceorientation', this.dinle);
    await new Promise((r) => { const t0 = performance.now(), i = setInterval(() => { if (this.aci !== null || performance.now() - t0 > 1500) { clearInterval(i); r(); } }, 50); });
    if (this.durum !== 'bekle') return this.durum;
    return this.aci === null ? this.bitti('yok') : this.bitti('acik');
  }
  bitti(d) { this.durum = d; if (d !== 'acik') { removeEventListener('deviceorientation', this.dinle); this.merkez = this.aci = null; } return d; }
  olay(e) {
    if (e.beta == null || e.gamma == null) return;
    const t = performance.now(), ekran = this.ekranAci(), y = sagaEgim(e.beta, e.gamma, ekran);
    if (this.aci === null || t - this.t > BAYAT || ekran !== this.ekran) { this.aci = y; if (ekran !== this.ekran) this.merkez = null; } else this.aci += (y - this.aci) * (1 - Math.exp(-(t - this.t) / YUMUSA));
    this.t = t; this.ekran = ekran;
  }
  ortala() { this.merkez = this.aci; }
  /* −1…1; ölçüm yoksa ya da kesildiyse null (direksiyon dokunmaya kalır) */
  deger() { if (!this.acik || this.aci === null || performance.now() - this.t > BAYAT) return null; if (this.merkez === null) this.ortala(); return direksiyon(this.aci - this.merkez); }
}

/* ---------- İkinci parmak ----------
   Bir parmak gazdayken ikinci parmağın dokunuşu telefonda click üretmez: ikincil parmak düğmenin üstünde kalkınca basılmış
   sayılır. Tarayıcı ardından click de gönderirse iki kez sayılmaz. Düğmenin hem click hem pointerup olayına bağlanır. */
export function ikinciParmak(f) {
  let son = -1e9;
  return (e) => {
    const t = performance.now(), n = e.currentTarget;
    if (e.type !== 'pointerup') { if (t - son >= 500) f(e); return; }
    if (e.isPrimary || n.disabled) return;
    const r = n.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return;
    son = t; f(e);
  };
}

/* ---------- Sürüş ekranının değerleri ---------- */
export class Konfor {
  constructor(u) { this.u = u; this.egim = new Egim(); this.k = null; this.no = null; this.olcumGizli = true; this.gecis = false; this.duzen = duzenOku(); }
  gonder(o) { this.u.arka.gonder?.({ type: 'konfor', ...o }); }

  /* Uygulama.giris: direksiyon eğimden. Yalnız gaza basılıyken, hız sabitken ya da araç yuvarlanırken etkin: masadaki telefon tekeri oynatmaz. */
  direk(gazda) {
    const y = this.egim.deger(); if (y === null) return null;
    const hiz = Math.abs(this.u.arka.veri.hiz);
    if (gazda && !this.gazdaydi && hiz < 0.3) { this.egim.ortala(); this.gazdaydi = true; return 0; }      // kalkışta o anki tutuş orta sayılır
    this.gazdaydi = gazda;
    return gazda || this.k?.sabit.acik || hiz > 0.3 ? y : null;
  }
  /* Uygulama.birak: ekran değişti, pencere arkada kaldı, telefon döndü. Sürüş görünümleri arasında geçerken sabitleme sürer. */
  birakildi() { if (this.k?.sabit.acik && !this.gecis) { this.k.sabit.acik = false; this.gonder({ ne: 'sabit', on: false }); } }
  dortluCevir() { const e = this.u.arka.veri.dortluElle; this.gonder({ ne: 'dortlu', on: !e }); }
  sabitle() { if (!this.k || !this.u.arka.g.oz.hiz_sabitleme) return; this.gonder({ ne: 'sabit', on: !this.k.sabit.acik }); }
  fotoCek() { if (!this.u.arka.g.oz.foto || !this.k?.foto.var || this.k.foto.cekiyor || this.cekim) return; this.cekim = true; clearTimeout(this.cz); this.cz = setTimeout(() => { this.cekim = false; this.u.setState({}); }, 6000); this.u.setState({}); this.gonder({ ne: 'foto', is: 'cek' }); }

  oku(k) {
    if (!k) return; const ilk = this.no === null, o = this.k?.olcum.durum; this.k = k;
    if (!ilk && k.mesaj.no !== this.no && k.mesaj.yazi) this.u.soyle(k.mesaj.yazi, 3200); this.no = k.mesaj.no;
    if (o && o !== k.olcum.durum && k.olcum.durum !== 'bos') this.olcumGizli = false;
  }
  cevap(d) {
    if (d.ne === 'foto' && d.is === 'cek') { this.cekim = false; clearTimeout(this.cz); this.u.soyle(d.hata || 'Fotoğraf kaydedildi', d.hata ? 3200 : 1600); }
    if (this.sayfa) this.sayfa.cevap(d);
  }
  kisayol(k) { if (DEMO) return; if (k === 'KeyK') this.sabitle(); else if (k === 'KeyF') this.fotoCek(); }

  deger() {
    const k = this.k, s = this.u.state, v = !!k && !DEMO, oz = this.u.arka.g.oz, sb = k?.sabit, oto = !!k?.far.oto, o = k?.olcum;
    const renk = (on) => ({ on, c: on ? '#fff' : '#a0a7b1', l: on ? RED : '#3a4049' });
    return {
      sabit: { v: v && oz.hiz_sabitleme, ...renk(!!sb?.acik), deger: sb?.acik ? tr(sb.hedef) : '', etiket: sb?.acik ? `Hız ${tr(sb.hedef)} km/sa’te sabit, kapat` : 'Hızı sabitle', tap: () => this.sabitle() },
      foto: { v: v && oz.foto && k.foto.var, mesgul: !!this.cekim, o: this.cekim ? 0.25 : 1, etiket: this.cekim ? 'Fotoğraf çekiliyor' : 'Ön kameradan fotoğraf çek', tap: () => this.fotoCek() },
      oto: { v: v && oz.otomatik_far, ...renk(oto), yok: !!k?.far.neden, tap: () => { if (k.far.neden) return this.u.soyle(k.far.neden, 3200); k.far.oto = !oto; this.u.setState({}); this.gonder({ ne: 'far', oto: !oto }); } },
      farAd: oto ? 'Far (oto)' : 'Far', farAlt: oto ? 'Karanlıkta kendi yanar' : 'Kapalıyken %35 gündüz farı',
      olcum: v && !this.olcumGizli && o.durum !== 'bos' ? this.serit(o) : { v: false }, egim: this.egim.acik, korna: v && !!oz.korna, ses: { v: v && !!(oz.ses || oz.surus), tap: () => this.u.sesSayfa?.() }, daha: () => this.ac(),
    };
  }
  serit(o) {
    const r = o.sonuc, kapat = () => { this.olcumGizli = true; this.gonder({ ne: 'olcum', is: 'iptal', tur: o.tur }); this.u.setState({}); };
    if (r) return { v: true, yazi: `${tr(r.deger)} ${r.birim} ± ${tr(r.belirsizlik)}`, alt: `${TUR[r.tur]}${r.patinaj === 'olasi' ? ', teker kaymış olabilir' : ''}`, dugme: 'Kapat', tap: kapat };
    if (o.durum === 'gecersiz') return { v: true, yazi: 'Ölçüm geçersiz', alt: o.yazi, dugme: 'Kapat', tap: kapat };
    return { v: true, yazi: o.yazi, alt: TUR[o.tur], dugme: 'Vazgeç', tap: kapat };
  }
  ac(sekme) { this.u.birak(); this.birakildi(); (this.sayfa ||= new Sayfa(this)).ac(sekme); }
}

/* ---------- "Daha fazla" sayfası: Eğim, Ölçüm, Fotoğraf, Ayarlar ---------- */
export const el = (ad, oz = {}, ...ic) => { const n = document.createElement(ad); for (const [k, v] of Object.entries(oz)) { if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k.startsWith('aria-') && v != null) n.setAttribute(k, String(v)); else if (v === true) n.setAttribute(k, ''); else if (v !== false && v != null) n.setAttribute(k, v); } n.append(...ic.flat().filter((x) => x != null && x !== false)); return n; };
const HATA = {
  https: ['Eğim sensörü yalnız güvenli (https) adreste açılır', 'Tarayıcılar telefonun hareketini şifresiz sayfaya vermez. Araçta ./install.sh --https komutunu bir kez çalıştır, sonra https://zifyr.local:8443 adresini aç.'],
  red: ['Hareket izni verilmedi', 'Sayfayı kapatıp yeniden aç ve sorulunca izin ver. Direksiyonu dokunarak kullanmaya devam edebilirsin.'],
  yok: ['Bu aygıttan eğim verisi gelmiyor', 'Sensör yok ya da tarayıcı ayarlarında kapalı. Direksiyonu dokunarak kullanmaya devam edebilirsin.'],
};
const TARIH = new Intl.DateTimeFormat('tr', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const zaman = (s) => TARIH.format(new Date(s * 1000)), mb = (b) => `${tr(b / 1e6, b < 1e7 ? 1 : 0)} MB`;

/* Düzenin küçük resmi: gerçek yer tablosundan çizilir */
function kucukYer(id) {
  const Y = yerler(false, id), N = 'http://www.w3.org/2000/svg', s = document.createElementNS(N, 'svg'); s.setAttribute('viewBox', '0 600 390 240'); s.setAttribute('aria-hidden', 'true');
  for (const k of ['gaz', 'dir', 'cift', 'motor']) { if (!Y[k]) continue; const [y, x, ust, w, h] = Y[k], r = document.createElementNS(N, 'rect'); for (const [a, b] of Object.entries({ x: y === 'sol' ? x : 390 - x - w, y: ust, width: w, height: h, rx: k === 'motor' ? 46 : 10, class: k === 'motor' ? 'kf-stop' : 'kf-pedal' })) r.setAttribute(a, b); s.append(r); }
  return s;
}

class Sayfa {
  constructor(k) {
    const { oz, izle } = k.u.arka.g, var_ = { egim: oz.surus, olcum: oz.performans, foto: oz.foto, ayar: oz.surus || oz.karsilama_isigi || oz.elle_sinyal };
    this.k = k; this.tur = 'hizlanma'; this.F = this.O = this.bak = this.silinen = null;
    document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }));
    this.govde = el('div', { class: 'kf-govde' });
    this.sekmeler = (DEMO ? [['egim', 'Eğim'], ['ayar', 'Ayarlar']] : [['egim', 'Eğim'], ['olcum', 'Ölçüm'], ['foto', 'Fotoğraf'], ['ayar', 'Ayarlar']]).filter(([id]) => var_[id]).map(([id, ad]) => el('button', { type: 'button', 'data-id': id, onclick: () => this.git(id) }, ad));
    this.sekme = this.sekmeler[0]?.dataset.id;
    this.d = el('dialog', { class: 'kf', 'aria-labelledby': 'kf-ad', onclose: () => this.kapandi() },
      el('header', {}, el('h1', { id: 'kf-ad' }, izle ? 'Fotoğraflar' : 'Sürüş ekleri'), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')),
      this.sekmeler.length > 1 && el('div', { class: 'kf-sekme', role: 'group', 'aria-label': 'Bölüm' }, this.sekmeler), this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a')) return; e.stopPropagation(); });     // boşluk yine STOP
    document.body.append(this.d);
  }
  ac(sekme) { if (!this.sekme) return; if (!this.d.open) this.d.showModal(); this.git(this.sekmeler.some((b) => b.dataset.id === sekme) ? sekme : this.sekme); this.z = setInterval(() => this.tik(), 100); this.n = 0; }
  kapandi() { clearInterval(this.z); this.bak = null; }
  git(id) { this.sekme = id; this.bak = null; for (const b of this.sekmeler) b.setAttribute('aria-pressed', b.dataset.id === id); if (id === 'olcum') { this.O = null; this.k.gonder({ ne: 'olcum', is: 'liste', tur: this.tur }); } if (id === 'foto') this.k.gonder({ ne: 'foto', is: 'liste' }); this.istek = performance.now(); this.ciz(); }
  tik() {
    if (this.sekme === 'egim' && this.cizgi) { const E = this.k.egim, y = E.deger() ?? 0; this.cizgi.style.transform = `rotate(${E.acik && E.aci !== null ? (E.aci - (E.merkez ?? E.aci)).toFixed(1) : 0}deg)`; this.yon.textContent = y === 0 ? 'Düz' : `${y > 0 ? 'Sağa' : 'Sola'} %${Math.round(Math.abs(y) * 100)}`; }
    if (this.sekme === 'olcum' && ++this.n % 10 === 0) this.k.gonder({ ne: 'olcum', is: 'liste', tur: this.tur });
    if ((this.sekme === 'olcum' ? !this.O : this.sekme === 'foto' && !this.F) && performance.now() - this.istek > 4000 && !this.gec) { this.gec = true; this.ciz(); }
  }
  cevap(d) {
    if (d.ne === 'olcum') {
      if (d.is === 'basla' && !d.hata) { this.k.olcumGizli = false; this.d.close(); if (!['surus', 'kamera'].includes(this.k.u.state.ekran)) this.k.u.git('surus'); return; }
      if (d.tur !== this.tur) return; const y = JSON.stringify(d); if (y === this.Oy && this.O) return; this.O = d; this.Oy = y;
    } else { if (d.foto) this.F = d; if (d.is === 'cek' && !d.hata) { this.k.gonder({ ne: 'foto', is: 'liste' }); return; } this.hata = d.is === 'cek' ? null : d.hata; if (d.is === 'sil' && !d.hata) this.silinen = d.ad; if (d.is === 'geri') this.silinen = null; }
    this.gec = false; if (this.d.open && this.sekme === d.ne) this.ciz();
  }
  /* Yeniden çizimde klavye odağı kaybolmasın */
  ciz() {
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, y = this.govde.scrollTop; this.cizgi = null;
    this.govde.replaceChildren(...[this[`${this.sekme}Ciz`]()].flat().filter(Boolean)); this.govde.scrollTop = y;
    if (o) (this.govde.querySelector(`[data-o="${o}"]`) || this.d).focus?.();
  }
  bekle(yazi) { return this.gec ? el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, 'Araçtan yanıt gelmiyor'), el('button', { type: 'button', class: 'kf-ana', onclick: () => { this.gec = false; this.git(this.sekme); } }, 'Yeniden dene')) : el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, yazi)); }

  egimCiz() {
    const E = this.k.egim, d = E.durum, ac = async () => { const i = E.ac(); this.ciz(); await i; this.ciz(); this.k.u.setState({}); };
    if (d === 'acik') {
      this.cizgi = el('span', { class: 'kf-ufuk' }); this.yon = el('b', {}, 'Düz');
      return [el('div', { class: 'kf-egim', 'aria-hidden': 'true' }, this.cizgi, this.yon), el('p', {}, 'Gaza basılı tut, telefonu direksiyon gibi çevir. Parmağını kaldırınca gaz kesilir. Dururken gaza her bastığında o anki tutuşun orta sayılır.'),
        el('div', { class: 'kf-iki' }, el('button', { type: 'button', class: 'kf-ikinci', 'data-o': 'orta', onclick: () => { E.ortala(); this.k.u.soyle('Orta konum ayarlandı'); } }, 'Şimdi ortala'), el('button', { type: 'button', class: 'kf-ikinci', 'data-o': 'egim', onclick: () => { E.bitti('kapali'); this.ciz(); this.k.u.setState({}); } }, 'Kapat ve dokunarak sür'))];
    }
    const h = HATA[d], mesgul = d === 'izin' || d === 'bekle';
    return [h ? el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, h[0]), el('p', {}, h[1])) : [el('h2', {}, 'Telefonu eğerek direksiyon'), el('p', {}, 'Telefonu sağa sola çevirince tekerler döner. Gaz yine parmağında: kaldırınca kesilir. Ekrandaki direksiyon da çalışmaya devam eder.'), window.DeviceOrientationEvent?.requestPermission && el('p', { class: 'kf-gri' }, 'Telefon, hareket sensörü için izin soracak. Veri telefondan çıkmaz, yalnız direksiyon açısı araca gider.')],
      el('button', { type: 'button', class: 'kf-ana', 'data-o': 'egim', disabled: mesgul, onclick: ac }, d === 'izin' ? 'İzin bekleniyor' : mesgul ? 'Sensör aranıyor' : h ? 'Yeniden dene' : 'Eğerek direksiyonu aç')].flat();
  }

  /* Kumandaların yeri bu telefonda, karşılama ışığı araçta saklanır */
  ayarCiz() {
    const K = this.k, sel = K.k?.selam, sec = (id) => { K.duzen = id; if (!duzenYaz(id)) K.u.soyle('Tarayıcı saklamaya izin vermiyor, seçim bu oturumda geçerli', 3200); K.u.birak(); K.u.setState({}); this.ciz(); };
    const { oz } = K.u.arka.g;
    return [...(oz.surus ? [el('h2', { id: 'kf-dz' }, 'Kumandaların yeri'), el('div', { class: 'kf-duzen', role: 'group', 'aria-labelledby': 'kf-dz' }, DUZENLER.map(([id, ad, alt]) => el('button', { type: 'button', 'data-o': id, 'aria-pressed': id === K.duzen, onclick: () => sec(id) }, kucukYer(id), el('span', {}, ad, el('small', {}, alt))))),
      el('p', { class: 'kf-gri' }, 'STOP her düzende ekranda kalır. Seçim bu telefonda saklanır.')] : []),
      !DEMO && oz.karsilama_isigi && el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': 'selam', 'aria-checked': !!sel, disabled: sel === undefined, onclick: () => { K.k.selam = !sel; K.gonder({ ne: 'selam', on: !sel }); this.ciz(); } }, el('span', {}, 'Karşılama ve uğurlama ışığı', el('small', {}, 'Telefon bağlanınca önden arkaya uyanır, kapanınca yavaşça söner. Sürüşte ve uyarı varken yanmaz.')), el('b', {}, sel ? 'Açık' : 'Kapalı')), ...(DEMO ? [] : gercekBolumu(K, () => this.ciz()))].filter(Boolean);
  }

  olcumCiz() {
    const O = this.O, sec = el('div', { class: 'kf-sec', role: 'group', 'aria-label': 'Ölçüm türü' }, Object.entries(TUR).map(([id, ad]) => el('button', { type: 'button', 'data-o': id, 'aria-pressed': id === this.tur, onclick: () => { this.tur = id; this.git('olcum'); } }, ad)));
    if (!O) return [sec, this.bekle('Koşullar okunuyor')];
    const engel = O.kosul.find((q) => q.tamam === false);
    const satir = (q) => el('li', { class: q.tamam === false ? 'kf-eksik' : '' }, el('span', {}, q.ad), el('span', {}, q.tamam === false ? 'Eksik: ' : '', q.yazi));
    const nasil = { hizlanma: 'Dururken hazırla, sonra gaz ver. Süre gaz komutuyla başlar, 20 km/sa’te biter.', fren: 'Hazırla, hızlan, sonra gaz kolunu en az yarıya kadar geri çek ve araç durana dek bırakma.', tepe: 'Hazırla, güvenli bir yerde hızlan. Araç durunca ölçüm biter.' }[this.tur];
    const iy = O.gecmis.find((r) => r.no === O.eniyi);
    const kayit = (r) => el('li', {}, el('span', {}, el('b', {}, `${tr(r.deger)} ${BIRIM[r.tur]} `), `± ${tr(r.belirsizlik)}`, el('small', {}, [zaman(r.saat), r.v0 != null && `${tr(r.v0)} km/sa’ten`, modAdi(r.mod) + (r.turbo ? ' + Turbo' : ''), r.patinaj === 'olasi' ? 'teker kaymış olabilir' : r.patinaj === 'bilinmiyor' ? 'patinaj denetlenemedi' : null].filter(Boolean).join(', '))), r.no === O.eniyi && el('span', { class: 'kf-iyi' }, 'En iyi'));
    return [sec, iy && el('p', { class: 'kf-deger' }, el('b', {}, tr(iy.deger)), ` ${BIRIM[iy.tur]} ± ${tr(iy.belirsizlik)}`, el('small', {}, this.tur === 'fren' ? `En iyi, ${tr(iy.v0)} km/sa’ten` : 'En iyi')), el('p', {}, nasil), el('ul', { class: 'kf-kosul' }, O.kosul.map(satir)),
      el('button', { type: 'button', class: 'kf-ana', 'data-o': 'basla', disabled: !!engel, onclick: () => this.k.gonder({ ne: 'olcum', is: 'basla', tur: this.tur }) }, 'Ölçümü hazırla'),
      engel?.ad === 'Hız sınırı' && el('p', { class: 'kf-gri' }, 'Ölçüm hız sınırını yükseltmez.', this.tur === 'hizlanma' && ' 20 km/sa’e yalnız Spor modunda, Turbo’yla ve asistan kapalıyken çıkılır. Asistanı yalnız boş, geniş bir alanda kapat.'), O.hata && el('p', { role: 'alert' }, O.hata),
      el('h2', {}, 'Geçmiş'), O.gecmis.length ? el('ul', { class: 'kf-liste' }, O.gecmis.map(kayit)) : el('p', { class: 'kf-gri' }, 'Bu türde ölçüm yok. İlk sonuç burada görünür.'),
      O.geri ? el('p', { role: 'status', class: 'kf-geri' }, 'Bütün ölçümler silindi', el('button', { type: 'button', class: 'kf-duz', 'data-o': 'sil', onclick: () => this.k.gonder({ ne: 'olcum', is: 'geri', tur: this.tur }) }, 'Geri al')) : O.gecmis.length > 0 && el('button', { type: 'button', class: 'kf-duz', 'data-o': 'sil', onclick: () => this.k.gonder({ ne: 'olcum', is: 'sil', tur: this.tur }) }, 'Bütün ölçümleri sil'),
      el('p', { class: 'kf-gri' }, 'Hız tekerden ölçülür. Teker kayarsa sonuç olduğundan iyi çıkar; kuşkulu ölçüm “en iyi” sayılmaz.')];
  }

  fotoCiz() {
    const F = this.F, geri = this.silinen && el('p', { role: 'status', class: 'kf-geri' }, 'Fotoğraf silindi', el('button', { type: 'button', class: 'kf-duz', 'data-o': 'geri', onclick: () => this.k.gonder({ ne: 'foto', is: 'geri', ad: this.silinen }) }, 'Geri al'));
    if (!F) return this.bekle('Fotoğraflar okunuyor');
    const hata = this.hata && el('p', { role: 'alert' }, this.hata), b = F.foto.find((x) => x.ad === this.bak);
    if (b) return [el('img', { class: 'kf-buyuk', src: `/foto/${b.ad}`, alt: `Ön kamera, ${zaman(b.saat)}` }), el('p', {}, `${zaman(b.saat)}, ${b.en} × ${b.boy}, ${mb(b.bayt)}`),
      el('div', { class: 'kf-iki' }, el('a', { class: 'kf-ana', href: `/foto/${b.ad}?indir`, download: b.ad }, 'Telefona indir'), el('button', { type: 'button', class: 'kf-ikinci', onclick: () => { this.bak = null; this.k.gonder({ ne: 'foto', is: 'sil', ad: b.ad }); } }, 'Sil')), el('button', { type: 'button', class: 'kf-duz', 'data-o': 'don', onclick: () => { this.bak = null; this.ciz(); } }, 'Listeye dön')];
    const ck = this.k.u.cekimler?.satir(() => this.d.close());
    if (!F.foto.length) return [ck, geri, hata, el('div', { class: 'kf-bos' }, el('h2', {}, 'Henüz fotoğraf yok'), el('p', {}, this.k.k?.foto.var ? (this.k.u.arka.g.izle ? 'Görüntü ekranında beyaz altıgene dokun: ön kameradan bir kare kaydedilir.' : 'Kamera görünümünde beyaz altıgene dokun: sürüş durmadan ön kameradan bir kare kaydedilir.') : 'Fotoğraf için ön kamera gerekir. Kamera takılınca düğme kamera görünümünde çıkar.'), this.k.k?.foto.var && el('button', { type: 'button', class: 'kf-ana', onclick: () => { this.d.close(); this.k.u.git('kamera'); } }, 'Kameraya geç'))];
    return [ck, geri, hata, F.dolu && el('div', { role: 'alert', class: 'kf-uyari' }, el('h2', {}, 'Fotoğraf alanı dolu'), el('p', {}, 'Yeni fotoğraf için birkaçını indirip sil. Eskiler kendiliğinden silinmez.')),
      el('p', { class: 'kf-gri' }, `${F.sayi} fotoğraf, ${mb(F.bayt)} (en çok ${F.en_cok} fotoğraf, ${F.kota_mb} MB). Konum bilgisi kaydedilmez.`),
      el('div', { class: 'kf-izgara' }, F.foto.map((x) => el('button', { type: 'button', 'data-o': x.ad, 'aria-label': `Fotoğrafı aç, ${zaman(x.saat)}`, onclick: () => { this.bak = x.ad; this.silinen = null; this.ciz(); } }, el('img', { src: `/foto/${x.ad}?kucuk`, alt: '', loading: 'lazy' }))))];
  }
}
