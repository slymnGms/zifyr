/* Zifyr sürüş uygulaması. Ekranların çizimi sayfadaki iki şablonda (pi/panel/uret.py), davranışı burada.
   Araçta: WebSocket ile pi/zifyr.py. Tarayıcı denemesinde (window.ZIFYR.demo): surus-demo.js fiziği + surus-alan.js test alanı. */
import { taniOku, denemeTelemetri } from './surus-tani.js';
const AYAR = window.ZIFYR || {}, DEMO = !!AYAR.demo, RED = '#ff3b2f';
const kok = document.getElementById('uyg');
const AZ = matchMedia('(prefers-reduced-motion: reduce)');
const DOKUN = matchMedia('(pointer: coarse)').matches;
const kis = (x, a, b) => Math.max(a, Math.min(b, x));
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');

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
      for (const [ad, yol] of p.olay) n.addEventListener(ad, (e) => { const f = al(uyg.V, yol); if (f) f(e); });
      for (const c of p.cocuk) this.kur(c, n, null, v, false);
      for (const [ad, q] of p.oz) { let e; const f = (w) => { const y = String(dol(q, w)); if (y === e) return; e = y; if (ad === 'value') n.value = y; else n.setAttribute(ad, y); }; f(v); this.is.push(f); }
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
const POZ = { acilis: 0, kopuk: 0, ortulu: 0, ana: 0, surus: 16, kamera: 16, park: 24, isik: 4, sarj: 12, tani: 24 };
const PARCA = [[184, 132], [200, 48], [200, 252], [176, 182], [224, 140], [214, 204]];   // surus-tani.js KARTLAR sırası; numaraların yeri parca.py'de
const DESTE = { surus: 1, kamera: 1, park: 1 }, SAYFA = { ana: 1, isik: 1, sarj: 1, tani: 1 };
const RES = (ad) => `${AYAR.taban}gorsel/${ad}.webp`, BUYUK = {};
for (const k of [0, 4, 12, 16, 24]) { BUYUK[k] = {}; for (const l of ['govde', 'far', 'beyaz', 'kirmizi', 'stop']) BUYUK[k][l] = RES(`b${k}_${l}`); }
const EFEKT = ['auto', 'solid', 'breath', 'chase'];

class Uygulama {
  constructor() {
    this.saat = new Set(); this.tut = {}; this.tus = new Set(); this.dok = { g: 0, d: 0 }; this.yuva = {}; this.V = {}; this.iz = { d: 0, v: 0, is: 0 };
    this.state = { ekran: 'acilis', k: 0, duruk: true, ortu: 0, on: !DEMO, dur: false, mode: 1, g: 0, d: 0, far: true, isik: true, turbo: false, asistan: true, basi: 0, kam: 'on', pip: false, efekt: 0, zb: true, zk: true, parlak: 100, sarj: false, sinir: 2, sec: -1, sekme: 0, rontgen: true, flas: null, olay: '', kamDurum: 'bos', kamOran: 0, saniye: 0 };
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
  ciz() { this.yolIzle(); this.V = this.degerler(); if (this.dal) this.dal.yaz(this.V); }
  yerles() {
    const y = YER.yatay; if (!olc()) return;
    if (!this.dal || y !== YER.yatay) { if (this.dal) this.dal.sil(); this.birak(); this.V = this.degerler(); this.dal = new Dal(PLAN[YER.yatay ? 'yatay' : 'dikey'], kok, null, this.V); } else this.ciz();
    this.arka.boyut?.();
  }
  az() { return AZ.matches; }
  sonra(ms, f) { const i = setTimeout(() => { this.saat.delete(i); f(); }, ms); this.saat.add(i); return i; }
  kos(ad, sure, f, son) { cancelAnimationFrame(this[ad]); if (this.az() || sure <= 0) { f(1); if (son) son(); return; } const t0 = performance.now(); const adim = (t) => { const p = kis((t - t0) / sure, 0, 1); f(p); if (p < 1) this[ad] = requestAnimationFrame(adim); else if (son) son(); }; this[ad] = requestAnimationFrame(adim); }
  don(h) { const b = this.state.k; if (b === h) { this.setState({ duruk: true }); return; } this.setState({ duruk: false }); this.kos('r1', 260 + Math.abs(h - b) * 26, (p) => { const y = p < 0.5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p); this.setState({ k: Math.round(b + (h - b) * y) }); }, () => this.setState({ k: h, duruk: true })); }
  birak() { this.tut = {}; this.dok = { g: 0, d: 0 }; this.tus.clear(); cancelAnimationFrame(this.r3); this.state.basi = 0; }
  git(e) {
    const ilk = this.state.ekran !== e; if (!ilk) return;
    this.birak(); const once = this.state.ekran;
    this.setState({ ekran: e, g: 0, d: 0, sec: -1, ...(e === 'tani' ? { rontgen: false, sekme: 0 } : {}) });
    this.don(POZ[e]); if (e === 'tani') this.sonra(this.az() ? 0 : 620, () => this.setState({ rontgen: true }));
    this.arka.ekran?.(e, once);
  }
  soyle(m, ms = 2200) { clearTimeout(this.so); this.setState({ olay: m }); this.so = setTimeout(() => this.setState({ olay: '' }), ms); }
  /* START: örtüyü kaldırır ya da duran motoru yeniden açar */
  basla() {
    const s = this.state; this.setState({ basi: 0 });
    if (s.ekran !== 'ortulu') { this.arka.kilit(false); this.setState({ dur: false }); return; }
    tamEkran(); uyanikKal(); this.arka.guc(true);
    this.setState({ aciliyor: true, on: true, dur: false, flas: { far: 0, beyaz: 0, kirmizi: 0, stop: 0 } });
    this.kos('r2', 1500, (p) => this.setState({ ortu: Math.min(17, Math.round(p * 17)) }), () => {
      const f = (o) => this.setState({ flas: { far: 0, beyaz: 0, kirmizi: 0, stop: 0, ...o } });
      f({ stop: 1 }); this.sonra(170, () => f({ stop: 1, kirmizi: 1 })); this.sonra(340, () => f({ stop: 1, kirmizi: 1, beyaz: 1 }));
      this.sonra(520, () => { this.setState({ flas: null, aciliyor: false, ekran: 'ana' }); this.arka.ekran?.('ana', 'ortulu'); });
    });
  }
  durdur() { this.birak(); this.arka.kilit(true); this.setState({ dur: true, g: 0, d: 0 }); }
  ort(gonder = true) { if (gonder) this.arka.guc(false); this.birak(); this.setState({ ekran: 'ortulu', on: false, aciliyor: true, ortu: 17, g: 0, d: 0, sarj: DEMO ? false : this.state.sarj }); this.don(0); this.kos('r2', 1300, (p) => this.setState({ ortu: Math.max(0, Math.round(17 - p * 17)) }), () => this.setState({ aciliyor: false })); }
  bul() { const f = (v) => this.setState({ flas: v }), a = { far: 1, beyaz: 1, kirmizi: 1, stop: 1 }, z = { far: 0, beyaz: 0, kirmizi: 0, stop: 0 }; this.arka.bul?.(); f(z); [a, z, a, z, a].forEach((v, i) => this.sonra(180 * (i + 1), () => f(v))); this.sonra(1150, () => f(null)); }
  ayar(k, v) { this.setState({ [k]: v }); this.arka.ayar(k, v); }
  pad(k) {
    const oku = (e) => { const r = e.currentTarget.getBoundingClientRect(); const q = k === 'g' ? 1 - 2 * (e.clientY - r.top) / r.height : 2 * (e.clientX - r.left) / r.width - 1; this.dok[k] = kis(q * 1.25, -1, 1); };
    const engel = () => { const s = this.state; if (k !== 'g') return; if (s.dur) this.soyle('Önce START’ı basılı tut'); else if (this.arka.veri.servis) this.soyle('Servis modu açık, gaz kilitli'); };
    return { down: (e) => { this.tut[k] = true; try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* işaretçi bitmiş */ } oku(e); engel(); }, move: (e) => { if (this.tut[k]) oku(e); }, up: () => { this.tut[k] = false; this.dok[k] = 0; } };
  }
  /* Giriş: dokunma, oyun kolu, klavye (bu sırayla). Klavye yumuşak yükselir. */
  giris(dt) {
    const T = this.tus, var_ = (...k) => k.some((x) => T.has(x)), kol = kolOku(this);
    let g = (var_('KeyW', 'ArrowUp') ? 1 : 0) - (var_('KeyS', 'ArrowDown') ? 1 : 0), d = (var_('KeyD', 'ArrowRight') ? 1 : 0) - (var_('KeyA', 'ArrowLeft') ? 1 : 0), hizli = 0;
    if (kol && Math.abs(kol.g) + Math.abs(kol.d) > 0.02) { g = kol.g; d = kol.d; hizli = 1; }
    if (this.tut.g || this.tut.d) { g = this.dok.g; d = this.dok.d; hizli = 1; }
    const s = this.state, kapali = !DESTE[s.ekran] || s.dur || !s.on; if (kapali) g = d = 0;
    const yak = (a, b, v) => (hizli || !b ? b : a + kis(b - a, -v * dt, v * dt));
    return { g: yak(s.g, g, 3.4), d: yak(s.d, d, 5), turbo: s.turbo || var_('ShiftLeft', 'ShiftRight') || !!kol?.turbo };
  }
  yuvaKur(ad, el) { this.yuva[ad] = el; this.arka.yuva?.(ad, el); }
  yuvaSok(ad) { delete this.yuva[ad]; this.arka.yuva?.(ad, null); }

  degerler() {
    const s = this.state, E = s.ekran, A = this.arka.veri, Y = YER.yatay, K = YER.H - (Y ? 390 : 844), kapali = s.dur || !s.on;
    const e = {}; for (const x in POZ) e[x] = E === x;
    const v = Math.abs(A.hiz), geri = (s.g < -0.02 || A.hiz < -0.15) && !kapali, ileri = (s.g > 0.02 || A.hiz > 0.15) && !geri && !kapali, oran = Math.min(1, v / 19.1);
    const git = (x) => () => this.git(x), cev = (k) => () => this.ayar(k, !this.state[k]);
    const parlak = 0.25 + 0.75 * s.parlak / 100, zifiri = s.mode === 2 && e.surus;
    const L = s.flas || (!s.on ? { far: 0, beyaz: 0, kirmizi: 0, stop: 0 } : { far: s.far ? 1 : 0.35, beyaz: s.isik && s.zb && !zifiri ? parlak : 0, kirmizi: s.isik && s.zk ? parlak : 0, stop: geri || A.fren || (DESTE[E] && !ileri) ? 1 : 0.4 });
    const fxv = (g) => ['none', 'none', 'nefes 2.6s ease-in-out infinite', `akis 1.5s ease-in-out ${g}s infinite`][e.isik && s.isik ? Math.max(0, s.efekt) : 0];
    const sec = (on, tap) => ({ on, tap, c: on ? '#fff' : '#a0a7b1', l: on ? RED : '#2a2f36' });
    const dug = (k, on = s[k], tap = cev(k)) => ({ on, tap, c: on ? '#fff' : '#a0a7b1', l: on ? RED : '#3a4049', f: on ? 'drop-shadow(0 0 5px rgb(255 59 47 / .6))' : 'none', tr: on ? RED : '#2a2f36', kn: on ? '#fff' : '#8b939e', x: on ? 20 : 0 });
    const uz = A.uz, m1 = (...i) => Math.min(...i.map((q) => uz[q] ?? 999)), onde = A.onde ?? m1(0, 1, 2, 3), arkada = A.arkada ?? m1(8, 9, 10, 11), yakin = geri ? arkada : onde;
    const cm = (n) => (n > 150 ? '150+' : String(Math.round(n))), ren = (c) => (c < 40 ? RED : c < 80 ? '#ff8a80' : '#c9ced6');
    // Sensör çizgisi: 1,5 m menzilin tamamında yaklaştıkça grimsiden kırmızıya döner ve kalınlaşır (renk tek başına bilgi taşımaz)
    const yakinlik = (c) => (c == null ? 0 : kis((150 - c) / 125, 0.06, 1));
    const ton = (t) => { const [a, b, u] = t < 0.55 ? [[201, 206, 214], [255, 138, 128], t / 0.55] : [[255, 138, 128], [255, 59, 47], Math.min(1, (t - 0.55) / 0.3)]; return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * u)).join(' ')})`; };
    // park yayları
    const nokta = (a, r) => { const t = a * Math.PI / 180, c = Math.cos(t), q = Math.sin(t), p = 0.62; return [200 + Math.sign(q) * Math.abs(q) ** p * (80 + r), 152 - Math.sign(c) * Math.abs(c) ** p * (142 + r * 0.92)]; };
    const yay = (a, b, r) => [0, 1, 2, 3].map((i) => nokta(a + (b - a) * i / 3, r)).map((q, i) => (i ? 'L' : 'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('');
    const pk = e.park ? ACI.flatMap((a, i) => [0, 1, 2].map((n) => { const y = (uz[i] ?? 999) < [40, 80, 150][n]; return { d: yay(a[0], a[1], 14 + n * 13), r: y ? ton(yakinlik(uz[i])) : '#3a4049', w: y ? (3 + 4.5 * yakinlik(uz[i])).toFixed(1) : 3, o: uz[i] === null && A.bozuk[i] ? 0.25 : y ? 1 : 0.7 }; })) : BOS36;
    const sn = SN.map((d, i) => ({ d, r: A.bozuk[i] ? '#22262c' : uz[i] == null ? '#6b737e' : ton(yakinlik(uz[i])), w: Math.round(12 + 40 * yakinlik(uz[i])) }));
    // START / STOP halkası
    const T = 26, halka = (a, b) => { let q = ''; for (let i = a; i < b; i++) { const x = (i / T) * 2 * Math.PI, y = x + 0.13; q += `M${(80 * Math.sin(x)).toFixed(1)} ${(-80 * Math.cos(x)).toFixed(1)}L${(94 * Math.sin(y)).toFixed(1)} ${(-94 * Math.cos(y)).toFixed(1)}`; } return q || 'M0 0'; };
    const baslat = e.ortulu || s.dur, dolu = baslat && !s.aciliyor ? Math.round(s.basi * T) : T;
    const m = { yazi: baslat ? 'START' : 'STOP', alt: s.aciliyor ? (s.on ? 'uyanıyor' : 'örtülüyor') : 'basılı tut', etiket: baslat ? 'Motoru başlat, basılı tut' : 'Motoru durdur', sonuk: halka(dolu, T), yanik: halka(0, dolu), bas: 1 - s.basi * 0.06, ic: s.aciliyor ? '#4a1410' : '#b3221a',
      down: () => { if (s.aciliyor) return; if (!baslat) { this.durdur(); return; } this.kos('r3', this.az() ? 1 : 800, (p) => this.setState({ basi: p }), () => this.basla()); },
      up: () => { const b = this.state.basi; if (b > 0 && b < 1) { cancelAnimationFrame(this.r3); this.setState({ basi: 0 }); if (b < 0.6) this.soyle('START’ı basılı tut'); } },
      click: (ev) => { if (ev.detail === 0 && !s.aciliyor) { if (baslat) this.basla(); else this.durdur(); } } };
    // sahnenin yeri: kalan yüksekliğe göre
    const deste = !!DESTE[E], sayfa = !!SAYFA[E], k = s.k, buyut = s.sec >= 0 ? PARCA[s.sec] : null;
    let katT, sag = 1, solX = 0, sagX = 0, sagY = 0;
    if (!Y) {
      const yer = deste ? 418 : 300, f = e.ortulu ? kis((470 + K) / 420, 0.4, 1) : kis((yer + K) / yer, 0.3, 1), fazla = Math.max(0, K) * (sayfa ? 0.55 : 0.4);
      katT = `translateY(${fazla.toFixed(1)}px) scale(${f.toFixed(3)})`;
    } else {
      sag = kis(Math.min((YER.H - 16) / 392, (YER.W - 390 - 40) / 390), 0.86, 1.3); const top = 390 + 24 + 390 * sag; solX = Math.max(8, (YER.W - top) / 2); sagX = solX + 390 + 24; sagY = Math.max(8, (YER.H - 392 * sag) / 2);
      if (deste) katT = `scale(${kis((300 + K) / 300, 0.5, 1.9).toFixed(3)})`;
      else { const yk = YER.H - (e.ortulu ? 60 : 146), f = kis(yk / 300, 0.4, e.ortulu ? Math.min(1.5, (solX + 195) / 208) : 1.15); katT = `translateY(${(e.ortulu ? (YER.H - 300 * f) / 2 - 34 : 18 + (yk - 300 * f) / 2).toFixed(1)}px) scale(${f.toFixed(3)})`; }
    }
    const ST = Y ? { surus: `translate(${s.d * 10}px, -26px) scale(.82)`, park: 'translateY(-1px) scale(.7)', tani: buyut ? `translate(${(200 - buyut[0]) * 1.6}px, ${(150 - buyut[1]) * 1.6}px) scale(1.6)` : 'translateY(-14px) scale(.9)' }
      : { ortulu: 'translateY(92px) scale(1.03)', ana: 'translateY(16px)', surus: `translate(${s.d * 12}px, -12px) scale(.86) rotate(${s.d * 1.5}deg)`, kamera: 'scale(.86)', park: 'translateY(40px) scale(.9)', isik: 'translateY(4px)', sarj: 'translateY(4px)', tani: buyut ? `translate(${(200 - buyut[0]) * 0.975 * 1.9}px, ${(s.sec === 2 ? 92 : 40) + (150 - buyut[1]) * 0.975 * 1.9}px) scale(1.9)` : 'translateY(26px) scale(1.06)' };
    const kamera = (y) => ({ on: s.kam === y, tap: () => { this.setState({ kam: y, pip: false }); this.arka.kamera?.(); }, c: s.kam === y ? '#fff' : '#c9ced6', b: s.kam === y ? '#b3221a' : 'rgb(5 6 8 / .78)' });
    const [GW, GH, DW, DH] = Y ? [112, 176, 150, 120] : [118, 196, 122, 128], gy = s.g * (GH / 2 - 20), dx = s.d * (DW / 2 - 16);
    const T9 = A.tani, sat = (q) => q && { ...q, ac: q.uy ? '#ff8a80' : '#a0a7b1', dc: q.uy ? '#ff8a80' : q.de === 'Tamam' || /\d/.test(q.de) ? '#eef1f5' : '#a0a7b1' };
    const satir = (i) => { const q = T9.kart[i]; return { ad: q.ad, dc: q.uy ? '#ff8a80' : q.de === 'Veri yok' ? '#a0a7b1' : '#eef1f5', tap: () => this.setState({ sec: this.state.sec === i ? -1 : i }), on: s.sec === i, nb: q.uy ? '#c4231a' : s.sec === i ? '#59616c' : '#20242a', nr: q.uy ? '#c4231a' : '#2a2f36', ac: q.uy ? '#ff8a80' : '#a0a7b1', alt: q.alt, de: q.de }; };
    const kamH = 462 + K, iz = e.kamera && !s.pip ? izler(s.kam, this.iz.d, (Y ? YER.W : YER.W) / (Y ? YER.H : kamH)) : IZ0, kd = this.arka.kameraDurum?.() || {};
    const uy = T9.uyari, sekme = (i) => ({ ...sec(s.sekme === i, () => this.setState({ sekme: i })) });
    return { e, deste, sayfa, m, L, pk, sn, K: K.toFixed(1), yan: Math.max(0, (YER.W - 390) / 2).toFixed(1), kamH: kamH.toFixed(1), katT, ustT: katT, katG: this.az() ? 'none' : 'transform .45s cubic-bezier(.2,.8,.2,1)', ekT: `width: ${YER.W.toFixed(1)}px; height: ${YER.H.toFixed(1)}px; transform: scale(${YER.z.toFixed(4)})`,
      solX: solX.toFixed(1), sagX: sagX.toFixed(1), sagY: sagY.toFixed(1), sagS: sag.toFixed(3), sagW: (390 * sag).toFixed(1), shX: deste ? (YER.W / 2 - 200).toFixed(1) : (solX - 5).toFixed(1), taniZ: Y ? 'none' : '#060708',
      navU: Y ? 0 : 400, navS: Y ? 390 : 790, sahneVar: !e.kamera && !e.acilis && !e.kopuk, altHiz: e.surus || e.kamera,
      hiz: tr(v), pct: A.pct == null ? '—' : `%${A.pct}`, pctUst: e.surus || A.pct == null ? '' : `%${A.pct}`, volt: A.volt == null ? '' : `${tr(A.volt, 2)} V`, garaj: A.garaj, hazir: s.dur ? 'Kilitli' : A.hazir, pilDolu: `0 0 ${A.pct ?? 0} 100`, huc: [0, 1, 2].map((i) => (A.huc[i] == null ? '—' : `${tr(A.huc[i], 2)} V`)), acYazi: DEMO ? 'Araç hazırlanıyor' : 'Araca bağlanıyor',
      ipucu: s.aciliyor ? '' : IPUCU, olay: s.olay, onde: onde > 150 ? 'Boş' : `${cm(onde)} cm`,
      gaz: this.pad('g'), dir: this.pad('d'), b: BUYUK[k] || BUYUK[0], duruk: s.duruk && !!BUYUK[k], ustte: s.duruk && k === 24 && e.tani, rontgen: s.rontgen ? 'inset(0 0 0 0)' : 'inset(0 0 100% 0)',
      sx: -(k % 5) * 100 + '%', sy: -Math.floor(k / 5) * 100 + '%', ortuVar: e.ortulu && s.ortu < 17, ortuDuruk: s.ortu === 0, ox: -(Math.max(0, s.ortu - 1) % 4) * 100 + '%', oy: -Math.floor(Math.max(0, s.ortu - 1) / 4) * 100 + '%',
      sahneT: ST[E] || 'none', sahneO: e.acilis || e.kopuk || e.kamera ? 0 : 1, sahneG: e.surus && s.surur ? 'transform .12s ease-out, opacity .25s ease-out' : 'transform .45s cubic-bezier(.2,.8,.2,1), opacity .25s ease-out', ters: buyut ? 0.6 : 1, aracAd: e.ortulu && s.ortu < 17 ? 'Zifyr, kırmızı örtünün altında' : 'Zifyr',
      fx: { far: fxv(0), beyaz: fxv(0.25), kirmizi: fxv(0.5), stop: 'none' }, yolVar: e.surus && v > 0.2, yolO: (-(A.mesafe * 60) % 60).toFixed(1),
      mn: { far: s.on && s.far ? '#fff' : '#59616c', fin: L.kirmizi > 0 ? RED : '#4a1a16', stop: L.stop > 0.5 ? RED : '#7a241d' }, cv: [0, 1, 2, 3, 4].map((i) => (!kapali && oran * 5 > i + 0.05 ? (geri ? RED : '#fff') : '#3f464f')),
      kOn: kamera('on'), kArka: kamera('arka'), izVar: e.kamera && !s.pip && !kd.bekle, izG: s.kam === 'arka' ? 1 : 0.55, izR: s.kam === 'arka' ? RED : '#fff', izY: iz[0], izO: iz[1], izU: iz[2],
      kamBekle: !!kd.bekle, kamYazi: kd.yazi || '', kamOran: kd.oran || '', kamTekrar: kd.tekrar, yayin: kd.yayin || '', yayin2: kd.yayin2 || '', yayinHata: kd.hata, kamAd: s.kam === 'on' ? 'Ön kamera' : 'Arka kamera', kartYayin: kd.kart || '', kartYok: !!kd.kartYok,
      pipVar: !!kd.pip && !kd.bekle, pipTap: () => this.arka.pipTap(), pipAd: DEMO ? (s.pip ? 'Araç kamerasını büyüt' : 'Aracın dışarıdan görüntüsünü büyüt') : 'Öteki kamerayı büyüt',
      cizgi: geri ? RED : '#fff', cizgiP: geri || s.mode === 2 ? 'rgb(255 59 47 / .9)' : 'rgb(205 222 255 / .6)', dolu: `0 ${50 - oran * 50} ${oran * 100} 100`, vites: geri ? 'R' : ileri ? 'D' : 'N', vR: geri ? '#ff7468' : '#7d8590', vN: !geri && !ileri ? '#fff' : '#7d8590', vD: ileri ? '#fff' : '#7d8590',
      gazY: GH / 2 - gy, gazYol: `M${GW / 2} ${GH / 2}V${GH / 2 - gy}`, gazR: s.g < 0 ? RED : '#ffffff', gazP: s.g < 0 ? 'rgb(255 59 47 / .7)' : 'rgb(210 225 255 / .6)', dirX: DW / 2 + dx, dirYol: `M${DW / 2} ${DH / 2}H${DW / 2 + dx}`, pedO: kapali ? 0.35 : 1,
      durum: s.dur ? 'Kilitli' : A.durum, kilitYay: s.dur ? 'M6.5 9V6.5a3.5 3.5 0 0 1 7 0V9' : 'M6.5 9V6.5a3.5 3.5 0 0 1 6.8-1.2', kq: dug('dur', s.dur, () => (s.dur ? this.basla() : this.durdur())),
      yakin: cm(yakin), yakinYer: (yakin > 150 ? 'cm boş ' : 'cm ') + (geri ? 'arkada' : 'önde'), yakinC: yakin < 40 ? '#ff7468' : '#eef1f5', bul: () => this.bul(), ortBas: () => this.ort(), yeniden: () => this.arka.yeniden?.(),
      gAna: git('ana'), gSurus: git('surus'), gKamera: git('kamera'), gPark: git('park'), sG: sec(e.surus, git('surus')), sK: sec(e.kamera, git('kamera')), sP: sec(e.park, git('park')), nA: sec(e.ana, git('ana')), nI: sec(e.isik, git('isik')), nS: sec(e.sarj, git('sarj')), nT: sec(e.tani, git('tani')),
      mod: A.modlar, m0: sec(s.mode === 0, () => this.ayar('mode', 0)), m1: sec(s.mode === 1, () => this.ayar('mode', 1)), m2: sec(s.mode === 2, () => this.ayar('mode', 2)), far: dug('far'), isik: dug('isik'), turbo: dug('turbo'), asistan: dug('asistan'), zb: dug('zb'), zk: dug('zk'),
      f0: sec(s.efekt === 0, () => this.ayar('efekt', 0)), f1: sec(s.efekt === 1, () => this.ayar('efekt', 1)), f2: sec(s.efekt === 2, () => this.ayar('efekt', 2)), f3: sec(s.efekt === 3, () => this.ayar('efekt', 3)), parlak: s.parlak, parlakDeg: (ev) => this.ayar('parlak', +ev.target.value),
      sin: A.sinirlar.map((x) => `%${x}`), l0: sec(s.sinir === 0, () => this.ayar('sinir', 0)), l1: sec(s.sinir === 1, () => this.ayar('sinir', 1)), l2: sec(s.sinir === 2, () => this.ayar('sinir', 2)), sarjDug: A.sarjDug, sarjVar: A.sarjVar, sarjTap: cev('sarj'), sarjBtn: s.sarj ? 'Şarjı durdur' : 'Şarjı başlat', sarjAlt: A.sarjYazi, sarjZ: s.sarj ? '#20242a' : '#c4231a', sarjFx: s.sarj ? 'nefes 1.6s ease-in-out infinite' : 'none',
      t0: satir(0), t1: satir(1), t2: satir(2), t3: satir(3), t4: satir(4), t5: satir(5),
      tn: { liste: s.sec < 0, kart: s.sec < 0 && s.sekme === 0, sens: s.sec < 0 && s.sekme === 1, ariza: s.sec < 0 && s.sekme === 2, detay: s.sec >= 0, geri: () => this.setState({ sec: -1 }), can: { ...sat(T9.can), dc: T9.can.uy && T9.can.de === 'Kesik' ? '#ff8a80' : '#d5d9df' }, kilit: T9.kilit, acil: T9.acil, acilTap: () => this.arka.acilKaldir?.(), yok: !T9.kod.some((q) => !q.gecmis), sil: T9.gecmis, silTap: () => { this.arka.kodSil(); this.soyle('Geçmiş kodlar silindi'); }, fazla: T9.kod.length > 16 ? `${T9.kod.length - 16} kod daha var` : '' },
      b0: sekme(0), b1: sekme(1), b2: { ...sekme(2), ...(uy && s.sekme !== 2 ? { c: '#ff8a80' } : {}), ad: uy ? `Arızalar ${uy}` : 'Arızalar' }, sv: dug('servis', !!A.servis, () => { this.arka.servis(!A.servis); this.setState({}); }),
      dt: s.sec >= 0 ? { ad: T9.kart[s.sec].ad, de: T9.kart[s.sec].de, dc: T9.kart[s.sec].uy ? '#ff8a80' : '#d5d9df', s: T9.kart[s.sec].satir.map(sat) } : BOSDT, cz: T9.cihaz.map(sat), kz: T9.kod.map((q) => ({ ...q, ac: q.uy ? '#ff8a80' : '#a0a7b1' })),
      ps: T9.park.map((q) => ({ ad: q.ad, de: q.de, c: q.uy ? '#ff8a80' : q.bos || !q.var ? '#a0a7b1' : '#eef1f5' })) };
  }
}
const ACI = [[-34, -19], [-16, -1.5], [1.5, 16], [19, 34], [-80, -52], [-126, -98], [98, 126], [52, 80], [-161, -146], [-178.5, -164], [164, 178.5], [146, 161]];
const BOSDT = { s: [] };
const BOS36 = Array.from({ length: 36 }, () => ({ d: 'M0 0', r: '#000', w: 3, o: 0 })), IZ0 = ['M0 0', 'M0 0', 'M0 0'];
const SN = ACI.map(([a, b]) => { const n = (t0) => { const t = t0 * Math.PI / 180, c = Math.cos(t), q = Math.sin(t), p = 0.62; return [200 + Math.sign(q) * Math.abs(q) ** p * 92.5, 152 - Math.sign(c) * Math.abs(c) ** p * 153.8]; }; return [0, 1, 2, 3].map((i) => n(a + (b - a) * i / 3)).map((q, i) => (i ? 'L' : 'M') + ((q[0] - 200) * 4.1 + 337).toFixed(0) + ' ' + ((q[1] - 152) * 4.05 + 590).toFixed(0)).join(''); });

/* Gidilecek yol çizgileri: direksiyonun verdiği yay, kameranın yüksekliği ve eğimiyle görüntüye düşürülür (surus-alan.js aynı kamerayı kullanır).
   Kaplama: 16:9 görüntü alanı doldurur (object-fit: cover). Arka görüntü ayna gibidir: direksiyon sağa, çizgi sağa. */
export const KAM = { on: { y: 0.135, z: 0.27, egim: 7, fov: 92 }, arka: { y: 0.15, z: -0.235, egim: 13, fov: 100 } };
export const odak = (yon, oran) => 8 / Math.tan(KAM[yon].fov * Math.PI / 360) * Math.max(oran / 16, 1 / 9);   // yükseklik birimi
function izler(yon, d, oran) {
  const C = KAM[yon], f = odak(yon, oran), D = Math.PI / 180, q = C.egim * D, ca = Math.cos(q), sa = Math.sin(q), isr = yon === 'on' ? 1 : -1;
  const kp = Math.tan(Math.sign(d) * Math.abs(d) ** 1.4 * 24 * D) / 0.329;
  const nokta = (m, y) => {                                      // arka akstan m metre, yanda y (+ sağ)
    const a = m * kp, x = (Math.abs(kp) < 1e-4 ? 0 : (1 - Math.cos(a)) / kp) + y * Math.cos(a), z = (Math.abs(kp) < 1e-4 ? m : Math.sin(a) / kp) - y * Math.sin(a) - 0.1645;
    const ile = (z - C.z) * isr, der = ile * ca + C.y * sa, asa = C.y * ca - ile * sa;
    return der < 0.05 ? null : [50 + 100 * f * x / der / oran, 50 + 100 * f * asa / der];
  };
  const b0 = yon === 'on' ? 0.1645 + 0.42 : -(0.12 + 0.2);
  return [[0, 0.22], [0.27, 0.62], [0.7, 1.35]].map(([a, b]) => [-0.175, 0.175].map((y) => { let s = ''; for (let i = 0; i <= 6; i++) { const p = nokta(b0 + isr * (a + (b - a) * i / 6), y); if (p) s += (s ? 'L' : 'M') + p[0].toFixed(2) + ' ' + p[1].toFixed(2); } return s; }).join('') || 'M0 0');
}

/* ---------- Tam ekran, ekranı açık tutma, oyun kolu ---------- */
let tamDendi = false;
function tamEkran() {
  const d = document.documentElement;
  if (!DOKUN || document.fullscreenElement || !d.requestFullscreen || matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches) return;
  d.requestFullscreen({ navigationUI: 'hide' }).catch(() => {});
}
async function uyanikKal() { try { await navigator.wakeLock?.request('screen'); } catch { /* güvenli bağlam yoksa olmaz */ } }
addEventListener('pointerup', () => { if (!tamDendi) { tamDendi = true; tamEkran(); } });
const IOS = /iP(hone|ad|od)/.test(navigator.userAgent), CUBUKSUZ = matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || navigator.standalone;
const IPUCU = IOS && !CUBUKSUZ ? 'Tam ekran için Paylaş menüsünden Ana Ekrana Ekle’yi seç.' : !DOKUN ? 'Klavyede W A S D ile sürersin, boşluk tuşu motoru durdurur.' : '';

const kolOnce = [];
function kolOku(u) {
  if (!isSecureContext || !navigator.getGamepads) return null;
  const hep = [...navigator.getGamepads()].filter(Boolean), p = hep.find((x) => x.mapping === 'standard') || hep[0]; if (!p) return null;
  const b = (i) => p.buttons[i]?.value ?? 0, bas = (i) => { const on = b(i) > 0.5, r = on && !kolOnce[i]; kolOnce[i] = on; return r; }, dz = (x) => (Math.abs(x) < 0.12 ? 0 : (x - Math.sign(x) * 0.12) / 0.88);
  if (bas(0)) kisayol(u, 'KeyL'); if (bas(1)) kisayol(u, 'Space'); if (bas(2)) kisayol(u, 'KeyC'); if (bas(3)) kisayol(u, 'KeyY'); if (bas(8)) kisayol(u, 'KeyP'); if (bas(9)) kisayol(u, 'Enter');
  if (bas(12)) u.ayar('mode', Math.min(2, u.state.mode + 1)); if (bas(13)) u.ayar('mode', Math.max(0, u.state.mode - 1));
  const tetik = b(7) - b(6), cub = -dz(p.axes[1] ?? 0);
  return { g: Math.abs(tetik) > Math.abs(cub) ? tetik : cub, d: dz(p.axes[0] ?? 0) || dz(p.axes[2] ?? 0), turbo: b(5) > 0.5 };
}
function kisayol(u, k) {
  const s = u.state, acik = s.on && !s.aciliyor && s.ekran !== 'acilis' && s.ekran !== 'kopuk';
  if (k === 'Enter') { if (s.aciliyor || !POZOK(s)) return; if (s.ekran === 'ortulu' || s.dur) u.basla(); else u.git('surus'); return; }
  if (!acik) return;
  if (k === 'Space') { if (!s.dur) u.durdur(); }
  else if (k === 'KeyL') u.ayar('far', !s.far); else if (k === 'KeyY') u.ayar('asistan', !s.asistan);
  else if (k === 'KeyC') { if (s.ekran === 'kamera') { u.setState({ kam: s.kam === 'on' ? 'arka' : 'on', pip: false }); u.arka.kamera?.(); } else u.git('kamera'); }
  else if (k === 'KeyP') u.git(s.ekran === 'park' ? 'surus' : 'park'); else if (k === 'KeyG') u.git('surus');
  else if (k === 'Escape') { if (s.ekran === 'tani' && s.sec >= 0) u.setState({ sec: -1 }); else if (s.ekran !== 'ana') u.git('ana'); }
  else if (/^Digit[123]$/.test(k)) u.ayar('mode', +k[5] - 1);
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
const bosVeri = () => ({ hiz: 0, mesafe: 0, uz: Array(12).fill(null), bozuk: Array(12).fill(false), onde: null, arkada: null, pct: null, volt: null, huc: [], fren: false, durum: 'Bağlı', hazir: 'Sürüşe hazır', garaj: 'Garajda', modlar: ['Garaj', 'Sokak', 'Zifiri'], sinirlar: [55, 80, 100], sarjDug: false, sarjVar: DEMO, sarjYazi: DEMO ? '' : 'Şarj durumu\nölçülmüyor', servis: false, tani: taniOku({}, null) });
class GercekArac {
  constructor() { this.veri = bosVeri(); this.bekle = 500; this.sayac = 0; }
  basla() {
    this.baglan(); this.kopukT = setTimeout(() => this.kopuk(), 5000);
    setInterval(() => { if (document.hidden) return; const i = uyg.giris(0.05); if (i.g !== uyg.state.g || i.d !== uyg.state.d) uyg.setState({ g: i.g, d: i.d, surur: true }); this.gonder({ type: 'drive', t: +i.g.toFixed(3), s: +i.d.toFixed(3), boost: i.turbo }); }, 50);   // sekme arkadaysa komut kesilir, araç 0,5 sn içinde durur
  }
  baglan() {
    clearTimeout(this.tk);
    const ws = this.ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    ws.onclose = () => { if (this.ws !== ws) return; this.hello = null; this.ilk = false; uyg.birak(); if (!this.kopukT) this.kopukT = setTimeout(() => this.kopuk(), 900); this.tk = setTimeout(() => this.baglan(), this.bekle); this.bekle = Math.min(this.bekle * 1.6, 4000); };
    ws.onopen = () => { this.bekle = 500; };
    ws.onmessage = (ev) => { const d = JSON.parse(ev.data); if (d.type === 'hello') { this.hello = d; this.veri.modlar = d.modes; this.sira = d.sonars.map((x) => x.id); this.isikOku(d.leds); } else if (d.type === 'leds') this.isikOku(d.state); else if (d.type === 'telemetry') this.oku(d); };
  }
  kopuk() { this.kopukT = null; uyg.birak(); uyg.setState({ ekran: 'kopuk', g: 0, d: 0, aciliyor: false }); }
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
    if (k === 'far') this.gonder({ type: 'head' }); else if (k === 'asistan') this.gonder({ type: 'assist' }); else if (k === 'mode') this.gonder({ type: 'mode', index: v });
    else if (k === 'sinir') this.gonder({ type: 'chargeLimit', pct: this.veri.sinirlar[v] }); else if (k === 'sarj') this.gonder({ type: 'chargeSim', plugged: v });
    else if (['isik', 'zb', 'zk', 'efekt', 'parlak'].includes(k)) this.isikYaz();
  }
  kilit(v) { this.dokundu = performance.now(); if (!this.son || this.son.locked !== v) { this.gonder({ type: 'lock' }); if (this.son) this.son.locked = v; } }
  guc(ac) { this.dokundu = performance.now(); const st = this.son?.power.state, acik = st === 'on' || st === 'boot'; if (acik !== ac) this.gonder({ type: 'power' }); if (ac && this.son?.locked) this.kilit(false); }
  ekran(e, once) { const p = this.son?.park; if ((e === 'park' && !p) || (once === 'park' && p)) this.gonder({ type: 'park' }); }
  servis(v) { this.dokundu = performance.now(); this.veri.servis = v; this.gonder({ type: 'service' }); }
  kodSil() { this.gonder({ type: 'dtcClear' }); } acilKaldir() { this.gonder({ type: 'estopClear' }); }
  pipTap() { uyg.setState({ kam: uyg.state.kam === 'on' ? 'arka' : 'on' }); }
  kameraDurum() {
    const H = this.hello, s = uyg.state, E = s.ekran, yol = (y) => (y === 'on' ? '/stream.mjpg' : '/stream.mjpg?cam=rear'), var_ = (y) => H && (y === 'on' ? H.camera : H.rearCamera), obur = s.kam === 'on' ? 'arka' : 'on';
    const o = { kart: E === 'ana' && var_('on') ? yol('on') : '', kartYok: !!H && !H.camera }; if (E !== 'kamera') return o;
    if (!var_(s.kam)) return { ...o, bekle: true, yazi: H?.sim ? 'Benzetim: kamera yok, sürüş çalışır' : `${s.kam === 'on' ? 'Ön' : 'Arka'} kamera bulunamadı` };
    if (this.kamHata === s.kam) return { ...o, bekle: true, yazi: 'Görüntü kesildi, sürüş devam ediyor', tekrar: () => { this.kamHata = null; uyg.setState({}); } };
    return { ...o, yayin: yol(s.kam), yayin2: yol(obur), pip: var_(obur), hata: () => { this.kamHata = s.kam; uyg.setState({}); } };
  }
  oku(d) {
    const V = this.veri, b = d.battery, z = d.zones, ilk = !this.ilk; this.son = d; clearTimeout(this.kopukT); this.kopukT = null;
    V.hiz = d.speed * 3.6; V.mesafe += Math.abs(d.speed) * 0.2 * Math.sign(d.speed || 1);
    const son = Object.fromEntries(d.sonars.map((x) => [x.id, x]));
    (this.sira || []).forEach((id, i) => { const q = son[id]; V.uz[i] = q?.st === 'near' ? 2 : q?.st === 'ok' && q.d != null ? q.d * 100 : null; V.bozuk[i] = !q || !['ok', 'near', 'clear'].includes(q.st); });
    V.onde = d.frontDist == null ? null : d.frontDist * 100; V.arkada = d.rearDist == null ? null : d.rearDist * 100;
    V.pct = b.pct == null ? null : Math.round(b.pct); V.volt = b.v; V.huc = b.cells || []; V.fren = d.stage === 'brake' || d.stage === 'stop';
    V.durum = d.service ? 'Servis modu' : !d.armed ? 'Motor hazırlanıyor' : 'Bağlı'; V.hazir = b.state === 'low' ? 'Batarya zayıf' : b.state === 'cutoff' ? 'Batarya bitti' : z?.lock?.length ? 'Sürüş kilitli' : 'Sürüşe hazır';
    const c = d.charge; V.sarjVar = !!c; if (c) { V.sinirlar = c.limits || V.sinirlar; V.sarjYazi = c.text.charAt(0).toLocaleUpperCase('tr') + c.text.slice(1) + (c.a ? `\n${tr(Math.abs(c.a))} A` : ''); }
    V.sarjDug = !!this.hello?.sim && !!z;
    V.tani = taniOku(d, this.hello); if (performance.now() - (this.dokundu || -9e9) > 600) V.servis = !!d.service;
    if (d.notice && d.notice !== this.notice) uyg.soyle(d.notice); this.notice = d.notice;
    const x = {}, s = uyg.state;
    if (performance.now() - (this.dokundu || -9e9) > 600) { Object.assign(x, { far: d.head, asistan: d.assist, mode: d.mode, dur: d.locked, sarj: c?.state === 'charging' || (V.sarjDug && !!c?.plugged) }); if (c) x.sinir = V.sinirlar.indexOf(c.limit); }
    const kapali = d.power.state === 'off' || d.power.state === 'shut';
    if (ilk) { this.ilk = true; x.aciliyor = false; if (kapali) Object.assign(x, { ekran: 'ortulu', ortu: 0, on: false }); else Object.assign(x, { ekran: 'ana', ortu: 17, on: true }); }
    else if (!s.aciliyor && performance.now() - (this.dokundu || -9e9) > 900) { if (kapali && s.on) uyg.ort(false); else if (!kapali && !s.on && s.ekran === 'ortulu') uyg.basla(); }
    uyg.setState(x);
  }
}

/* ---------- Deneme: sayfadaki fizik ve test alanı ---------- */
class DenemeArka {
  constructor() { this.veri = Object.assign(bosVeri(), { pct: 93, volt: 12.33, huc: [4.11, 4.11, 4.11], durum: 'Deneme sürüşü', garaj: 'Deneme aracı', sarjDug: true }); }
  async basla() {
    const { DenemeAraci } = await import('./surus-demo.js'); this.arac = new DenemeAraci();
    uyg.sonra(uyg.az() ? 300 : 1500, () => uyg.setState({ ekran: 'ortulu' }));
    let son = performance.now(), cizim = 0;
    const tik = (t) => {
      requestAnimationFrame(tik); const dt = Math.min(0.1, (t - son) / 1000); son = t; if (dt <= 0) return;
      const s = uyg.state, A = this.arac, i = uyg.giris(dt), V = this.veri, ust = ([4.1, 8.2, 15][s.mode] + (i.turbo ? 4.1 : 0)) / 3.6;
      if (DESTE[s.ekran] || A.v) { for (let k = Math.ceil(dt / 0.02), h = dt / k; k--;) A.adim(h, i.g, i.d, s.dur || !s.on || V.servis ? 0 : ust, s.asistan); V.hiz = A.v * 3.6; V.mesafe += A.v * dt; V.uz = A.uz; V.fren = A.frende && A.v !== 0; }
      if (A.olay && A.olay !== this.olay) { this.olay = A.olay; if (DESTE[s.ekran]) uyg.soyle(A.olay.m, 1600); }
      if (s.ekran === 'kamera' && this.alan?.hazir && this.yer) this.alan.ciz(A, { ana: s.pip ? 'takip' : s.kam, pip: s.pip ? s.kam : 'takip', isik: uyg.V.L, dt });
      const hareket = i.g !== s.g || i.d !== s.d || Math.abs(A.v) > 0.001 || this.vardi; this.vardi = Math.abs(A.v) > 0.001;
      if (hareket && (t - cizim > 30 || (!i.g && s.g))) { cizim = t; uyg.setState({ g: i.g, d: i.d, surur: this.vardi }); }
    };
    requestAnimationFrame(tik);
  }
  ayar(k, v) { if (k === 'sarj') { clearInterval(this.st); this.sarjYaz(v); } }
  sarjYaz(v) { this.veri.sarjYazi = v ? '5,0 A · 62 W\n4 dk kaldı' : 'Kablo takılı\nŞarj bekliyor'; }
  kilit() {} guc(ac) { this.veri.servis = false; if (ac) this.arac.basla(); }
  tazele() { this.veri.tani = taniOku(denemeTelemetri(this.arac.uz, this.arac.v, uyg.state.sarj), { camera: true, rearCamera: true }); }
  servis(v) { this.veri.servis = v; this.veri.durum = v ? 'Servis modu' : 'Deneme sürüşü'; } kodSil() {}
  ekran(e) { if (e === 'tani') this.tazele(); if (DESTE[e] && uyg.state.sarj) { uyg.setState({ sarj: false }); this.sarjYaz(false); uyg.soyle('Şarj durdu, sürüş açıldı'); } if (e === 'ana') uyg.sonra(700, () => this.yukle()); if (e === 'kamera') this.yukle(); }
  async yukle() {
    if (this.alan || this.yukleniyor) return; this.yukleniyor = true; this.hata = false; uyg.setState({ kamOran: 4 });
    try { const { Alan } = await import('./surus-alan.js'); const a = new Alan(AYAR); await a.yukle((p) => uyg.setState({ kamOran: Math.round(4 + p * 92) })); this.alan = a; if (this.yer) this.tak(); }
    catch (h) { console.error(h); this.hata = true; }
    this.yukleniyor = false; uyg.setState({});
  }
  yuva(ad, el) { if (ad === 'alan') { this.yer = el; if (el && this.alan) this.tak(); } if (ad === 'pip') this.pipYer = el; if (el) queueMicrotask(() => this.boyut()); }
  tak() { this.yer.append(this.alan.tuval); this.boyut(); }
  boyut() { if (!this.alan || !this.yer) return; const y = this.yer, p = this.pipYer, z = YER.z; if (!y.offsetWidth) return; const b = p?.parentNode; this.alan.boyut(y.offsetWidth, y.offsetHeight, z, b ? { x: b.offsetLeft, y: b.offsetTop, w: b.offsetWidth, h: b.offsetHeight } : null); }
  pipTap() { uyg.setState({ pip: !uyg.state.pip }); }
  kameraDurum() {
    if (this.hata) return { bekle: true, yazi: 'Test alanı yüklenemedi, bağlantını kontrol et', tekrar: () => this.yukle() };
    if (!this.alan) return { bekle: true, yazi: 'Test alanı yükleniyor', oran: uyg.state.kamOran || 4 };
    return { pip: true };
  }
}

const PLAN = Object.fromEntries(['dikey', 'yatay'].map((x) => [x, [...document.getElementById(x).content.childNodes].map(derle).filter(Boolean)]));
const uyg = new Uygulama();
uyg.arka = DEMO ? new DenemeArka() : new GercekArac(); if (DEMO) uyg.arka.sarjYaz(false);
window.__zifyr = uyg;
new ResizeObserver(() => uyg.yerles()).observe(kok);
uyg.yerles(); uyg.arka.basla();
