/* Zifyr sürüş uygulaması. Ekranların çizimi sayfadaki iki şablonda (pi/panel/uret.py), davranışı burada.
   Araçta: WebSocket ile pi/zifyr.py. Tarayıcı denemesinde (window.ZIFYR.demo): surus-demo.js fiziği + surus-alan.js test alanı. */
import { taniOku, denemeTelemetri } from './surus-tani.js';
import { Kayitlar } from './surus-kayit.js';
import { ufukKur } from './surus-ufuk.js';
import { Cozum } from './surus-cozum.js';
import { Nobet } from './surus-nobet.js';
import { KorumaEkrani } from './surus-koruma.js';
import { OzetEkrani } from './surus-ozet.js';
import { Titresim, aralik } from './surus-titresim.js';
import { TEMALAR, renkle, tema } from './surus-tema.js';
import { Gosterge, carpmaSerit } from './surus-gosterge.js';
import { Gecikme } from './surus-gecikme.js';
import { Kumanda } from './surus-kumanda.js';
import { SurusPini } from './surus-pin.js';
import { Haber, sarjSuruyor } from './surus-haber.js';
import { hatirlat } from './surus-hatirla.js';
import { Durdurma } from './surus-dur.js';
import { Ses } from './surus-ses.js';
import { dortlu } from './dortlu.js';
import { Konfor, ikinciParmak } from './surus-konfor.js';
import { kip, sesKur } from './surus-gercek.js';
import { Olcumler } from './surus-olcumler.js';
import { Cekimler } from './surus-cekim.js';
import { Dinamik } from './surus-dinamik.js';
import { Saha } from './surus-saha.js';
import { Ayna, YAN_NOT, yanYeri } from './surus-ayna.js';
import { OnGoz } from './surus-ongoz.js';
import { izler, kacisIzi, KAM, kareYeri } from './surus-yol.js';
import { cubuk, duzen } from './surus-duzen.js';
import { Dip, SPOR, bulunan, enCok, modListesi, siradaki } from './surus-mod.js';
import { AYAR_OZ, dokum, ekranSec, gorunum } from './surus-ozellik.js';
const AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo, RED = '#ff3b2f';
const kok = document.getElementById('uyg');
const AZ = matchMedia('(prefers-reduced-motion: reduce)');
const DOKUN = matchMedia('(pointer: coarse)').matches;
const kis = (x, a, b) => Math.max(a, Math.min(b, x));
const buyuk = (x) => x.charAt(0).toLocaleUpperCase('tr') + x.slice(1);
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
/* Pil uyarısı (pi/pil_sure.py): kademe rengi ve yazıyı birlikte değiştirir; süre ölçülmüyorsa hiç yazılmaz */
const pilYaz = ({ dk, kademe }) => { const i = kademe === 'dur' ? 2 : kademe === 'don' ? 1 : 0, sure = dk == null ? '' : dk > 120 ? '2 saatten çok' : `${dk} dk`, ad = ['', 'Dönüşe geç', 'Hemen dur'][i]; return { uy: i > 0, c: ['#eef1f5', '#ff8a80', RED][i], a: ['#a0a7b1', '#ff8a80', '#ff8a80'][i], z: i === 2 ? '#c4231a' : '#3a1a18', ad, sure, alt: ad || sure, serit: ad + (i === 2 ? ', pil bitiyor' : sure ? `, ${sure} kaldı` : ', pil azalıyor') }; };

/* ---------- Şablon: delikler bir kez derlenir, çizimde yalnız değişen öznitelik yazılır ---------- */
const parcala = (m) => { const o = m.split(/\{\{\s*(.*?)\s*\}\}/); return o.length === 1 ? null : o.map((x, i) => (i % 2 ? x.split('.') : x)); };
const al = (v, yol) => { let o = v; for (const k of yol) { if (o == null) return undefined; o = o[k]; } return o; };
const dol = (p, v) => { if (p.length === 3 && !p[0] && !p[2]) return al(v, p[1]); let s = ''; for (let i = 0; i < p.length; i++) s += i % 2 ? al(v, p[i]) : p[i]; return s; };
function derle(n) {
  if (n.nodeType === 3) return { metin: parcala(n.data), ham: n.data };
  if (n.nodeType !== 1) return null;
  const cocuk = [...n.childNodes].map(derle).filter(Boolean);
  if (n.localName === 'sc-if') return { eger: parcala(n.getAttribute('value'))[1], cocuk };
  const on = n.cloneNode(false), oz = [], olay = [];
  for (const a of [...n.attributes]) { const p = parcala(a.value); if (!p) continue; on.removeAttribute(a.name); if (/^on/.test(a.name)) olay.push([a.name.slice(2).toLowerCase(), p[1]]); else oz.push([a.name, p]); }
  return { on, oz, olay, cocuk, yuva: n.dataset.yuva };
}
class Dal {
  constructor(planlar, ebeveyn, once, v) { this.ust = []; this.is = []; this.yuvalar = []; for (const p of planlar) this.kur(p, ebeveyn, once, v, true); }
  kur(p, eb, once, v, ustte) {
    let n;
    if (p.eger) {
      n = document.createComment(''); let dal = null;
      eb.insertBefore(n, once);
      this.is.push((w) => { const d = !!al(w, p.eger); if (d && !dal) dal = new Dal(p.cocuk, n.parentNode, n, w); else if (!d && dal) { dal.sil(); dal = null; } else if (dal) dal.yaz(w); });
      this.is.at(-1)(v); if (ustte) this.ust.push(n); this.altlar = [...(this.altlar || []), () => dal && dal.sil()];
      return;
    }
    if ('ham' in p) {
      n = document.createTextNode(p.metin ? '' : p.ham);
      if (p.metin) { let e; const f = (w) => { const y = String(dol(p.metin, w)); if (y !== e) n.data = e = y; }; f(v); this.is.push(f); }
    } else {
      n = document.importNode(p.on, false);
      const elle = p.olay.some(([ad]) => ad === 'pointerdown');      // pedal, STOP / START: basmayı kendi izler
      for (const [ad, yol] of p.olay) {
        const f = (e) => { const g = al(uyg.V, yol); if (g) g(e); };
        if (ad === 'click' && !elle) { const b = ikinciParmak(f); n.addEventListener('click', b); n.addEventListener('pointerup', b); } else n.addEventListener(ad, f);
      }
      for (const c of p.cocuk) this.kur(c, n, null, v, false);
      for (const [ad, q] of p.oz) { let e; const f = (w) => { const y = renkle(String(dol(q, w))); if (y === e) return; e = y; if (ad === 'value') n.value = y; else n.setAttribute(ad, y); }; f(v); this.is.push(f); }
      if (p.yuva) { this.yuvalar.push(p.yuva); uyg.yuvaKur(p.yuva, n); }
    }
    eb.insertBefore(n, once); if (ustte) this.ust.push(n);
  }
  yaz(v) { for (const f of this.is) f(v); }
  sil() { for (const f of this.altlar || []) f(); for (const y of this.yuvalar) uyg.yuvaSok(y); for (const n of this.ust) n.remove(); }
}

/* ---------- Ekrana oturma: görünen alan (adres çubuğu hariç) ölçülür, dikey / yatay kendiliğinden seçilir ---------- */
const YER = { W: 390, H: 844, z: 1, yatay: false };
function olc() {
  const w = kok.clientWidth, h = kok.clientHeight; if (!w || !h) return false;
  const yatay = w > h * 1.08;
  // Kısa ekranda (adres çubuğu açık) bütün düzen en çok %6 küçülür; kalan darlığı araç sahnesi karşılar, tuşlar küçülmez
  let z = yatay ? kis(Math.min(h / 390, w / 844), 0.5, 1.4) : Math.min(w / 390, h / 660, 1.35);
  if (!yatay && h / z < 740) z = Math.max(z * 0.94, h / 740);
  Object.assign(YER, { W: w / z, H: h / z, z, yatay, en: w, boy: h });
  return true;
}

/* ---------- Uygulama ---------- */
const POZ = { acilis: 0, kopuk: 0, ortulu: 0, ana: 0, surus: 16, kamera: 16, park: 24, isik: 4, sarj: 12, tani: 24, ayar: 4 };
const KR = AYAR.karakter || [], TIT = new Titresim();   // karakter tablosu: pi/karakter.py (uret.py sayfaya koyar)
const PARCA = [[185, 145], [200, 47], [196, 246], [178, 182], [222, 137], [198, 204]];   // surus-tani.js KARTLAR sırası; numaraların yeri parca.py'de
const DESTE = { surus: 1, kamera: 1, park: 1 }, SAYFA = { ana: 1, isik: 1, sarj: 1, tani: 1, ayar: 1 };
/* Büyük aracın duruşlarında (BUYUK) görünen dörtlü köşeleri, 400 × 300 çizimde; arkası ya da önü görünmeyen duruşta iki köşe */
/* Her duruşta aracın amber köşeleri: [sol yanı, sağ yanı] */
const KOSE = { 0: ['M170 164L217 158', 'M15 137L28 148'], 4: ['M80 155L109 151', 'M24 150L34 153'], 12: ['M250 170H267', 'M370 138L384 134'], 16: ['M65 198L79 204', 'M321 204L335 198'], 24: ['M124 50L150 29M122 258L139 269', 'M250 29L276 50M261 269L278 258'] };
const RES = (ad) => `${AYAR.taban}gorsel/${ad}.webp`, BUYUK = {};
for (const k of [0, 4, 12, 16, 24]) { BUYUK[k] = {}; for (const l of ['govde', 'far', 'beyaz', 'kirmizi', 'stop']) BUYUK[k][l] = RES(`b${k}_${l}`); }
const EFEKT = ['auto', 'solid', 'breath', 'chase'];

class Uygulama {
  constructor() {
    this.saat = new Set(); this.kayit = new Kayitlar(this, DEMO); this.ozet = new OzetEkrani(this); this.kumanda = new Kumanda(this, DEMO); this.pin = new SurusPini(this); this.kumanda.kolVar = () => TIT.kol() !== 'yok' || (this.arka.veri.titresim?.kol || 'yok') !== 'yok'; this.cozum = new Cozum(this); this.nobet = new Nobet(this); this.tut = {}; this.dip = new Dip(); this.turboda = false; this.tus = new Set(); this.dok = { g: 0, d: 0 }; this.yuva = {}; this.V = {}; this.iz = { d: 0, v: 0, is: 0 };
    this.state = { ekran: 'acilis', k: 0, duruk: true, ortu: 0, on: !DEMO, dur: false, mode: 1, g: 0, d: 0, far: true, isik: true, asistan: true, basi: 0, kam: 'on', pip: false, efekt: 0, zb: true, zk: true, parlak: 100, sarj: false, sinir: 2, karakter: 'normal', titresim: 2, krAcik: false, sec: -1, sekme: 0, aSek: 1, rontgen: true, flas: null, olay: '', kamDurum: 'bos', kamOran: 0, saniye: 0 };
    this.konfor = new Konfor(this); this.olcumler = new Olcumler(this); this.cekimler = new Cekimler(this); this.dinamik = new Dinamik(this); this.saha = new Saha(this); this.gosterge = new Gosterge(); this.ayna = new Ayna(); this.onGoz = new OnGoz((m, sure) => this.soyle(m, sure));
  }
  setState(x) { Object.assign(this.state, x); if (!this.q) { this.q = true; queueMicrotask(() => { this.q = false; this.ciz(); }); } }
  /* Yol çizgisi parmağa sıçramaz: direksiyonu kritik sönümlü yayla izler ve her ekran karesinde çizilir. Yalnız çizim; araca giden komut gecikmez. */
  yolIzle() {
    const Z = this.iz; if (Z.is || (Math.abs(this.state.d - Z.d) < 0.002 && Math.abs(Z.v) < 0.01)) return;
    let son = 0;
    const tik = (t) => {
      let dt = son ? Math.min(0.05, (t - son) / 1000) : 1 / 60; son = t; const h = this.state.ekran === 'kamera' ? this.state.d : null;
      if (h === null) { Z.d = this.state.d; Z.v = 0; Z.is = 0; return; }
      const w = 13, e = Math.exp(-w * dt), f = Z.d - h, k = (Z.v + w * f) * dt; Z.d = h + (f + k) * e; Z.v = (Z.v - w * k) * e;
      if (Math.abs(Z.d - h) < 0.002 && Math.abs(Z.v) < 0.01) { Z.d = h; Z.v = 0; Z.is = 0; } else Z.is = requestAnimationFrame(tik);
      this.setState({});
    };
    Z.is = requestAnimationFrame(tik);
  }
  ciz() { this.yolIzle(); this.V = this.degerler(); if (this.dal) this.dal.yaz(this.V); this.esle(); }
  /* Büyük araç, köşe simgesi ve Neon aynı anda yanıp sönsün: hepsi sayfanın saatine bağlanır */
  esle() {
    const D = this.V.dort, iz = D.v || D.sol || D.sag ? [D.v, D.sol, D.sag, this.state.ekran, this.state.duruk, YER.yatay].join() : ''; if (iz === this.esIz) return; this.esIz = iz; const y = D.sag - D.sol; if (y !== this.sinY) { this.sinY = y; this.sinT = performance.now(); } sesKur(y && this.V.gs.ses ? this.sinT : null, () => TIT.cal('sinyal'));
    if (iz) requestAnimationFrame(() => { for (const a of kok.getAnimations?.({ subtree: true }) || []) if (['dortlu', 'sinyal'].includes(a.animationName)) a.startTime = a.animationName === 'sinyal' ? this.sinT : 0; });
  }
  yerles() {
    const y = YER.yatay; if (!olc()) return;
    if (!this.dal || y !== YER.yatay) { if (this.dal) this.dal.sil(); this.birak(); this.V = this.degerler(); this.dal = new Dal(PLAN[YER.yatay ? 'yatay' : 'dikey'], kok, null, this.V); } else this.ciz();
    this.arka.boyut?.();
  }
  az() { return AZ.matches; }
  /* Dörtlü şeridi (dortlu.js) ve altına inen bildirimler. Başlıkla araç arasına, yatay sürüşte en üste sığar; ayna varsa onun altına iner.
     ek: şerit yüzünden bildirimlerin kaç birim aşağı kayacağı */
  dortluYer(var_, Y, deste, cam, solX) {
    if (!var_) { if (this.dortIz) { this.dortIz = ''; delete document.documentElement.dataset.dortlu; } return { ek: 0 }; }
    const z = YER.z, en = Math.min(YER.W * z - 32, Y ? 360 : 420), ust = cam ? (this.ayna.yer.Y + this.ayna.yer.H + 6) * z : (Y && deste ? 6 : 50) * z, alt = ust / z + 44 / z + 4, ek = Math.max(0, alt - (cam ? this.ayna.yer.Y + this.ayna.yer.H + 6 : 54));
    const L = { 'dortlu-ust': ust, 'dortlu-x': Y && !deste ? solX * z + 15 : (YER.W * z - en) / 2, 'dortlu-en': en }, iz = Object.values(L).map((x) => x.toFixed(1)).join();
    if (iz !== this.dortIz) { this.dortIz = iz; document.documentElement.dataset.dortlu = ''; for (const k in L) document.documentElement.style.setProperty(`--${k}`, `${L[k].toFixed(1)}px`); }
    return { ek };
  }
  /* Neon görünümünün çizeri yalnız seçilince iner; inemezse ekran Sakin gibi kalır ve bir kez söylenir */
  neonYukle() {
    if (this.neonT) return; this.neonT = true;
    import('./surus-neon.js').then((m) => { this.neon = new m.Neon(() => this.neonVeri()); this.setState({}); }, () => this.soyle('Neon görünümü yüklenemedi, sayfayı yenile', 3200));
  }
  neonVeri() {
    const s = this.state, A = this.arka.veri, T = this.arka.son, V = this.V, c = this.arka.cizgi, kilit = s.dur || !s.on;
    return { az: this.az(), olcek: YER.z, hiz: A.hiz, d: s.ekran === 'kamera' ? this.iz.d : s.d, kam: s.kam, goster: !!V.izVar && !V.izGec, kilit, oranKare: c?.kare || 16 / 9, cizgi: c ? { ...c, gaz: T?.throttle || 0, kis: T?.steerScale ?? null } : undefined, engel: V.neonEngel, ters: V.neonArka,
      far: s.on && (s.far || A.selektor), kirmizi: V.L.kirmizi > 0, stop: V.L.stop > 0.5, dortlu: !!A.dortlu, sinyal: V.dort.sag - V.dort.sol, sinT: this.sinT, geri: V.vites === 'R', oran: kilit ? 0 : Math.min(1, Math.abs(A.hiz) / 19.1) };
  }
  sonra(ms, f) { const i = setTimeout(() => { this.saat.delete(i); f(); }, ms); this.saat.add(i); return i; }
  kos(ad, sure, f, son, hep) { cancelAnimationFrame(this[ad]); if ((this.az() && !hep) || sure <= 0) { f(1); if (son) son(); return; } const t0 = performance.now(); const adim = (t) => { const p = kis((t - t0) / sure, 0, 1); f(p); if (p < 1) this[ad] = requestAnimationFrame(adim); else if (son) son(); }; this[ad] = requestAnimationFrame(adim); }
  don(h) { const b = this.state.k; if (b === h) { this.setState({ duruk: true }); return; } this.setState({ duruk: false }); this.kos('r1', 260 + Math.abs(h - b) * 26, (p) => { const y = p < 0.5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p); this.setState({ k: Math.round(b + (h - b) * y) }); }, () => this.setState({ k: h, duruk: true })); }
  birak() { this.tut = {}; this.dok = { g: 0, d: 0 }; this.tus.clear(); cancelAnimationFrame(this.r3); this.state.basi = 0; this.konfor.birakildi(); }
  git(e) {
    e = ekranSec(this.arka.g, e);
    const ilk = this.state.ekran !== e; if (!ilk) return;
    this.konfor.gecis = !!DESTE[e]; this.birak(); this.konfor.gecis = false; const once = this.state.ekran;
    this.setState({ ekran: e, g: 0, d: 0, sec: -1, krAcik: false, ...(e === 'tani' ? { rontgen: false, sekme: 0 } : {}) });
    this.don(POZ[e]); if (e === 'tani') this.sonra(this.az() ? 0 : 620, () => this.setState({ rontgen: true }));
    if (DESTE[e]) this.ozet.kapat(); else if (DESTE[once] && e === 'ana') this.ozet.bitti('cikis');
    this.arka.ekran?.(e, once);
  }
  soyle(m, ms = 2200) { clearTimeout(this.so); this.setState({ olay: m }); this.so = setTimeout(() => this.setState({ olay: '' }), ms); }
  /* START: örtüyü kaldırır ya da duran motoru yeniden açar */
  basla(arac) {                                                          // arac: aracı başka ekran uyandırdı
    if (!arac && this.arka.g.surus && this.arka.hatirlat?.(() => this.basla())) return;
    const s = this.state; this.setState({ basi: 0 }); this.ozet.kapat(); if (this.pin.gerek) return this.pin.sor(() => this.basla());
    if (s.ekran !== 'ortulu') { this.arka.kilit(false); this.setState({ dur: false }); return; }
    tamEkran(); uyanikKal(); this.arka.guc(true);
    if (!this.arka.g.tam) { this.setState({ on: true, dur: false, aciliyor: false, ortu: 17, ekran: 'ana' }); return; }      // örtü yalnız Zifyr'in çizimidir
    this.setState({ aciliyor: true, on: true, dur: false, flas: { far: 0, beyaz: 0, kirmizi: 0, stop: 0 } });
    this.kos('r2', this.arka.g.tam ? 1500 : 300, (p) => this.setState({ ortu: Math.min(17, Math.round(p * 17)) }), () => {
      const f = (o) => this.setState({ flas: { far: 0, beyaz: 0, kirmizi: 0, stop: 0, ...o } });
      f({ stop: 1 }); this.sonra(170, () => f({ stop: 1, kirmizi: 1 })); this.sonra(340, () => f({ stop: 1, kirmizi: 1, beyaz: 1 }));
      this.sonra(520, () => { this.setState({ flas: null, aciliyor: false, ekran: 'ana' }); this.arka.ekran?.('ana', 'ortulu'); });
    });
  }
  /* "Kilitli" yazısını araç doğrulayınca arka açar (surus-dur.js) */
  durdur() { this.arka.kilit(true); this.birak(); this.setState({ g: 0, d: 0 }); }
  ort(gonder = true) { this.ozet.bitti('kapat'); if (gonder) this.arka.guc(false); this.birak(); this.setState({ ekran: 'ortulu', on: false, aciliyor: true, ortu: 17, g: 0, d: 0, sarj: DEMO ? false : this.state.sarj }); this.don(0); this.kos('r2', 1300, (p) => this.setState({ ortu: Math.max(0, Math.round(17 - p * 17)) }), () => this.setState({ aciliyor: false })); }
  bul() { const f = (v) => this.setState({ flas: v }), a = { far: 1, beyaz: 1, kirmizi: 1, stop: 1 }, z = { far: 0, beyaz: 0, kirmizi: 0, stop: 0 }; this.arka.bul?.(); f(z); [a, z, a, z, a].forEach((v, i) => this.sonra(180 * (i + 1), () => f(v))); this.sonra(1150, () => f(null)); }
  ayar(k, v) { if (AYAR_OZ[k] && !this.arka.g.oz[AYAR_OZ[k]]) return; this.setState({ [k]: v }); this.arka.ayar(k, v); }
  /* Dil yalnız bu telefonundur (dil.js): sayfa yenilenmez, araca bir şey gitmez */
  async dilSec(d) { const [oldu, kaldi] = await ZDIL.sec(d); this.setState({}); if (!oldu) this.soyle('Dil yüklenemedi, bağlantını kontrol et', 3200); else if (!kaldi) this.soyle('Tarayıcı saklamaya izin vermiyor, bu oturumda geçerli', 3200); }
  karakterKaydir(yon) { if (!this.arka.g.oz.karakter) return; const i = KR.findIndex((x) => x.id === this.state.karakter), y = KR[(i + yon + KR.length) % KR.length]; this.ayar('karakter', y.id); this.soyle(`Sürüş karakteri: ${y.ad}`); }
  /* Sürüş karakteri ve titreşim: Araç sayfası, sürüş ekranındaki seçici ve Sürüş ayarı sayfası aynı değerleri kullanır */
  /* Seçili sürüş karakterinin hız sınırı (km/sa) ya da undefined: hız modunun sayısı bunu aşmaz */
  karakterUst() { const id = this.state.karakter; return (this.arka.veri.karakter || []).find((x) => x.id === id)?.ust ?? KR.find((x) => x.id === id)?.ust; }
  /* Sürüş modu düğmesi (surus-mod.js): dokun, sıradaki; basılı tut, hepsi */
  modlar() { const oz = this.arka.g.oz; return modListesi(oz.hiz_kipleri, oz.karakter ? KR : []); }
  modSec(x, soyle) {
    const s = this.state; if (!x) return;
    if (x.karakter && x.karakter !== s.karakter) this.ayar('karakter', x.karakter); if (x.kademe !== null && x.kademe !== s.mode) this.ayar('mode', x.kademe);
    this.setState({ krAcik: false });
    if (x.kademe === SPOR && this.arka.g.oz.turbo && !this.dipDendi && DOKUN) { this.dipDendi = true; this.soyle('Turbo için gazı sonuna kadar itip tut', 3200); } else if (soyle) this.soyle(this.modSoz(x), 1600);
  }
  modHiz(x, turboda) {
    const A = this.arka.veri, ust = Object.fromEntries(KR.map((k) => [k.id, (A.karakter || []).find((q) => q.id === k.id)?.ust ?? k.ust ?? undefined]));
    return enCok(x, { kmh: A.modKmh, turbo: A.modKmhTurbo, ust, turboda, kademe: this.state.mode });
  }
  modSoz(x) { const n = this.modHiz(x); return n == null ? x.ad : `${x.ad}, en çok ${n} km/sa`; }
  modDeger() {
    const s = this.state, L = this.modlar(); if (!L.length) return { kapali: false, acik: false, degil: true, o: [], c: [] };
    const bu = bulunan(L, s.mode, s.karakter), t = this.turboda && this.arka.g.oz.turbo, simdi = { ...bu, kademe: bu.kademe === null ? null : s.mode }, n = this.modHiz(simdi, t), uc = bu.id === `k${bu.kademe}`;
    const sec = (x) => { if (!this.modYeni) this.modSec(x); };
    return { kapali: !s.krAcik, degil: !s.krAcik, acik: s.krAcik, ad: t ? 'Turbo' : bu.ad, r: t ? '#ff7468' : '#fff', soz: this.modSoz(simdi), hiz: n == null ? '' : `en çok ${n} km/sa`, simge: !uc, yol: KR_YOL[bu.karakter] || KR_YOL.normal, kademe: uc, c: [0, 1, 2].map((i) => (i === s.mode ? RED : '#3a4049')),
      tap: () => { clearTimeout(this.modT); if (this.modUzun) { this.modUzun = false; return; } this.modSec(siradaki(L, bu)); },
      down: () => { this.modUzun = false; clearTimeout(this.modT); this.modT = setTimeout(() => { this.modUzun = this.modYeni = true; navigator.vibrate?.(15); addEventListener('pointerdown', () => { this.modYeni = false; }, { capture: true, once: true }); this.setState({ krAcik: true }); }, 450); }, up: () => clearTimeout(this.modT),
      o: Array.from({ length: 6 }, (_, i) => { const x = L[i]; if (!x) return { v: false }; const on = x === bu, y = on ? simdi : x, h = this.modHiz(y); return { v: true, on, ad: x.ad, soz: this.modSoz(y), hiz: h == null ? '' : `${h} km/sa`, c: on ? '#fff' : '#c9ced6', l: on ? RED : '#2a2f36', tap: () => sec(x) }; }) };
  }
  /* Tek görünüm düğmesi: bu araçta olanların sıradaki */
  gorunumDeger(e) {
    const g = this.arka.g, L = [['surus', g.gosterge, 'Gösterge'], ['kamera', g.kamera, 'Kamera'], ['park', g.park, 'Park']].filter((x) => x[1]), i = Math.max(0, L.findIndex(([k]) => e[k]));
    return { gosterge: !!e.surus, kamera: !!e.kamera, park: !!e.park, ad: L[i]?.[2] || '', tap: () => this.git(L[(i + 1) % L.length][0]) };
  }
  karakterDeger(sec) {
    const s = this.state, A = this.arka.veri, wh = Object.fromEntries((A.karakter || []).map((x) => [x.id, x])), pi = A.titresim?.kol || 'yok', tel = TIT.kol(), var_ = pi === 'var' || tel === 'var';
    const o = KR.map((x) => { const u = wh[x.id]?.ust ?? x.ust, w = wh[x.id]?.wh, on = s.karakter === x.id; return { ...sec(on, () => { this.ayar('karakter', x.id); this.setState({ krAcik: false }); }), ad: x.ad, yol: KR_YOL[x.id] || KR_YOL.normal, not: x.not + (u && this.arka.g.oz.hiz_olcumu ? `, en çok ${Math.floor(u)} km/sa` : ''), wh: w == null ? '' : `${tr(w)} Wh/km`, z: on ? RED : 'none', k: on ? RED : '#6b737e' }; });
    const bu = o[KR.findIndex((x) => x.id === s.karakter)] || o[0] || {};
    return { o, ad: bu.ad, yol: bu.yol, not: bu.not, acik: s.krAcik, kapali: !s.krAcik, ac: () => this.setState({ krAcik: true }), kapat: () => this.setState({ krAcik: false }), git: () => { this.setState({ aSek: this.kumanda.d?.profiller.length ? 0 : 1 }); this.git('ayar'); },
      olcum: !this.arka.g.oz.hiz_olcumu || !this.arka.g.oz.pil ? '' : o.some((x) => x.wh) ? 'Tüketim, bu araçta ölçülen değerdir.' : DEMO ? 'Tüketim yalnız gerçek araçta ölçülür.' : 'Tüketim, araç 200 m gidince burada görünür.',
      tit: [0, 1, 2, 3].map((i) => sec(s.titresim === i, () => this.ayar('titresim', i))), titYazi: var_ ? 'Bağlı kol destekliyor' : pi === 'desteksiz' || tel === 'desteksiz' ? 'Bu kolda desteklenmiyor' : 'Oyun kolu bağlı değil', titVar: var_ && s.titresim > 0,
      dene: () => { this.soyle('Titreşim denemesi'); TIT.cal('kayma'); if (pi === 'var') this.arka.titresimDene?.(); } };
  }
  /* Engel titreşimi çalarken ekranda da yazar */
  engelYazi() { const t = this.arka.veri.titresim; return t && t.engel != null && this.state.titresim && (t.kaynak === 'pad' ? t.kol : TIT.kol()) === 'var' ? `Engel ${t.engelCm} cm` : ''; }
  pad(k) {
    const cift = k === 'cift', eks = cift ? ['g', 'd'] : [k];      // cift: tek el düzeninde gaz ve direksiyon aynı kumandada
    const oku = (e) => { const r = e.currentTarget.getBoundingClientRect(); if (cift) { this.ham = 1 - 2 * (e.clientY - r.top) / r.height; this.dok.g = cubuk(this.ham); this.dok.d = cubuk(2 * (e.clientX - r.left) / r.width - 1); return; } const q = k === 'g' ? 1 - 2 * (e.clientY - r.top) / r.height : 2 * (e.clientX - r.left) / r.width - 1; if (k === 'g') this.ham = q; this.dok[k] = kis(q * 1.25, -1, 1); };
    const engel = () => { const s = this.state; if (k === 'd') return; if (s.dur) this.soyle('Önce START’ı basılı tut'); else if (this.pin.gerek) { this.birak(); this.pin.sor(); } else if (this.arka.veri.servis) this.soyle('Bakım modu açık, gaz kapalı'); else if (this.arka.veri.engel) this.soyle(this.arka.veri.engel); };
    return { down: (e) => { this.tut[k] = true; for (const x of eks) this.tut[x] = true; try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } oku(e); engel(); }, move: (e) => { if (this.tut[k]) oku(e); }, up: () => { this.tut[k] = false; for (const x of eks) { this.tut[x] = false; this.dok[x] = 0; } } };
  }
  /* Giriş: dokunma, oyun kolu, klavye (bu sırayla). Klavye yumuşak yükselir. */
  giris(dt) {
    const T = this.tus, var_ = (...k) => k.some((x) => T.has(x)), kol = kolOku(this);
    if (!!kol !== !!this.kumanda.kolda) this.kumanda.kolDegisti(!!kol);
    let g = (var_('KeyW', 'ArrowUp') ? 1 : 0) - (var_('KeyS', 'ArrowDown') ? 1 : 0), d = (var_('KeyD', 'ArrowRight') ? 1 : 0) - (var_('KeyA', 'ArrowLeft') ? 1 : 0), hizli = 0;
    if (kol && Math.abs(kol.g) + Math.abs(kol.d) > 0.02) { g = kol.g; d = kol.d; hizli = 1; }
    if (this.tut.g || this.tut.d) { g = this.dok.g; d = this.dok.d; hizli = 1; }
    if (!kol && (this.tut.cift || (!this.tut.d && !d))) { const y = this.konfor.direk(g !== 0); if (y !== null) { d = y; hizli = 1; } }      // telefonu eğerek; dokunma, kol ve klavye üstün
    const s = this.state, kapali = !!this.kayit.pencere || !!this.kumanda.liste || !DESTE[s.ekran] || s.dur || !s.on || !this.arka.g.surus || !!this.arka.durma?.bekler; if (kapali) g = d = 0;
    const yak = (a, b, v) => (hizli || !b ? b : a + kis(b - a, -v * dt, v * dt));
    // Turbo kalıcı değildir: gazın sonu (yalnız Spor'da), Shift ya da koldaki düğme basılıyken
    const dip = this.dip.adim(this.tut.g ? this.ham : null, !kapali && s.mode === SPOR && s.karakter === 'normal' && !!this.arka.g.oz.turbo, performance.now() / 1000), turbo = dip || var_('ShiftLeft', 'ShiftRight') || !!kol?.turbo;
    if (turbo !== this.turboda) { this.turboda = turbo; if (dip) navigator.vibrate?.(20); this.setState({}); }
    return { g: yak(s.g, g, 3.4), d: yak(s.d, d, 5), turbo };
  }
  yuvaKur(ad, el) { this.yuva[ad] = el; if (ad.startsWith('neon')) this.neon?.yer(ad, el); if (ad === 'kayit') this.kayit.yer(el); if (ad === 'profil') this.kumanda.yer(el); if (ad === 'ufuk') ufukKur(el, () => this.arka.veri?.tani?.park); if (ad === 'ozellik') ozellikCiz(el, this.arka.arac); this.arka.yuva?.(ad, el); }
  yuvaSok(ad) { delete this.yuva[ad]; if (ad === 'kayit') this.kayit.yer(null); if (ad === 'profil') this.kumanda.yer(null); this.arka.yuva?.(ad, null); }

  degerler() {
    const s = this.state, E = s.ekran, g = this.arka.g, oz = g.oz, A = this.arka.veri, Y = YER.yatay, K = YER.H - (Y ? 390 : 844), kapali = s.dur || !s.on;
    const e = {}; for (const x in POZ) e[x] = E === x;
    const v = Math.abs(A.hiz), geri = (s.g < -0.02 || A.hiz < -0.15) && !kapali, ileri = (s.g > 0.02 || A.hiz > 0.15) && !geri && !kapali, oran = Math.min(1, v / 19.1);
    const git = (x) => () => this.git(x), cev = (k) => () => this.ayar(k, !this.state[k]);
    const parlak = 0.25 + 0.75 * s.parlak / 100, zifiri = s.mode === 2 && e.surus;
    const L = s.flas || (!s.on ? { far: 0, beyaz: 0, kirmizi: 0, stop: 0 } : { far: s.far || A.selektor ? 1 : 0.35, beyaz: s.isik && s.zb && !zifiri ? parlak : 0, kirmizi: s.isik && s.zk ? parlak : 0, stop: geri || A.fren || (DESTE[E] && !ileri) ? 1 : 0.4 });
    const fxv = (g) => ['none', 'none', 'nefes 2.6s ease-in-out infinite', `akis 1.5s ease-in-out ${g}s infinite`][e.isik && s.isik ? Math.max(0, s.efekt) : 0];
    const sec = (on, tap) => ({ on, tap, c: on ? '#fff' : '#a0a7b1', l: on ? RED : '#2a2f36' });
    const dug = (k, on = s[k], tap = cev(k)) => ({ on, tap, c: on ? '#fff' : '#a0a7b1', l: on ? RED : '#3a4049', f: on ? 'drop-shadow(0 0 5px rgb(255 59 47 / .6))' : 'none', tr: on ? RED : '#2a2f36', kn: on ? 'var(--ust)' : '#8b939e', x: on ? 20 : 0 });
    const uz = A.uz, m1 = (...i) => Math.min(...i.map((q) => uz[q] ?? 999)), onde = A.onde ?? m1(0, 1, 2, 3), arkada = A.arkada ?? m1(8, 9, 10, 11), yakin = geri ? arkada : onde, kor = A.kor[geri ? 1 : 0];
    const cm = (n) => (n > 150 ? '150+' : String(Math.round(n))), ren = (c) => (c < 40 ? RED : c < 80 ? '#ff8a80' : '#c9ced6');
    // Sensör çizgisi: 1,5 m menzilin tamamında yaklaştıkça grimsiden kırmızıya döner ve kalınlaşır (renk tek başına bilgi taşımaz)
    const yakinlik = (c) => (c == null ? 0 : kis((150 - c) / 125, 0.06, 1));
    const ton = (t) => { const [a, b, u] = t < 0.55 ? ['#c9ced6', '#ff8a80', t / 0.55] : ['#ff8a80', RED, Math.min(1, (t - 0.55) / 0.3)]; return `color-mix(in srgb, ${b} ${Math.round(u * 100)}%, ${a})`; };
    // park yayları
    const nokta = (a, r) => { const t = a * Math.PI / 180, c = Math.cos(t), q = Math.sin(t), p = 0.62; return [200 + Math.sign(q) * Math.abs(q) ** p * (80 + r), 152 - Math.sign(c) * Math.abs(c) ** p * (142 + r * 0.92)]; };
    const yay = (a, b, r) => [0, 1, 2, 3].map((i) => nokta(a + (b - a) * i / 3, r)).map((q, i) => (i ? 'L' : 'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('');
    const pk = e.park ? ACI.flatMap((a, i) => [0, 1, 2].map((n) => { const y = (uz[i] ?? 999) < [40, 80, 150][n]; return { d: yay(a[0], a[1], 14 + n * 13), r: y ? ton(yakinlik(uz[i])) : '#3a4049', w: y ? (3 + 4.5 * yakinlik(uz[i])).toFixed(1) : 3, o: uz[i] === null && A.bozuk[i] ? 0.25 : y ? 1 : 0.7 }; })) : BOS36;
    const sn = SN.map((d, i) => ({ d, r: A.bozuk[i] ? '#22262c' : uz[i] == null ? '#6b737e' : ton(yakinlik(uz[i])), w: Math.round(12 + 40 * yakinlik(uz[i])) }));
    // START / STOP halkası
    const T = 26, halka = (a, b) => { let q = ''; for (let i = a; i < b; i++) { const x = (i / T) * 2 * Math.PI, y = x + 0.13; q += `M${(80 * Math.sin(x)).toFixed(1)} ${(-80 * Math.cos(x)).toFixed(1)}L${(94 * Math.sin(y)).toFixed(1)} ${(-94 * Math.cos(y)).toFixed(1)}`; } return q || 'M0 0'; };
    const baslat = e.ortulu || s.dur, dolu = baslat && !s.aciliyor ? Math.round(s.basi * T) : T;
    const m = { yazi: baslat ? 'START' : 'STOP', alt: s.aciliyor ? (s.on ? 'uyanıyor' : 'örtülüyor') : 'basılı tut', etiket: baslat ? 'Motoru başlat, basılı tut' : 'Motoru durdur', sonuk: halka(dolu, T), yanik: halka(0, dolu), bas: 1 - s.basi * 0.06, ic: s.aciliyor ? '#4a1410' : '#b3221a',
      down: () => { if (s.aciliyor) return; if (!baslat) { this.durdur(); return; } this.kos('r3', 800, (p) => this.setState({ basi: p }), () => this.basla(), true);      // basılı tutma güvenliktir: az hareket ayarında da sürer
      },
      up: () => { const b = this.state.basi; if (b > 0 && b < 1) { cancelAnimationFrame(this.r3); this.setState({ basi: 0 }); if (b < 0.6) this.soyle('START’ı basılı tut'); } },
      click: (ev) => { if (ev.detail === 0 && !s.aciliyor) { if (baslat) this.basla(); else this.durdur(); } } };
    const sahne = g.tam || e.surus || e.park;                      // Zifyr'in çizimi başka araçta görünmez; park yayları her araçta bu sahnededir
    // sahnenin yeri: kalan yüksekliğe göre
    const deste = !!DESTE[E] && g.surus, sayfa = !!SAYFA[E], k = s.k, buyut = s.sec >= 0 ? PARCA[s.sec] : null;
    let katT, sag = 1, solX = 0, sagX = 0, sagY = 0;
    if (!Y) {
      const yer = deste ? 418 : 300, f = e.ortulu ? kis((470 + K) / 420, 0.4, 1) : kis((yer + K) / yer, 0.3, 1), fazla = Math.max(0, K) * (sayfa ? 0.55 : 0.4);
      katT = `translateY(${fazla.toFixed(1)}px) scale(${f.toFixed(3)})`;
    } else {
      sag = kis(Math.min((YER.H - 16) / 392, (YER.W - 390 - 40) / 390), 0.86, 1.3); const top = 390 + 24 + 390 * sag; solX = Math.max(8, (YER.W - top) / 2); sagX = solX + 390 + 24; sagY = Math.max(8, (YER.H - 392 * sag) / 2);
      if (deste) katT = `scale(${kis((300 + K) / 300, 0.5, 1.9).toFixed(3)})`;
      else { const yk = YER.H - (e.ortulu ? 60 : 146), f = kis(yk / 300, 0.4, e.ortulu ? Math.min(1.5, (solX + 195) / 208) : 1.15); katT = `translateY(${(e.ortulu ? (YER.H - 300 * f) / 2 - 34 : 18 + (yk - 300 * f) / 2).toFixed(1)}px) scale(${f.toFixed(3)})`; }
    }
    // Açık temada araç koyu bir vitrinde durur (görseller siyah zeminde çizildi); yazılar ve sayılar açık zemindedir
    const vYer = () => {
      if (e.acilis || e.kopuk || e.kamera || !sahne) return 'display: none';
      if (!Y) { const b = { ortulu: 462, ana: 356, surus: 288, park: 400, isik: 342, sarj: 342, tani: 380, ayar: 380 }[E], f = kis((418 + K) / 418, 0.3, 1); return `left: 0; right: 0; top: -1200px; height: 1200px; transform: translateY(${(e.surus ? Math.max(0, K) * 0.4 + 52 + (b - 52) * f : b + K).toFixed(1)}px); clip-path: polygon(0 0, 100% 0, 100% calc(100% - 18px), 88% calc(100% - 5px), 72% 100%, 28% 100%, 12% calc(100% - 5px), 0 calc(100% - 18px))`; }
      if (!deste) return `left: 0; top: 0; width: ${(sagX - 8).toFixed(1)}px; height: ${YER.H.toFixed(1)}px; clip-path: polygon(0 0, 100% 0, calc(100% - 24px) 100%, 0 100%)`;
      const f = kis((300 + K) / 300, 0.5, 1.9), en = (e.park ? 226 : 440) * f, alt = 34 + (e.park ? 292 : 192) * f; return `left: ${((YER.W - en) / 2).toFixed(1)}px; top: 54px; width: ${en.toFixed(1)}px; height: ${(alt - 54).toFixed(1)}px; clip-path: polygon(0 0, 100% 0, 100% calc(100% - 26px), calc(100% - 40px) 100%, 40px 100%, 0 calc(100% - 26px))`;
    };
    const ST = Y ? { surus: `translate(${s.d * 10}px, -40px) scale(.72)`, park: 'translateY(-1px) scale(.7)', tani: buyut ? `translate(${(200 - buyut[0]) * 1.6}px, ${(150 - buyut[1]) * 1.6}px) scale(1.6)` : 'translateY(-14px) scale(.9)' }
      : { ortulu: 'translateY(92px) scale(1.03)', ana: 'translateY(16px)', surus: `translate(${s.d * 12}px, -12px) scale(.86) rotate(${s.d * 1.5}deg)`, kamera: 'scale(.86)', park: `translateY(${A.dortlu ? 52 : 40}px) scale(.9)`, isik: 'translateY(4px)', ayar: 'translateY(4px)', sarj: 'translateY(4px)', tani: buyut ? `translate(${(200 - buyut[0]) * 0.975 * 1.9}px, ${(s.sec === 2 ? 92 : 40) + (150 - buyut[1]) * 0.975 * 1.9}px) scale(1.9)` : 'translateY(26px) scale(1.06)' };
    const kamera = (y) => ({ on: s.kam === y, tap: () => { this.setState({ kam: y, pip: false }); this.arka.kamera?.(); }, c: s.kam === y ? '#fff' : '#c9ced6', b: s.kam === y ? '#b3221a' : 'rgb(5 6 8 / .78)' });
    const [GW, GH, DW, DH] = Y ? [112, 176, 150, 120] : [118, 196, 122, 128], gy = s.g * (GH / 2 - 20), dx = s.d * (DW / 2 - 16);
    const T9 = A.tani, sat = (q) => q && { ...q, ac: q.uy ? '#ff8a80' : '#a0a7b1', dc: q.uy ? '#ff8a80' : q.de === 'Tamam' || /\d/.test(q.de) ? '#eef1f5' : '#a0a7b1' };
    // Yazısız düğmeler basınca ne yaptıklarını bir kez söyler; araç reddederse onun sözü üste yazılır
    const soyler = (k) => dug(k, s[k], () => { if (deste || e.ana) this.soyle(DUGME_SOZ[k][+!s[k]], 1400); this.ayar(k, !this.state[k]); });
    const satir = (i) => { const q = T9.kart[i]; return { v: q.v !== false, ad: q.ad, dc: q.uy ? '#ff8a80' : q.de === 'Veri yok' ? '#a0a7b1' : '#eef1f5', tap: () => this.setState({ sec: this.state.sec === i ? -1 : i }), on: s.sec === i, nb: q.uy ? '#c4231a' : s.sec === i ? '#59616c' : '#20242a', cr: q.uy ? '#ff3b2f' : s.sec === i ? '#eef1f5' : '#6a727d', nr: q.uy ? '#c4231a' : '#2a2f36', nc: q.uy ? 'var(--ust)' : '#eef1f5', ac: q.uy ? '#ff8a80' : '#a0a7b1', alt: q.alt, de: q.de }; };
    const kamH = g.izle ? YER.H - 192 : 462 + K, kare = this.arka.cizgi?.kare || 16 / 9, kY = this.kamYer = kareYeri(Y, YER.W, Y ? YER.H : kamH, kare); if (g.izle && !Y) kY.y = Math.max(52, (kamH + 52 - kY.h) / 2);
    const kamKutu = g.tam ? kamH : g.izle ? YER.H : kY.y + kY.h;      // sade ekranda görüntü kutusu görüntüyle biter
    const gec = s.kam === 'on' && this.arka.son?.asistan?.engelGec?.yol, gecV = gec?.length > 2, iz = e.kamera && !s.pip && g.surus ? gecV ? kacisIzi(gec, kare, this.arka.cizgi) : izler(s.kam, this.iz.d, kare, this.arka.cizgi && { ...this.arka.cizgi, gaz: this.arka.son?.throttle || 0, kis: this.arka.son?.steerScale ?? null }) : IZ0, kd = this.arka.kameraDurum?.() || {}; if (!oz.dikiz_ayna || !this.ayna.acik) kd.pip = false; const tn = e.kamera && this.gosterge.secim === 'neon' && !!this.neon && !!kd.bekle && !kd.tekrar && !!this.arka.hello?.sim;      // Neon, benzetim ve kamera yok: çizilmiş tünel, aynaları da çizilir
    const yanlar = tn ? { sol: true, sag: true } : oz.yan_ayna ? this.arka.yanlar?.() || null : null;
    const gs = DEMO ? { v: false } : kip(this.konfor.k, oz);
    const cam = tn ? this.ayna.acik : !!kd.pip && !kd.bekle, uzakD = this.arka.son?.steer || 0, dy = this.ayna.deger({ yatay: Y, W: YER.W, H: YER.H, yanlar: tn || (e.kamera && !kd.bekle) ? yanlar : null, cam: cam && e.kamera, arkada: s.kam === 'on' && !s.pip, duz: s.kam === 'on' && !s.pip && !geri && !kapali, d: Math.abs(s.d) > Math.abs(uzakD) ? s.d : uzakD, sinyal: gs.ayna ? gs.yon : 0, kor: gs.kor, A: deste && s.on ? A.arka : null, az: this.az(), kare, mercek: (this.arka.cizgi?.K || KAM)[(s.kam === 'on') !== !!(DEMO && s.pip) ? 'arka' : 'on'] || KAM.arka, an: performance.now() / 1000,
      sec: (on, k) => sec(on, () => { if (!this.ayna.sec(k)) this.soyle('Tarayıcı saklamaya izin vermiyor, bu oturumda geçerli', 3200); this.setState({}); }) });
    dy.ayar = (g.ikiKam && oz.dikiz_ayna) || !!yanlar; if (yanlar) dy.not = YAN_NOT[this.ayna.secim];
    if (this.ayna.donus.aday || dy.surer || (dy.yan && Math.abs(s.d) < 0.35)) { clearTimeout(this.aynaT); this.aynaT = setTimeout(() => this.setState({}), 150); }      // parmak dururken de süre dolsun
    const pil = pilYaz(A.pil || {}), kyd = this.kayit.durum;
    const gc = this.arka.gecikme?.gosterge(e.kamera && !kd.bekle ? s.kam : null) || {};
    const uy = T9.uyari, sekme = (i) => ({ ...sec(s.sekme === i, () => this.setState({ sekme: i })) });
    const sessiz = (k) => ({ ...soyler(k), sc: s[k] ? '#d5d9df' : '#7d8590', sl: s[k] ? '#c9ced6' : 'none' });
    const kr = this.karakterDeger(sec), km = this.kumanda.deger(sec);
    // Sürüş ayarı sekmeleri: yalnız var olanlar; seçili sekme bu araçta yoksa ilki
    const aVar = [oz.karakter, oz.karakter, g.surus, true], aSec = aVar[s.aSek] ? s.aSek : aVar.indexOf(true), sekVar = [true, T9.sens, true, oz.kara_kutu], buArac = !DEMO && !!this.arka.arac?.ozellik, detay = s.sec === BU_ARAC ? { ad: g.ad, de: '', dc: '#d5d9df', s: [] } : null;
    const tusVar = oz.far || oz.isik_efektleri || oz.otomatik_fren || g.seg, sd = (x) => g.sade && x;
    if (this.gosterge.secim === 'neon' && g.surus) this.neonYukle();
    this.gosterge.hiz(v, g.surus && !s.dur && s.on); const vites = geri ? 'R' : ileri ? 'D' : kapali && v < 0.3 ? 'P' : 'N', go = this.gosterge.deger({ cizer: !!this.neon && e.kamera, oran, geri, vites, tur: this.arka.son?.isaret?.tur, sec: (on, k) => sec(on, () => { if (!this.gosterge.sec(k)) this.soyle('Tarayıcı saklamaya izin vermiyor, bu oturumda geçerli', 3200); this.setState({}); }) });
    tema.koyuTut(go.gece && deste && s.on); document.body.toggleAttribute('data-stop', !!this.arka.durma?.bekler);
    const engel = (i) => { const c = i ? arkada : onde; return !A.kor[i] && c != null && c < 150 ? c : null; }, bakis = s.kam === 'on' ? 0 : 1, engK = engel(bakis);      // bakılan yöndeki engel, cm
    const yon = A.dortlu || kapali ? 0 : DEMO ? (Math.abs(s.d) >= 0.35 ? Math.sign(s.d) : 0) : A.sinyal || 0;      // dörtlü sinyalin üstündedir (pi/dortlu.py)
    const dortY = this.dortluYer(!!A.dortlu, Y, deste, cam && e.kamera, solX); if (dortY.ek) dy.olayT = `translateY(${(parseFloat(dy.olayT.slice(11)) + dortY.ek).toFixed(1)}px)`;
    const tunel = tn && !!go.neon, aynaAlt = tunel && cam ? this.ayna.yer.Y + this.ayna.yer.H + 8 : 20;
    return { g: { ...g, notV: !!g.not, ayrintili: g.tam, kamerasiz: !g.kamera, hizsiz: !oz.hiz_olcumu },
      oz, ta: { sayfa: g.tam && sayfa, ...Object.fromEntries(Object.keys(e).map((x) => [x, g.tam && e[x]])) },
      sd: { ...Object.fromEntries(Object.keys(e).map((x) => [x, sd(e[x])])), deste: sd(deste), bos: Y ? '8px' : '26px', boy: ((YER.H - 24) / sag).toFixed(1), ust: (e.kamera ? kY.y + kY.h + 8 : 420 + K).toFixed(1), iz: (kY.y + kY.h - 28).toFixed(1), kamSec: g.ikiKam && !kd.pip, sira: !e.park, vites: e.kamera || (e.surus && oz.hiz_olcumu), hizY: e.kamera, pilAlt: oz.sarj ? A.sarjYazi : pil.sure || '', surer: sd(sayfa) && g.surus, izler: g.izle && (sayfa || (e.kamera && !Y)), sahne: sd(sayfa) && Y, modlar: sd(deste) && (oz.hiz_kipleri || oz.karakter), tuslar: sd(deste) && !(s.krAcik && !Y) && tusVar },
      iz: { v: g.izle && e.kamera, foto: g.oz.foto }, nK: sec(e.kamera, git('kamera')), nY: sec(e.ayar, git('ayar')), fotolar: () => this.konfor.ac('foto'),
      hv: Array.from({ length: 6 }, (_, i) => ({ v: i < g.hucre, de: A.huc[i] == null ? '—' : `${tr(A.huc[i], 2)} V` })),
      bu: { v: buArac, tap: () => this.setState({ sec: BU_ARAC }), ad: g.ad, say: buArac ? `${dokum(this.arka.arac).sayi} özellik` : '' },
      kf: { ...this.konfor.deger(), ust: [96 + (dortY.ek && 4), 52 + dortY.ek], ...((o) => o && { olcum: o })(carpmaSerit(A.dortlu ? null : A.carpma) || this.onGoz.serit(Y) || this.saha.serit() || this.olcumler.serit() || this.cekimler.serit() || this.dinamik.serit()) }, ol: this.olcumler.deger(), dn: this.dinamik.deger(), sa: this.saha.deger(), og: this.onGoz.deger(!!e.kamera && s.kam === 'on' && !s.pip && !kd.bekle, dug, (m) => this.arka.gonder?.(m), Y), se: this.arka.ses?.deger(dug, g.oz.yaris_muhendisi, g.oz.viraj_kocu), dz: { ...duzen(Y, this.konfor.duzen, s.g, s.d), ...(this.kumanda.kolda && { iki: false, tek: false }) }, ko: this.kumanda.rehberDeger(Y, this.konfor.duzen, s.dur || !s.on), pdC: this.pad('cift'), izYak: !DEMO && !this.arka.son?.sonarGorus?.acik && !(this.arka.cizgi?.kalibre || this.arka.cizgi?.K[s.kam]?.kalibre), e, deste, sayfa, m, L, pk, sn, K: K.toFixed(1), yan: Math.max(0, (YER.W - 390) / 2).toFixed(1), kamH: kamKutu.toFixed(1), kamKare: `left: ${kY.x.toFixed(1)}px; width: ${kY.w.toFixed(1)}px; top: ${kY.y.toFixed(1)}px; height: ${kY.h.toFixed(1)}px`, katT, ustT: katT, katG: this.az() ? 'none' : 'transform .45s cubic-bezier(.2,.8,.2,1)', ekT: `width: ${YER.W.toFixed(1)}px; height: ${YER.H.toFixed(1)}px; transform: scale(${YER.z.toFixed(4)})`,
      solX: solX.toFixed(1), sagX: sagX.toFixed(1), sagY: sagY.toFixed(1), sagS: sag.toFixed(3), sagW: (390 * sag).toFixed(1), shX: deste ? (YER.W / 2 - 200).toFixed(1) : (solX - 5).toFixed(1), taniZ: Y ? 'none' : '#060708',
      navU: Y ? 0 : 400, navS: Y ? 390 : 790, sahneVar: !e.kamera && !e.acilis && !e.kopuk && sahne, altHiz: (e.surus || e.kamera) && g.surus, altKam: e.kamera && g.surus,
      gs: { ...gs, v: gs.v && (Y ? (e.surus || e.kamera) : deste), sol: gs.v && yon < 0, sag: gs.v && yon > 0 }, izKes: DEMO ? kesik(dy.y, kY) : 'none', go, dy, yanMini: yanlar && this.ayna.acik ? (Y ? yanYeri(Y, YER.W, YER.H, 'sag', 1).W + 14 : 58) : 58, yanHata: { sol: () => this.arka.yanKes('sol'), sag: () => this.arka.yanKes('sag') }, hiz: tr(v), pct: A.pct == null ? '—' : `%${A.pct}`, pctUst: e.surus || A.pct == null ? '' : `%${A.pct}`, pil, pilSerit: pil.uy && !!s.on && (deste || sayfa) && !s.sarj, voltSure: [A.volt == null ? '' : `${tr(A.volt, 2)} V`, pil.sure].filter(Boolean).join(', '), pctSure: A.pct == null ? '—' : [`%${A.pct}`, pil.sure].filter(Boolean).join(', '), sakAd: kyd?.kaydediyor ? 'Kaydediyor' : 'Sakla', sakC: kyd?.kaydediyor ? RED : '#8b939e', sakVar: (deste || (g.izle && e.kamera)) && !!kyd, sakla: () => this.kayit.sakla(), volt: A.volt == null ? '' : `${tr(A.volt, 2)} V`, isikDaha: () => this.isikSayfa?.(), garaj: this.arka.son?.isik?.ad || A.garaj, hazir: s.dur ? 'Kilitli' : A.hazir, pilDolu: `0 0 ${A.pct ?? 0} 100`, huc: [0, 1, 2].map((i) => (A.huc[i] == null ? '—' : `${tr(A.huc[i], 2)} V`)), acYazi: DEMO ? 'Araç hazırlanıyor' : 'Araca bağlanıyor',
      ipucu: s.aciliyor ? '' : IPUCU, olay: this.arka.durma?.yazi || s.olay || (A.servis && deste ? 'Bakım modu, gaz kapalı' : (deste && A.kenar) || this.engelYazi()), kn: A.carpma ? { var: true, kotu: true, yazi: 'Çarpma sonrası kontrol bekliyor. Sürüş, kontrol temiz çıkınca açılır.', tap: () => location.assign('/carpma') } : kontrolYaz(A, s, () => this.git('tani')), bk: bakimYaz(A, g.surus), kr: { ...kr, sag: km.ad || kr.not }, km, gc: { ...gc, uyari: this.arka.durma?.uyari || (deste && s.on && !this.arka.koruma?.baglantiSeridi ? gc.uyari : '') }, skK: Y && e.surus ? 'koyu' : '', vS: vYer(), dK: e.kamera ? 'koyu kmr' : '', dKv: e.kamera ? '; --orta5: var(--pasif)' : '', kartK: DEMO || kd.kart ? 'koyu' : '', temaAd: tema.acik ? 'Koyu görünüme geç' : 'Güneş için açık görünüme geç', temaTap: () => tema.degis(), dl: ['tr', 'en'].map((k) => sec(ZDIL.dil === k, () => this.dilSec(k))), tm: TEMALAR.map(([k]) => sec(tema.secim === k, () => { if (!tema.sec(k)) this.soyle('Tarayıcı saklamaya izin vermiyor, bu oturumda geçerli', 3200); })), ...Object.fromEntries([0, 1, 2, 3].map((i) => [`a${i}`, ({ ...sec(aSec === i, () => this.setState({ aSek: i })), v: aVar[i] })])), onde: A.kor[0] ? 'Ölçüm yok' : onde > 150 ? 'Boş' : `${cm(onde)} cm`,
      gaz: this.pad('g'), dir: this.pad('d'), b: BUYUK[k] || BUYUK[0], duruk: s.duruk && !!BUYUK[k], ustte: s.duruk && k === 24 && e.tani, rontgen: s.rontgen ? 'inset(0 0 0 0)' : 'inset(0 0 100% 0)',
      sx: -(k % 5) * 100 + '%', sy: -Math.floor(k / 5) * 100 + '%', ortuVar: e.ortulu && s.ortu < 17, ortuDuruk: s.ortu === 0, ox: -(Math.max(0, s.ortu - 1) % 4) * 100 + '%', oy: -Math.floor(Math.max(0, s.ortu - 1) / 4) * 100 + '%',
      sahneT: ST[E] || 'none', sahneO: e.acilis || e.kopuk || e.kamera ? 0 : e.surus && go.gece ? 0.4 : 1, sahneG: e.surus && s.surur ? 'transform .12s ease-out, opacity .25s ease-out' : 'transform .45s cubic-bezier(.2,.8,.2,1), opacity .25s ease-out', ters: buyut ? 0.6 : 1, aracAd: e.ortulu && s.ortu < 17 ? 'Zifyr, kırmızı örtünün altında' : 'Zifyr',
      fx: { far: fxv(0), beyaz: fxv(0.25), kirmizi: fxv(0.5), stop: 'none' }, yolVar: e.surus && v > 0.2, yolO: (-(A.mesafe * 60) % 60).toFixed(1),
      dort: { v: !!A.dortlu, sol: yon < 0, sag: yon > 0, dSol: KOSE[k]?.[0] || '', dSag: KOSE[k]?.[1] || '' }, dortEk: dortY.ek, tunelU: (aynaAlt + (A.dortlu && (Y || cam) ? 46 : 0)).toFixed(1), mn: { far: s.on && (s.far || A.selektor) ? '#fff' : '#59616c', fin: L.kirmizi > 0 ? RED : '#4a1a16', stop: L.stop > 0.5 ? RED : '#7a241d' }, cv: [0, 1, 2, 3, 4].map((i) => (!kapali && oran * 5 > i + 0.05 ? (geri ? RED : '#fff') : '#3f464f')),
      kOn: kamera('on'), kArka: kamera('arka'), izVar: e.kamera && g.surus && !s.pip && !kd.bekle, izG: gecV || (!go.neon && s.kam === 'arka') ? 1 : go.neon ? 0 : 0.55, izGec: gecV, neonEngel: engK, neonArka: engel(1 - bakis), izR: s.kam === 'arka' ? RED : '#fff', izY: iz[0], izO: iz[1], izU: iz[2],
      tunel, tunelY: engK == null || engK >= 40 ? 'Benzetim: yol çizimdir' : s.kam === 'on' ? 'Önünde engel var, geri al' : 'Arkanda engel var, ileri al', kamBekle: !!kd.bekle && !tunel, kamYazi: kd.yazi || '', kamOran: kd.oran || '', kamTekrar: kd.tekrar, yayin: kd.yayin || '', yayinT: this.arka.ayna(s.kam), yayin2T: this.arka.ayna(s.kam === 'on' ? 'arka' : 'on'), yayin2: kd.yayin2 || '', yayinHata: kd.hata, kamAd: s.kam === 'on' ? 'Ön kamera' : 'Arka kamera', kartYayin: kd.kart || '', kartYok: !!kd.kartYok,
      pipVar: cam, pipTap: () => this.arka.pipTap(), pipAd: DEMO ? (s.pip ? 'Araç kamerasını büyüt' : 'Aracın dışarıdan görüntüsünü büyüt') : s.kam === 'on' ? 'Arka kamerayı büyüt' : 'Ön kamerayı büyüt',
      cizgi: geri ? RED : '#fff', cizgiP: geri || s.mode === 2 ? 'rgb(255 59 47 / .9)' : 'rgb(205 222 255 / .6)', dolu: `0 ${50 - oran * 50} ${oran * 100} 100`, vites, vP: vites === 'P' ? '#fff' : '#7d8590', vR: geri ? '#ff7468' : '#7d8590', vN: vites === 'N' ? '#fff' : '#7d8590', vD: ileri ? '#fff' : '#7d8590',
      gazY: GH / 2 - gy, gazYol: `M${GW / 2} ${GH / 2}V${GH / 2 - gy}`, gazR: s.g < 0 ? RED : '#ffffff', gazP: s.g < 0 ? 'rgb(255 59 47 / .7)' : 'rgb(210 225 255 / .6)', dirX: DW / 2 + dx, dirYol: `M${DW / 2} ${DH / 2}H${DW / 2 + dx}`, pedO: kapali ? 0.35 : 1,
      durum: s.dur && g.surus ? 'Kilitli' : A.durum, kilitYay: s.dur ? 'M6.5 9V6.5a3.5 3.5 0 0 1 7 0V9' : 'M6.5 9V6.5a3.5 3.5 0 0 1 6.8-1.2', kq: dug('dur', s.dur, () => (s.dur ? this.basla() : this.durdur())),
      yakin: kor ? '—' : cm(yakin), yakinYer: (kor ? 'ölçülmüyor, ' : yakin > 150 ? 'cm boş ' : 'cm ') + (geri ? 'arkada' : 'önde'), yakinC: !kor && yakin < 40 ? '#ff7468' : '#eef1f5', nob: { ...this.nobet.dugme(), v: oz.nobet }, bul: () => this.bul(), ortBas: () => this.ort(), yeniden: () => this.arka.yeniden?.(), kp: { v: g.surus, down: () => this.durdur(), click: (ev) => { if (ev.detail === 0) this.durdur(); } },
      gAna: git('ana'), gSurus: git('surus'), gKamera: git('kamera'), gPark: git('park'), nA: sec(e.ana || e.ayar, git('ana')), nI: sec(e.isik, git('isik')), nS: sec(e.sarj, git('sarj')), nT: sec(e.tani, git('tani')),
      md: this.modDeger(), gr: this.gorunumDeger(e), td: { v: deste && !!oz.turbo && s.mode === SPOR && s.karakter === 'normal', c: this.turboda ? RED : '#59616c' }, far: sessiz('far'), isik: sessiz('isik'), asistan: sessiz('asistan'), dl: dug('dl', A.dortluElle, () => this.konfor.dortluCevir()), zb: dug('zb'), zk: dug('zk'),
      f0: sec(s.efekt === 0, () => this.ayar('efekt', 0)), f1: sec(s.efekt === 1, () => this.ayar('efekt', 1)), f2: sec(s.efekt === 2, () => this.ayar('efekt', 2)), f3: sec(s.efekt === 3, () => this.ayar('efekt', 3)), parlak: s.parlak, parlakDeg: (ev) => this.ayar('parlak', +ev.target.value),
      sin: A.sinirlar.map((x) => `%${x}`), l0: sec(s.sinir === 0, () => this.ayar('sinir', 0)), l1: sec(s.sinir === 1, () => this.ayar('sinir', 1)), l2: sec(s.sinir === 2, () => this.ayar('sinir', 2)), sarjDug: A.sarjDug, sarjVar: A.sarjVar, sarjTap: cev('sarj'), haberVar: !!A.haberVar, haber: { on: !!A.haber, ad: A.haber ? 'Haber verilecek' : 'Bitince haber ver', tap: () => { this.arka.haber?.tikla(); this.arka.veri.haber = this.arka.haber?.acik; this.setState({}); } }, sarjBtn: s.sarj ? 'Şarjı durdur' : 'Şarjı başlat', sarjAlt: A.sarjYazi, sarjZ: s.sarj ? '#20242a' : '#c4231a', sarjC: s.sarj ? '#fff' : 'var(--ust)', sarjFx: s.sarj ? 'nefes 1.6s ease-in-out infinite' : 'none',
      ...(T9.kart[6] ? { t6: satir(6) } : {}), t0: satir(0), t1: satir(1), t2: satir(2), t3: satir(3), t4: satir(4), t5: satir(5),
      tn: { canVar: T9.canVar !== false, bu: s.sec === BU_ARAC, liste: s.sec < 0, kart: s.sec < 0 && s.sekme === 0, sens: s.sec < 0 && s.sekme === 1, ariza: s.sec < 0 && s.sekme === 2, kayit: s.sec < 0 && s.sekme === 3, detay: s.sec >= 0, satirlar: s.sec >= 0 && s.sec !== BU_ARAC, geri: () => this.setState({ sec: -1 }), can: { ...sat(T9.can), dc: T9.can.uy && T9.can.de === 'Kesik' ? '#ff8a80' : '#d5d9df' }, kilit: T9.kilit, acil: T9.acil, acilTap: () => this.arka.acilKaldir?.(), eksik: T9.eksik, esc: T9.esc, escTap: () => { this.arka.escDene?.(); this.soyle('Motor sürücüsü yeniden açılıyor'); }, yok: !T9.kod.some((q) => !q.gecmis), sil: T9.gecmis, silTap: () => { this.arka.kodSil(); this.soyle('Geçmiş kodlar silindi'); }, fazla: T9.kod.length > 16 ? `${T9.kod.length - 16} kod daha var` : '' },
      b0: sekme(0), b1: { ...sekme(1), v: sekVar[1] !== false }, b3: { ...sekme(3), v: sekVar[3] }, b2: { ...sekme(2), ...(uy && s.sekme !== 2 ? { c: '#ff8a80' } : {}), ad: uy ? `Arızalar ${uy}` : 'Arızalar' }, sv: dug('servis', !!A.servis, () => { this.arka.servis(!A.servis); this.setState({}); }),
      dt: detay || (s.sec >= 0 ? { ad: T9.kart[s.sec].ad, de: T9.kart[s.sec].de, dc: T9.kart[s.sec].uy ? '#ff8a80' : '#d5d9df', s: T9.kart[s.sec].satir.map(sat) } : BOSDT), cz: T9.cihaz.map(sat), kz: T9.kod.map((q) => { const id = this.kayit.kodunKaydi(q.kod); const o = { ...q, ac: q.uy ? '#ff8a80' : '#a0a7b1', kay: !!id, kayTap: () => this.kayit.ac(id) }; return { ...o, coz: () => this.cozum.ac(o) }; }),
      pg: T9.grup || [true, true, true], ps: T9.park.map((q) => ({ v: q.de !== 'Takılı değil' || g.tam, ad: q.ad, de: q.de, c: q.uy ? '#ff8a80' : q.bos || !q.var ? '#a0a7b1' : '#eef1f5' })) };
  }
}
const ACI = [[-34, -19], [-16, -1.5], [1.5, 16], [19, 34], [-80, -52], [-126, -98], [98, 126], [52, 80], [-161, -146], [-178.5, -164], [164, 178.5], [146, 161]];
const BOSDT = { s: [] }, BU_ARAC = 7;
/* Tanılama → Bu araç: nesi var, nesi yok ve hangi parça takılınca açılır */
function ozellikCiz(el, arac) {
  if (!el || !arac) return;
  const D = dokum(arac), n = (ad, m, ...ic) => { const e = document.createElement(ad); if (m) e.textContent = m; e.append(...ic); return e; }, satir = (a, b) => n('div', '', n('dt', a), n('dd', b));
  el.className = 'ozl'; el.replaceChildren(n('h2', 'Açık'), n('dl', '', ...D.acik.map(([a, l]) => satir(a, l.join(', ')))), ...(D.kapali.length ? [n('h2', 'Eksik parça ve açacağı özellikler'), n('dl', '', ...D.kapali.map(([p, l]) => satir(p.charAt(0).toLocaleUpperCase('tr') + p.slice(1), l.join(', '))))] : []));
}
/* Açılış kontrolünün tek satırı ve Tanılama'daki bakım satırı (pi/acilis.py, pi/bakim.py) */
function kontrolYaz(A, s, git) {
  const k = A.acilis; if (!k || s.aciliyor) return { var: false };
  const kotu = k.durum === 'uyari' || k.durum === 'engel';
  return { var: true, bakiyor: k.durum === 'bakiliyor', iyi: !kotu, kotu, tap: git, yazi: kotu ? `${k.yazi}. ${k.ne}${k.diger ? ` (${k.diger} uyarı daha)` : ''}` : k.durum === 'hazir' && k.sim ? 'Hazır (benzetim)' : k.yazi };
}
function bakimYaz(A, surus) { const b = A.bakim; return { not: surus ? 'Yapılacak işler, ayarlar, parça sınaması' : 'Yapılacak işler ve araç ayarları', var: !!b, ad: b?.ad || '', alt: b?.diger ? `${b.diger} iş daha yaklaştı` : '', ac: '#a0a7b1', de: b?.yazi || '', dc: b?.geldi ? '#ff8a80' : '#eef1f5', mod: A.servis ? 'Mod açık' : '', mc: '#ff8a80' }; }
const BOS36 = Array.from({ length: 36 }, () => ({ d: 'M0 0', r: '#000', w: 3, o: 0 })), IZ0 = ['M0 0', 'M0 0', 'M0 0'];
const SN = ACI.map(([a, b]) => { const n = (t0) => { const t = t0 * Math.PI / 180, c = Math.cos(t), q = Math.sin(t), p = 0.62; return [200 + Math.sign(q) * Math.abs(q) ** p * 92.5, 152 - Math.sign(c) * Math.abs(c) ** p * 153.8]; }; return [0, 1, 2, 3].map((i) => n(a + (b - a) * i / 3)).map((q, i) => (i ? 'L' : 'M') + ((q[0] - 200) * 4.1 + 337).toFixed(0) + ' ' + ((q[1] - 152) * 4.05 + 590).toFixed(0)).join(''); });

/* ---------- Tam ekran, ekranı açık tutma, oyun kolu ---------- */
let tamDendi = false;
function tamEkran() {
  const d = document.documentElement;
  if (!DOKUN || document.fullscreenElement || !d.requestFullscreen || matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches) return;
  if (navigator.userActivation && !navigator.userActivation.isActive) return;      // basılı tutarken tarayıcı izin vermez ve konsola hata yazar; sıradaki dokunuşta denenir
  tamDendi = true;
  d.requestFullscreen({ navigationUI: 'hide' }).catch(() => {});
}
async function uyanikKal() { try { await navigator.wakeLock?.request('screen'); } catch { /* güvenli bağlam yoksa olmaz */ } }
addEventListener('pointerup', () => { if (!tamDendi) tamEkran(); });
const IOS = /iP(hone|ad|od)/.test(navigator.userAgent), CUBUKSUZ = matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || navigator.standalone;
const IPUCU = IOS && !CUBUKSUZ ? 'Tam ekran için Paylaş menüsünden Ana Ekrana Ekle’yi seç.' : !DOKUN ? 'Klavyede W A S D ile sürersin, boşluk tuşu motoru durdurur.' : '';

function kolOku(u) {
  if (!isSecureContext || !navigator.getGamepads) return null;
  const hep = [...navigator.getGamepads()].filter(Boolean), p = hep.find((x) => x.mapping === 'standard') || hep[0]; if (!p) { u.kumanda.kolYok(); return null; }
  const b = (i) => p.buttons[i]?.value ?? 0, dz = (x) => (Math.abs(x) < 0.12 ? 0 : (x - Math.sign(x) * 0.12) / 0.88);
  const turbo = u.kumanda.tuslar(p, kisayol);   // tuşların işlevi atanabilir: pi/kol_atama.py
  const tetik = b(7) - b(6), cub = -dz(p.axes[1] ?? 0);
  return { g: Math.abs(tetik) > Math.abs(cub) ? tetik : cub, d: dz(p.axes[0] ?? 0) || dz(p.axes[2] ?? 0), turbo };
}
function kisayol(u, k) {
  const g = u.arka.g; if (g.izle && !['KeyC', 'KeyR', 'KeyF', 'Escape'].includes(k)) return;      // sürülmeyen araçta sürüş tuşu yok
  if (u.kayit.pencere && k !== 'Space') return;                 // kayıt izlenirken oyun kolu ekranı ve aracı değiştirmez; STOP çalışır
  const s = u.state, acik = s.on && !s.aciliyor && s.ekran !== 'acilis' && s.ekran !== 'kopuk';
  if (k === 'Enter') { if (s.aciliyor || !POZOK(s)) return; if (s.ekran === 'ortulu' || s.dur) u.basla(); else u.git('surus'); return; }
  if (k === 'Space' && s.ekran === 'kopuk') { u.durdur(); return; }      // bağlantı yokken de STOP'tur
  if (!acik) return;
  if (DESTE[s.ekran]) u.konfor.kisayol(k); if (['KeyP', 'KeyG'].includes(k) && !g[k === 'KeyP' ? 'park' : 'gosterge']) return;
  if (k === 'Space') { if (!s.dur) u.durdur(); }
  else if (k === 'KeyL') u.ayar('far', !s.far); else if (k === 'KeyY') u.ayar('asistan', !s.asistan);
  else if (k === 'KeyC') { if (!g.kamera) return; if (s.ekran === 'kamera') { if (g.ikiKam || g.tam) u.setState({ kam: s.kam === 'on' ? 'arka' : 'on', pip: false }); u.arka.kamera?.(); } else u.git('kamera'); }
  else if (k === 'KeyR') { if (u.kayit.durum) u.kayit.sakla(); }
  else if (k === 'KeyP') u.git(s.ekran === 'park' ? 'surus' : 'park'); else if (k === 'KeyG') u.git('surus');
  else if (k === 'Escape') { if (s.krAcik) u.setState({ krAcik: false }); else if (s.ekran === 'tani' && s.sec >= 0) u.setState({ sec: -1 }); else if (s.ekran !== g.ev) u.git('ana'); }
  else if (/^Digit[123]$/.test(k)) { if (g.oz.hiz_kipleri) u.modSec(u.modlar()[+k[5] - 1], true); }
  else if (/^Digit[4567]$/.test(k) && g.oz.karakter && KR[+k[5] - 4]) { u.ayar('karakter', KR[+k[5] - 4].id); u.soyle(`Sürüş karakteri: ${KR[+k[5] - 4].ad}`); }
}
const POZOK = (s) => s.ekran !== 'acilis' && s.ekran !== 'kopuk';
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const dugme = e.target.closest?.('button, a, input');
  if (dugme && (e.code === 'Enter' || e.code === 'Space')) return;
  if (e.target.matches?.('input') && e.code.startsWith('Arrow')) return;
  if (!e.repeat) kisayol(uyg, e.code);
  uyg.tus.add(e.code); if (e.code.startsWith('Arrow') || e.code === 'Space') e.preventDefault();
});
addEventListener('keyup', (e) => uyg.tus.delete(e.code));
addEventListener('blur', () => uyg.birak());
document.addEventListener('visibilitychange', () => { if (document.hidden) uyg.birak(); });
addEventListener('contextmenu', (e) => { if (DOKUN) e.preventDefault(); });
addEventListener('gesturestart', (e) => e.preventDefault());

/* ---------- Araç: WebSocket (pi/zifyr.py) ---------- */
const DEMO_KMH = [4, 9, 16], DEMO_TURBO = 4;      // config.json'daki güç sınırlarının karşılığı (deneme sayfası)
const DUGME_SOZ = { far: ['Far kapalı', 'Far açık'], isik: ['Işıklar kapalı', 'Işıklar açık'], asistan: ['Asistan kapalı', 'Asistan açık'] };
/* Sürüş karakterinin simgesi: direksiyon, yaprak, kayan araç, rulo halı */
const KR_YOL = { normal: 'M12 3L19.8 7.5V16.5L12 21L4.2 16.5V7.5ZM4.2 10.5L9.5 11.5L12 9.8L14.5 11.5L19.8 10.5M9.5 11.5L10.5 14.5H13.5L14.5 11.5M12 14.5V21', eco: 'M6 17C3.5 9 10 4.5 20.5 4C20.5 14.5 15.5 20 6 17ZM3.5 21C6 15.5 9.5 12 14.5 9.5', kaygan: 'M5 13V9.5L7.5 4H16.5L19 9.5V13ZM5 9.5H19M8 16C5 17.5 11 19.5 8 21.5M16 16C13 17.5 19 19.5 16 21.5', hali: 'M2.5 19H15A6.5 6.5 0 1 0 8.5 12.5A4 4 0 0 0 16.5 12.5A1.8 1.8 0 0 0 13 12.5' };
const bosVeri = () => ({ hiz: 0, mesafe: 0, pil: null, uz: Array(12).fill(null), bozuk: Array(12).fill(false), onde: null, arkada: null, pct: null, volt: null, huc: [], fren: false, durum: 'Bağlı', hazir: 'Sürüşe hazır', engel: '', birak: false, kor: [false, false], garaj: 'Garajda', modKmh: DEMO ? DEMO_KMH : null, modKmhTurbo: DEMO ? DEMO_KMH.map((x) => x + DEMO_TURBO) : null, sinirlar: [55, 80, 100], sarjDug: false, sarjVar: DEMO, sarjYazi: DEMO ? '' : 'Şarj durumu\nölçülmüyor', servis: false, tani: taniOku({}, null) });
class GercekArac {
  constructor() { this.g = gorunum(null); this.veri = bosVeri(); this.bekle = 500; this.sayac = 0; this.gecikme = new Gecikme((o) => this.gonder(o)); this.koruma = new KorumaEkrani(kok, (o) => this.gonder(o)); this.haber = new Haber(this.koruma); this.durma = new Durdurma({ ws: () => this.gonder({ type: 'lock', on: true }), iste: (signal) => fetch('/api/dur', { method: 'POST', keepalive: true, signal }), oldu: () => { this.dokundu = performance.now(); if (this.son) this.son.locked = true; uyg.setState({ dur: true }); }, degis: () => uyg.setState({}) }); this.ses = new Ses(kok, () => uyg.setState({}), (m, ms) => uyg.soyle(m, ms)); }
  basla() {
    this.baglan(); this.kopukT = setTimeout(() => this.kopuk(), 5000);
    setInterval(() => { if (document.hidden) { this.gecikme.sifirla(); return; } if (this.ws?.readyState === 1) this.gecikme.adim(!!DESTE[uyg.state.ekran]); const i = uyg.giris(0.05); if (i.g !== uyg.state.g || i.d !== uyg.state.d) uyg.setState({ g: i.g, d: i.d, surur: true }); if (this.g.surus) this.gonder({ type: 'drive', t: +i.g.toFixed(3), s: +i.d.toFixed(3), boost: i.turbo, ...this.goz() }); }, 50);   // sekme arkadaysa komut kesilir, araç 0,5 sn içinde durur
  }
  baglan() {
    clearTimeout(this.tk);
    const ws = this.ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    ws.onclose = (e) => { if (this.ws !== ws) return; if (e.code === 4401) { location.replace('/'); return; } this.koruma.koptu(); this.ses.koptu(); this.hello = null; this.ilk = false; this.gecikme.sifirla(); uyg.kumanda.koptu(); uyg.birak(); if (!this.kopukT) this.kopukT = setTimeout(() => this.kopuk(), 900); this.tk = setTimeout(() => this.baglan(), this.bekle); this.bekle = Math.min(this.bekle * 1.6, 4000); };
    ws.onopen = () => { this.bekle = 500; };
    ws.onmessage = (ev) => { const d = JSON.parse(ev.data); if (d.type === 'olc') this.gonder({ type: 'yanki', id: d.id }); else if (d.type === 'hello') { this.hello = d; this.aracOku(d); const c = d.konfor?.cizgi; this.cizgi = c && { K: c, G: d.geometry, expo: d.konfor.expo, azalt: d.konfor.azalt, kare: c.oran, kalibre: c.kalibre }; this.veri.modKmh = d.modeKmh; this.veri.modKmhTurbo = d.modeKmhTurbo; this.sira = d.sonars.map((x) => x.id); this.isikOku(d.leds); this.gonder({ type: 'kumanda', ne: 'oku' }); } else if (d.type === 'pong') this.gecikme.pong(d); else if (d.type === 'kumanda') uyg.kumanda.mesaj(d); else if (d.type === 'tani') uyg.kumanda.tani(d); else if (d.type === 'kol') uyg.kumanda.kolMesaj(d, kisayol); else if (d.type === 'leds') this.isikOku(d.state); else if (d.type === 'telemetry') this.oku(d); else if (d.type === 'uyari') uyg.soyle(d.metin, 3500); else if (d.type === 'konfor') uyg.konfor.cevap(d); };
  }
  /* Bağlantı kopunca hello silinir; araç bilgisi kalır ki ekran Zifyr'in yerleşimine sıçramasın */
  aracOku(d) {
    this.arac = d.arac || null; this.olcu = d; const g = this.g = gorunum(this.arac); this.koruma.izle = this.gecikme.izle = g.izle; this.gecikme.kam = g.oz.on_kamera && g.oz.arka_kamera ? null : { on: g.oz.on_kamera, arka: g.oz.arka_kamera };
    if (!g.oz.on_kamera && g.oz.arka_kamera) uyg.state.kam = 'arka';
  }
  hatirlat(f) { return hatirlat(this.koruma, f); }
  kopuk() { this.kopukT = null; TIT.engel(null); if (this.son && this.g.surus) TIT.cal('koptu'); this.son = null; this.veri.sinyal = 0; uyg.birak(); uyg.setState({ ekran: 'kopuk', g: 0, d: 0, aciliyor: false }); }
  yeniden() { this.bekle = 500; uyg.setState({ ekran: 'acilis' }); clearTimeout(this.kopukT); this.kopukT = setTimeout(() => this.kopuk(), 3000); const e = this.ws; this.baglan(); e?.close(); }
  gonder(o) { if (this.ws?.readyState === 1) this.ws.send(JSON.stringify(o)); }
  isikOku(d) { this.isik = d; const z = d.zones; uyg.setState({ isik: d.power, parlak: Math.round(d.bright * 100), zb: z.hood.on || z.gill.on, zk: z.fin.on || z.sill.on, efekt: EFEKT.indexOf(z.fin.fx) }); }
  isikYaz() {
    const s = uyg.state, d = structuredClone(this.isik); if (!d) return;
    d.power = s.isik; d.bright = s.parlak / 100;
    for (const b of ['hood', 'gill']) d.zones[b].on = s.zb; for (const b of ['fin', 'sill']) d.zones[b].on = s.zk;
    if (s.efekt >= 0) for (const b of ['hood', 'gill', 'fin', 'sill']) d.zones[b].fx = EFEKT[s.efekt];
    d.preset = 'custom'; this.isik = d; clearTimeout(this.ik); this.ik = setTimeout(() => this.gonder({ type: 'leds', state: d }), 80);
  }
  ayar(k, v) {
    this.dokundu = performance.now();
    if (k === 'far') this.gonder({ type: 'head' }); else if (k === 'asistan') { if (this.veri.asistanYok) { uyg.setState({ asistan: false }); uyg.soyle('Park sensörü ölçmüyor, asistan çalışamaz'); } else this.gonder({ type: 'assist' }); } else if (k === 'mode') this.gonder({ type: 'mode', index: v });
    else if (k === 'sinir') this.gonder({ type: 'chargeLimit', pct: this.veri.sinirlar[v] }); else if (k === 'sarj') this.gonder({ type: 'chargeSim', plugged: v });
    else if (k === 'karakter') this.gonder({ type: 'karakter', ad: v }); else if (k === 'titresim') { TIT.siddet = v; this.gonder({ type: 'titresim', siddet: v }); }
    else if (['isik', 'zb', 'zk', 'efekt', 'parlak'].includes(k)) this.isikYaz();
  }
  kilit(v) { this.dokundu = performance.now(); if (v) { this.durma.bas(); return; } this.durma.ac(); this.gonder({ type: 'lock', on: false }); if (this.son) this.son.locked = false; }
  guc(ac) { this.dokundu = performance.now(); if (ac) this.durma.ac(); this.gonder({ type: 'power', on: ac }); if (ac && this.son?.locked) this.kilit(false); }
  ekran(e, once) { const p = this.son?.park; if ((e === 'park' && !p) || (once === 'park' && p)) this.gonder({ type: 'park' }); }
  titresimDene() { this.gonder({ type: 'titresim', dene: true }); }
  bul() { this.gonder({ type: 'konfor', ne: 'bul' }); }
  ayna(y) { return y === 'arka' && !this.cizgi?.K.arka?.ayna ? 'scaleX(-1)' : 'none'; }      // geri görüş ayna gibi: sağdaki engel ekranda da sağda
  servis(v) { this.dokundu = performance.now(); this.veri.servis = v; this.gonder({ type: 'service' }); }
  kodSil() { this.gonder({ type: 'dtcClear' }); } acilKaldir() { this.gonder({ type: 'estopClear' }); } escDene() { this.gonder({ type: 'escRetry' }); }
  pipTap() { uyg.setState({ kam: uyg.state.kam === 'on' ? 'arka' : 'on' }); }
  /* Kamera ekranında hangi kameraya bakılıyor: görüntü donarsa araç gazı keser (pi/koruma.py → Goruntu) */
  goz() { const s = uyg.state, H = this.hello; return s.ekran === 'kamera' && H && (s.kam === 'on' ? H.camera : H.rearCamera) ? { goz: s.kam } : null; }
  /* Yan aynaların yayını; takılı olmayan yan boştur. Kesilen yayının aynası çizilmez, 10 sn sonra yeniden denenir */
  yanlar() { const H = this.hello?.yanKamera; if (!H?.sol && !H?.sag) return null; const o = {}; for (const y of ['sol', 'sag']) o[y] = H[y] && !(performance.now() - (this.yanK?.[y] ?? -1e9) < 1e4) ? `/stream.mjpg?cam=${y}` : ''; return o; }
  yanKes(y) { (this.yanK ||= {})[y] = performance.now(); uyg.setState({}); }
  kameraDurum() {
    const H = this.hello, s = uyg.state, E = s.ekran, yol = (y) => (y === 'on' ? '/stream.mjpg' : '/stream.mjpg?cam=rear'), var_ = (y) => H && (y === 'on' ? H.camera : H.rearCamera), obur = s.kam === 'on' ? 'arka' : 'on';
    const g = this.g, onde = g.oz.on_kamera ? 'on' : 'arka', onizle = E === 'ana' || (g.sade && SAYFA[E] && (YER.yatay || E === 'isik' || E === 'sarj'));
    const o = { kart: onizle && var_(onde) ? yol(onde) : '', kartYok: !!H && !H.camera && !(onde === 'arka' && H.rearCamera) }; if (E !== 'kamera') return o;
    if (!var_(s.kam)) return { ...o, bekle: true, yazi: H?.sim ? (g.izle ? 'Benzetim: kamera yok' : 'Benzetim: kamera yok, sürüş çalışır') : `${s.kam === 'on' ? 'Ön' : 'Arka'} kamera bulunamadı` };
    if (this.kamHata === s.kam) return { ...o, bekle: true, yazi: g.izle ? 'Görüntü kesildi' : 'Görüntü kesildi, gaz kapalı. Kamerasız sürmek için başka ekrana geç', tekrar: () => { this.kamHata = null; uyg.setState({}); } };
    return { ...o, yayin: yol(s.kam), yayin2: yol(obur), pip: var_(obur), hata: () => { this.kamHata = s.kam; uyg.setState({}); } };
  }
  oku(d) {
    const V = this.veri, b = d.battery, z = d.zones, ilk = !this.ilk; this.son = d; this.durma.telemetri(d.locked); clearTimeout(this.kopukT); this.kopukT = null;
    V.hiz = d.speed * 3.6; V.mesafe += Math.abs(d.speed) * 0.2 * Math.sign(d.speed || 1);
    const son = Object.fromEntries(d.sonars.map((x) => [x.id, x]));
    (this.sira || []).forEach((id, i) => { const q = son[id]; V.uz[i] = q?.st === 'near' ? 2 : q?.st === 'ok' && q.d != null ? q.d * 100 : null; V.bozuk[i] = !q || !['ok', 'near', 'clear'].includes(q.st); });
    V.onde = d.frontDist == null ? null : d.frontDist * 100; V.arkada = d.rearDist == null ? null : d.rearDist * 100;
    V.pct = b.pct == null ? null : Math.round(b.pct); V.volt = b.v; V.pil = { dk: b.minLeft, kademe: b.kademe }; uyg.kayit.telemetri(d.kayit); uyg.ozet.veri(d); V.huc = b.cells || []; V.fren = d.stage === 'brake' || d.stage === 'stop';
    V.acilis = d.acilis; V.bakim = d.bakim; V.carpma = d.carpma; V.dortlu = !!d.yardim?.dortlu?.length; V.dortluElle = !!d.yardim?.dortlu?.includes('elle'); V.selektor = !!d.konfor?.selektor; V.sinyal = d.konfor?.sinyal || 0;      // dörtlü şeridinde de Kontrol et var: ikisi üst üste binmez
    uyg.gosterge.ayKarti(d.defter?.kart, (m) => uyg.soyle(m, 4200));
    const g = (y) => d.sonars.filter((q) => (this.hello?.sonars || []).find((h) => h.id === q.id)?.g === y);
    V.kor = ['front', 'rear'].map((y) => { const k = g(y); return !k.some((q) => ['ok', 'near', 'clear'].includes(q.st)); }); V.asistanYok = d.assistState === 'yok';
    const kn = ['on', 'arka'].filter((y) => d.dusme?.[y].kesik).join(); V.kenar = d.dusme?.neden ? buyuk(d.dusme.neden) : '';
    V.engel = d.block ? buyuk(d.block) : ''; V.durum = d.misafir ? (d.misafir === 'suruyor' ? 'Misafir sürüyor' : 'Misafir bağlı') : d.service ? 'Bakım modu' : !d.armed ? 'Motor hazırlanıyor' : d.release ? 'Önce gazı bırak' : d.nobet?.acik ? 'Nöbette' : kn ? 'Kenar, gaz kesik' : d.cap === 'güç kartı akımı yüksek' ? 'Gaz kısıldı' : d.firstRun ? 'İlk deneme' : 'Bağlı';
    V.hazir = d.nobet?.acik ? 'Nöbette' : b.state === 'cutoff' || b.stop ? 'Batarya bitti' : d.block && d.armed ? 'Sürüş kilitli' : b.state === 'low' ? 'Batarya zayıf' : d.firstRun ? 'İlk deneme' : 'Sürüşe hazır';
    if (this.g.izle) { V.durum = d.service ? 'Bakım modu' : 'Bağlı'; V.engel = ''; }
    if (d.release && this.g.surus && !this.birak && DESTE[uyg.state.ekran]) uyg.soyle('Gazı bırak, sonra yeniden bas'); this.birak = d.release;
    const c = d.charge; V.sarjVar = !!c; if (c) { V.sinirlar = c.limits || V.sinirlar; V.sarjYazi = c.text.charAt(0).toLocaleUpperCase('tr') + c.text.slice(1) + (c.a ? `\n${tr(Math.abs(c.a))} A` : ''); }
    V.sarjDug = !!this.hello?.sim && !!z;
    this.koruma.oku(d.koruma); this.haber.oku(d); this.ses.oku(d); V.haberVar = sarjSuruyor(c); V.haber = this.haber.acik;
    V.tani = taniOku(d, this.hello); V.tani.kart.push(this.gecikme.kart()); uyg.cozum.telemetri(V.tani.kod, d.zones?.tur); uyg.nobet.telemetri(d.nobet); if (performance.now() - (this.dokundu || -9e9) > 600) V.servis = !!d.service;
    V.arka = d.arkaGoz; uyg.onGoz.oku(d.onGoz); V.karakter = d.karakter?.liste; V.titresim = d.titresim;
    if (d.titresim) { const pi = d.titresim.kaynak === 'pad', y = TIT.olay(d.titresim, pi); if (y) uyg.soyle(y); TIT.engel(pi ? null : d.titresim.engel); }
    if (d.notice && d.notice !== this.notice) uyg.soyle(d.notice); this.notice = d.notice; dortlu(d.yardim?.dortlu, null, d.carpma, this.koruma.seritYazi);
    uyg.konfor.oku(d.konfor); uyg.olcumler.oku(d.olcumler); uyg.pin.oku(d.surusPin, d.locked); uyg.cekimler.oku(d.cekim); uyg.dinamik.oku(d.dinamik); uyg.saha.oku(d.saha);
    const x = {}, s = uyg.state;
    if (performance.now() - (this.dokundu || -9e9) > 600) { Object.assign(x, { far: d.head, asistan: d.assist && !V.asistanYok, mode: d.mode, dur: d.locked, sarj: c?.state === 'charging' || (V.sarjDug && !!c?.plugged) }); if (c) x.sinir = V.sinirlar.indexOf(c.limit); if (d.karakter) x.karakter = d.karakter.secili; if (d.titresim) x.titresim = TIT.siddet = d.titresim.siddet; }
    if (this.g.izle) {                                                   // sürülmeyen araçta örtü, START ve kilit yok: bağlanınca görüntü açılır
      Object.assign(x, { dur: false, on: true }); if (ilk) { this.ilk = true; Object.assign(x, { ekran: this.g.ev, aciliyor: false, ortu: 17 }); }
      uyg.setState(x); return;
    }
    const kapali = d.power.state === 'off' || d.power.state === 'shut';
    if (ilk) { this.ilk = true; x.aciliyor = false; if (kapali) Object.assign(x, { ekran: 'ortulu', ortu: 0, on: false }); else Object.assign(x, { ekran: 'ana', ortu: 17, on: true }); }
    else if (!s.aciliyor && performance.now() - (this.dokundu || -9e9) > 900) { if (kapali && s.on) uyg.ort(false); else if (!kapali && !s.on && s.ekran === 'ortulu') uyg.basla(true); }
    uyg.setState(x);
  }
}

/* ---------- Deneme: sayfadaki fizik ve test alanı ---------- */
class DenemeArka {
  constructor() { this.g = gorunum(null); this.veri = Object.assign(bosVeri(), { pct: 93, volt: 12.33, huc: [4.11, 4.11, 4.11], durum: 'Deneme sürüşü', garaj: 'Deneme aracı', sarjDug: true }); }
  async basla() {
    const { DenemeAraci, Izleyen } = await import('./surus-demo.js'); this.arac = new DenemeAraci(); this.izleyen = new Izleyen();
    uyg.sonra(uyg.az() ? 300 : 1500, () => uyg.setState({ ekran: 'ortulu' }));
    let son = performance.now(), cizim = 0;
    const tik = (t) => {
      requestAnimationFrame(tik); const dt = Math.min(0.1, (t - son) / 1000); son = t; if (dt <= 0) return;
      const s = uyg.state, A = this.arac, i = uyg.giris(dt), V = this.veri, tavan = (DEMO_KMH[s.mode] + (i.turbo ? DEMO_TURBO : 0)) / 3.6, ust = this.ust = i.g > 0.05 && tavan > this.ust ? Math.min(tavan, this.ust + 2 * dt) : tavan;      // sürerken mod yükselince araçtaki gibi yavaş açılır
      if (DESTE[s.ekran] || A.v) { for (let k = Math.ceil(dt / 0.02), h = dt / k; k--;) A.adim(h, i.g, i.d, s.dur || !s.on || V.servis ? 0 : ust, s.asistan, KR.find((x) => x.id === s.karakter)); this.izleyen.adim(dt, A); V.arka = this.izleyen.gor(A); const ar = V.arka.n[0]?.d; V.hiz = A.v * 3.6; V.mesafe += A.v * dt; V.uz = ar == null ? A.uz : A.uz.map((q, i) => (i === 9 || i === 10 ? Math.min(q ?? 999, ar * 100) : q)); V.fren = A.frende && A.v !== 0; }
      const yak = A.frende && A.yol !== null && Math.abs(A.v) > 0.08; V.titresim = { kol: 'yok', kaynak: 'ws', engel: yak ? aralik(A.yol) : null, engelCm: yak ? Math.round(A.yol * 100) : null }; TIT.engel(V.titresim.engel);
      if (A.olay && A.olay !== this.olay) { this.olay = A.olay; if (A.olay.m === 'Çarptın') TIT.cal('carpma'); if (DESTE[s.ekran]) uyg.soyle(A.olay.m, 1600); }
      if (s.ekran === 'kamera' && this.alan?.hazir && this.yer) this.alan.ciz(A, { yer: s.pip ? null : uyg.kamYer, ana: s.pip ? 'takip' : s.kam, pip: s.pip ? s.kam : s.kam === 'on' ? 'arka' : 'on', pipYeri: this.pipYeri(), yanlar: this.yanYeri(), izleyen: this.izleyen, isik: uyg.V.L, dt });
      const hareket = i.g !== s.g || i.d !== s.d || Math.abs(A.v) > 0.001 || this.vardi || this.izleyen.v > 0.01; this.vardi = Math.abs(A.v) > 0.001;
      if (hareket && (t - cizim > 30 || (!i.g && s.g))) { cizim = t; uyg.setState({ g: i.g, d: i.d, surur: this.vardi }); }
    };
    requestAnimationFrame(tik);
  }
  ayar(k, v) { if (k === 'titresim') TIT.siddet = v; if (k === 'sarj') { clearInterval(this.st); this.sarjYaz(v); } }
  sarjYaz(v) { this.veri.sarjYazi = v ? '5,0 A · 62 W\n4 dk kaldı' : 'Kablo takılı\nŞarj bekliyor'; }
  ayna() { return 'none'; }
  kilit(v) { if (v) uyg.setState({ dur: true }); } guc(ac) { this.veri.servis = false; if (ac) { this.arac.basla(); this.izleyen?.basla(); } }
  tazele() { this.veri.tani = taniOku(denemeTelemetri(this.arac.uz, this.arac.v, uyg.state.sarj), { camera: true, rearCamera: true }); }
  servis(v) { this.veri.servis = v; this.veri.durum = v ? 'Bakım modu' : 'Deneme sürüşü'; } kodSil() {}
  ekran(e) { if (e === 'tani') this.tazele(); if (DESTE[e] && uyg.state.sarj) { uyg.setState({ sarj: false }); this.sarjYaz(false); uyg.soyle('Şarj durdu, sürüş açıldı'); } if (e === 'ana') uyg.sonra(700, () => this.yukle()); if (e === 'kamera') this.yukle(); }
  async yukle() {
    if (this.alan || this.yukleniyor) return; this.yukleniyor = true; this.hata = false; uyg.setState({ kamOran: 4 });
    try { const { Alan } = await import('./surus-alan.js'); const a = new Alan(AYAR); await a.yukle((p) => uyg.setState({ kamOran: Math.round(4 + p * 92) })); this.alan = a; if (this.yer) this.tak(); }
    catch (h) { console.error(h); this.hata = true; }
    this.yukleniyor = false; uyg.setState({});
  }
  yuva(ad, el) { if (ad === 'alan') { this.yer = el; if (el && this.alan) this.tak(); } if (ad === 'pip') { this.pipYer = el; return; } if (ad === 'ysol' || ad === 'ysag') { (this.yanYer ||= {})[ad.slice(1)] = el; return; } if (el) queueMicrotask(() => this.boyut()); }
  tak() { this.yer.append(this.alan.tuval); this.boyut(); }
  boyut() { if (!this.alan || !this.yer) return; const y = this.yer, z = YER.z; if (!y.offsetWidth) return; this.alan.boyut(y.offsetWidth, y.offsetHeight, z); }
  /* Ayna büyürken test alanındaki küçük görüntü de camla birlikte büyür: camın o anki yeri her karede okunur */
  pipYeri() { const b = this.pipYer?.parentNode; if (!b?.isConnected) return null; const r = b.getBoundingClientRect(), y = this.yer.getBoundingClientRect(), z = YER.z; return { x: (r.left - y.left) / z, y: (r.top - y.top) / z, w: r.width / z, h: r.height / z, kes: 9 * r.width / z / b.offsetWidth }; }
  pipTap() { uyg.setState({ pip: !uyg.state.pip }); }
  yanlar() { return { sol: true, sag: true }; } yanKes() {}
  /* Açık yan aynaların o anki yeri: kayarken ve büyürken görüntü camla birlikte gider */
  yanYeri() {
    const z = YER.z, y = this.yer.getBoundingClientRect();
    return ['sol', 'sag'].flatMap((ad) => { const b = this.yanYer?.[ad]?.parentNode; if (!b?.isConnected) return []; const r = b.getBoundingClientRect(); return r.right <= y.left + 1 || r.left >= y.right - 1 ? [] : [{ ad, x: (r.left - y.left) / z, y: (r.top - y.top) / z, w: r.width / z, h: r.height / z, kes: 9 * r.width / z / b.offsetWidth }]; });
  }
  kameraDurum() {
    if (this.hata) return { bekle: true, yazi: 'Test alanı yüklenemedi, bağlantını kontrol et', tekrar: () => this.yukle() };
    if (!this.alan) return { bekle: true, yazi: 'Test alanı yükleniyor', oran: uyg.state.kamOran || 4 };
    return { pip: true };
  }
}

/* Deneme sayfasında ayna tuvalin içindedir, yol çizgisi onun üstünde kalır: açık yan aynanın yeri çizgiden kesilir */
function kesik(y, k) {
  const L = Object.values(y).filter((q) => q.acik).map(({ yer: { X, Y, W, H } }) => { const a = (X - k.x).toFixed(1), b = (Y - k.y).toFixed(1), c = (X + W - k.x).toFixed(1), d = (Y + H - k.y).toFixed(1); return `${a}px ${b}px, ${c}px ${b}px, ${c}px ${d}px, ${a}px ${d}px, ${a}px ${b}px, 0 0`; });
  return L.length ? `polygon(evenodd, 0 0, 100% 0, 100% 100%, 0 100%, 0 0, ${L.join(', ')})` : 'none';
}

const PLAN = Object.fromEntries(['dikey', 'yatay'].map((x) => [x, [...document.getElementById(x).content.childNodes].map(derle).filter(Boolean)]));
const uyg = new Uygulama();
uyg.arka = DEMO ? new DenemeArka() : new GercekArac(); if (DEMO) uyg.arka.sarjYaz(false);
window.__zifyr = uyg;
tema.dinle(() => uyg.setState({})); ZDIL.dinle(() => uyg.setState({}));
new ResizeObserver(() => uyg.yerles()).observe(kok);
uyg.yerles(); uyg.arka.basla();
