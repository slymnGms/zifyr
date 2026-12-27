/* Zifyr sürüş uygulaması, Işıklar > Gösteri: kendi parçandan ışık gösterisi. Ses dosyası bu telefonda kalır, araca yalnız ışık dizisi gider.
   Hesap static/gosteri-cekirdek.js'te, araçtaki oynatıcı ve kurallar pi/isik_gosteri.py'dedir. */
import { el } from './surus-konfor.js';
import { BOLUM } from './surus-isik.js';
import { TIP, EN_UZUN, EN_KISA, ekle, sinirla, hazirla, ornekParca, wav, saatFarki } from './gosteri-cekirdek.js';
const uyg = window.__zifyr, KOPYA = 'zifyr.gosteriKayma', KIM = `t${Math.random().toString(36).slice(2, 12)}`, EN_COK_PARCA = 8;
const gonder = (is, ek = {}) => uyg.arka.gonder({ type: 'isik', is, kim: KIM, ...ek });
const bagli = () => !!uyg.arka.hello && !!uyg.state.on && uyg.arka.ws?.readyState === 1;
const YER = ['Ön bant', 'Kaput', 'Yan çizgi', 'Kuyruk', 'Arka bant'], TUR = [['vur', 'Vuruş'], ['sabit', 'Sabit'], ['akis', 'Akış'], ['nefes', 'Nefes']];
const saat = (ms) => { const s = Math.floor(ms / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
const AZ = matchMedia('(prefers-reduced-motion:reduce)');      // hareket azaltmada ekrandaki ışıklar yanıp sönmez, yalnız çizgi ilerler
const PENCERE = 8000, SATIR = 30;

/* Parçalar telefonda, IndexedDB'de durur. Tarayıcı izin vermezse yalnız sayfa açıkken kalır */
const depo = {
  gecici: new Map(), kalici: true,
  ac() { return (this.db ||= new Promise((ok, red) => { const r = indexedDB.open('zifyr-gosteri', 1); r.onupgradeneeded = () => r.result.createObjectStore('parca', { keyPath: 'id' }); r.onsuccess = () => ok(r.result); r.onerror = () => red(r.error); })); },
  async is(tur, f) { const db = await this.ac(); return new Promise((ok, red) => { const t = db.transaction('parca', tur), r = f(t.objectStore('parca')); t.oncomplete = () => ok(r.result); t.onerror = t.onabort = () => red(t.error); }); },
  async liste() { let L = []; try { L = await this.is('readonly', (s) => s.getAll()); } catch { this.kalici = false; } return [...L, ...this.gecici.values()].sort((a, b) => b.zaman - a.zaman); },
  async yaz(p) { try { await this.is('readwrite', (s) => s.put(p)); this.gecici.delete(p.id); return true; } catch { this.kalici = false; this.gecici.set(p.id, p); return false; } },
  async sil(id) { this.gecici.delete(id); try { await this.is('readwrite', (s) => s.delete(id)); } catch { /* yalnız bellekteydi */ } },
};

class Gosteri {
  constructor() {
    this.liste = null; this.p = null; this.hal = ''; this.hata = ''; this.sec = -1; this.tur = 'vur'; this.gecmis = []; this.fark = null; this.bekle = new Map(); this.no = 0;
    this.kayma = Math.max(-500, Math.min(500, +(localStorage.getItem(KOPYA) || 0) || 0));
    this.ses = new Audio(); this.ses.preload = 'auto'; this.ses.addEventListener('ended', () => this.dur()); this.ses.addEventListener('pause', () => { if (this.calan && !this.ses.ended) this.dur(); });
    this.kok = el('div', { class: 'kf-gosteri' }); this.D = null;
    this.kanvas = el('canvas', { class: 'kf-cizelge', 'aria-hidden': 'true', onclick: (e) => this.dokun(e) });
    this.yer = el('input', { type: 'range', min: 0, max: 1000, step: 10, value: 0, 'aria-label': 'Parçadaki yer', oninput: () => { this.git(+this.yer.value); } });
    this.yerYazi = el('span', { class: 'kf-sayi' });
    this.duyuru = el('p', { class: 'kf-duyuru', role: 'status' });
    new ResizeObserver(() => this.cizelge()).observe(this.kanvas);
  }
  /* ---- araçla konuşma ---- */
  sor(is, ek = {}) { return new Promise((ok) => { const z = setTimeout(() => { this.bekle.delete(is); ok({ tamam: false, yazi: 'Araç yanıt vermedi, yeniden dene' }); }, 4000); this.bekle.set(is, (m) => { clearTimeout(z); this.bekle.delete(is); ok(m); }); gonder(is, ek); }); }
  mesaj(m) {
    if (m.type === 'isikYanit') this.bekle.get(m.is)?.(m);
    if (m.type === 'isikSaat') this.olc?.(m);
    if (m.type === 'isikDurum') { this.D = m; if (this.calan === 'arac' && !m.gosteri.acik) { this.dur(); this.soyle(m.gosteri.neden ? `Gösteri bitti: ${m.gosteri.neden}` : ''); } }
  }
  async saatOlc() {
    const L = [];
    for (let i = 0; i < 6; i++) { const n = ++this.no, a = performance.now(); const m = await new Promise((ok) => { const z = setTimeout(() => ok(null), 600); this.olc = (x) => { if (x.i === n) { clearTimeout(z); ok(x); } }; gonder('saat', { i: n }); }); if (m) L.push([a, performance.now(), m.saat]); }
    this.olc = null; return L.length ? saatFarki(L) : null;
  }
  bas() { return performance.now() + this.fark - this.ses.currentTime * 1000 + this.kayma; }
  /* ---- parçalar ---- */
  async ac() { if (!this.liste) { this.liste = await depo.liste(); this.ciz(); } }
  async dosya(f) {
    if (!f) return;
    this.hata = ''; this.hal = 'Parça dinleniyor'; this.ciz();
    try {
      if (f.size > 80e6) throw Object.assign(new Error(), { yazi: 'Dosya çok büyük, 80 MB’tan küçük bir parça seç' });
      const veri = await f.arrayBuffer(); let b;
      try { b = await new OfflineAudioContext(1, 1, 22050).decodeAudioData(veri); } catch { throw Object.assign(new Error(), { yazi: 'Bu dosya açılamadı, MP3, M4A ya da WAV seç' }); }
      if (b.duration * 1000 > EN_UZUN) throw Object.assign(new Error(), { yazi: 'Parça en çok 10 dakika olabilir' });
      if (b.duration < 3) throw Object.assign(new Error(), { yazi: 'Parça çok kısa, en az 3 saniye olmalı' });
      const ses = b.getChannelData(0).slice(); if (b.numberOfChannels > 1) { const r = b.getChannelData(1); for (let i = 0; i < ses.length; i++) ses[i] = (ses[i] + r[i]) / 2; }
      await this.kur(f.name.replace(/\.[^.]+$/, '').slice(0, 60), f, ses, b.sampleRate);
    } catch (e) { this.hata = e.yazi || 'Parça hazırlanamadı, başka bir dosya dene'; this.hal = ''; this.ciz(); }
  }
  async ornek() { this.hata = ''; this.hal = 'Parça dinleniyor'; this.ciz(); await new Promise((r) => setTimeout(r, 30)); const o = ornekParca(); await this.kur(null, wav(o), o.ses, o.hz); }
  async kur(ad, dosya, ses, hz) {
    await new Promise((r) => setTimeout(r, 30));             // "dinleniyor" yazısı çizilsin
    const d = hazirla(ses, hz), n = Math.ceil(d.sure / 50), dalga = new Uint8Array(n), a = Math.floor(ses.length / n) || 1; let tepe = 1e-4; const g = new Float32Array(n);
    for (let i = 0; i < n; i++) { let m = 0; for (let j = i * a; j < (i + 1) * a; j += 3) m = Math.max(m, Math.abs(ses[j] || 0)); g[i] = m; tepe = Math.max(tepe, m); }
    for (let i = 0; i < n; i++) dalga[i] = g[i] / tepe * 255;
    const p = { id: `g${Date.now()}`, ad, dosya, sure: d.sure, olay: d.olay, dalga, zaman: Date.now() };
    const kaldi = await depo.yaz(p); this.liste = await depo.liste(); this.hal = '';
    if (!kaldi) this.hata = 'Telefonda yer yok ya da izin verilmedi, parça sayfa kapanınca silinir';
    this.sec_(p);
  }
  sec_(p) { this.dur(); if (this.url) URL.revokeObjectURL(this.url); this.p = p; this.gecmis = []; this.sec = -1; this.url = URL.createObjectURL(p.dosya); this.ses.src = this.url; this.yer.max = p.sure; this.yer.value = 0; this.duyuru.textContent = ''; this.ciz(); }
  geri() { this.dur(); this.p = null; this.hata = ''; this.ciz(); }
  async sil() { const p = this.p; this.geri(); this.liste = this.liste.filter((x) => x !== p); this.silinen = p; this.ciz(); await depo.sil(p.id); }
  async geriAl() { const p = this.silinen; this.silinen = null; await depo.yaz(p); this.liste = await depo.liste(); this.ciz(); }
  sakla() { clearTimeout(this.sz); this.sz = setTimeout(() => this.p && depo.yaz(this.p), 600); }
  /* ---- çalma ---- */
  an() { return this.calan ? this.ses.currentTime * 1000 : +this.yer.value; }
  git(ms) { this.yer.value = ms; if (this.ses.readyState) this.ses.currentTime = ms / 1000; if (this.calan === 'arac') gonder('gosteriZaman', { bas: this.bas() }); this.sec = -1; this.cizelge(); this.secili(); }
  async cal(yer) {
    if (this.calan || this.basliyor) return;
    this.soyle(''); this.basliyor = true; this.dugmeler();
    /* Tarayıcı sesi yalnız dokunuşla açar: önce sessizce başlat, araç hazır olunca aynı yerden duyur */
    const t = Math.min(+this.yer.value, this.p.sure - 500) / 1000; let hata = '';
    try {
      this.ses.muted = yer === 'arac'; this.ses.currentTime = t; await this.ses.play();
      if (yer === 'arac') {
        const y = await this.sor('gosteriYukle', { dizi: { sure: this.p.sure, olay: this.p.olay } }); hata = y.tamam ? '' : y.yazi;
        const o = hata ? null : await this.saatOlc(); if (!hata && !o) hata = 'Araç yanıt vermedi, yeniden dene';
        if (!hata) { this.fark = o.fark; this.ses.currentTime = t; const b = await this.sor('gosteriBasla', { bas: this.bas() }); hata = b.tamam ? '' : b.yazi; }
        this.ses.muted = false;
      }
    } catch { hata = 'Ses başlatılamadı, yeniden dokun'; }
    this.basliyor = false;
    if (hata || !this.kok.isConnected) { this.ses.pause(); this.ses.muted = false; gonder('gosteriDur'); this.soyle(hata); this.dugmeler(); return; }
    this.calan = yer; let son = 0;
    if (yer === 'arac') { gonder('gosteriZaman', { bas: this.bas() }); this.nabiz = setInterval(() => { if (!bagli()) { this.dur(); this.soyle('Araca ulaşılamadı. Bağlantıyı kontrol et.'); } else gonder('gosteriZaman', { bas: this.bas() }); }, 2000); }
    const kare = (z) => { if (!this.calan) return; if (z - son > 40) { son = z; this.yer.value = this.ses.currentTime * 1000; this.cizelge(); } requestAnimationFrame(kare); };
    requestAnimationFrame(kare); this.dugmeler();
  }
  dur() { const c = this.calan; this.calan = null; clearInterval(this.nabiz); if (!c) return; this.ses.pause(); if (c === 'arac') gonder('gosteriDur'); if (this.ses.ended || this.p.sure - this.ses.currentTime * 1000 < 600) { this.yer.value = 0; this.ses.currentTime = 0; } this.dugmeler(); this.cizelge(); }
  /* ---- düzenleme ---- */
  soyle(m) { this.duyuru.textContent = m || ''; }
  yaz(olay, sec) { this.gecmis.push(this.p.olay); if (this.gecmis.length > 50) this.gecmis.shift(); this.p.olay = olay; this.sec = sec; this.sakla(); this.cizelge(); this.secili(); }
  koy(b) {
    const y = ekle(this.p.olay, [this.an(), TIP[this.tur], b, this.tur, 90], this.p.sure);
    if (y.hata) { this.soyle({ sik: 'Saniyede en çok üç çakma olur, bu ışık sığmadı', dolu: 'Burada zaten bir ışık var', cok: 'Bu parçada yer kalmadı, önce birkaç ışık sil' }[y.hata]); return; }
    this.soyle(''); this.yaz(y.olay, this.calan ? -1 : y.i);
  }
  /* Seçili ışığı değiştirir; sınıra sığmazsa olduğu gibi kalır */
  degis(f) {
    const L = this.p.olay, x = f([...L[this.sec]]); if (x[0] < 0 || x[1] < EN_KISA || x[1] > 10000 || x[0] + x[1] > this.p.sure) return;
    const y = sinirla([...L.filter((_, i) => i !== this.sec), x]);
    if (y.length < L.length || !y.includes(x)) { this.soyle('Yanındaki ışığa çok yaklaşıyor'); return; }
    this.soyle(''); this.yaz(y, y.indexOf(x));
  }
  gez(y) { const L = this.p.olay; if (!L.length) return; const t = this.an(); let i = this.sec < 0 ? (y > 0 ? L.findIndex((x) => x[0] >= t) : L.findLastIndex((x) => x[0] < t)) : this.sec + y; i = Math.max(0, Math.min(L.length - 1, i)); this.dur(); this.git(L[i][0]); this.sec = i; this.cizelge(); this.secili(); }
  dokun(e) {
    const k = this.kanvas.getBoundingClientRect(), b = Math.floor((e.clientY - k.top) / SATIR) - 1, t = this.bas0() + (e.clientX - k.left) / k.width * PENCERE, pay = 14 / k.width * PENCERE;
    const i = b < 0 ? -1 : this.p.olay.findIndex((x) => x[2] === b && t > x[0] - pay && t < x[0] + x[1] + pay);
    if (i < 0) this.git(Math.max(0, Math.min(this.p.sure, t))); else { this.dur(); this.sec = i; this.cizelge(); this.secili(); }
  }
  bas0() { return Math.floor(this.an() / PENCERE) * PENCERE; }
  cizelge() {
    if (!this.p) return;
    this.yerYazi.textContent = `${saat(this.an())} / ${saat(this.p.sure)}`; this.yer.setAttribute('aria-valuetext', saat(this.an()));
    const c = this.kanvas, w = c.clientWidth, h = SATIR * 6, o = Math.min(3, devicePixelRatio || 1); if (!w) return;
    if (c.width !== Math.round(w * o)) { c.width = Math.round(w * o); c.height = h * o; }
    const g = c.getContext('2d'), s = getComputedStyle(this.kok), r = (n) => s.getPropertyValue(n).trim(), t0 = this.bas0(), X = (t) => (t - t0) / PENCERE * w, simdi = this.an();
    g.setTransform(o, 0, 0, o, 0, 0); g.clearRect(0, 0, w, h);
    g.fillStyle = r('--orta5'); for (let i = 0; i < PENCERE / 50; i++) { const v = (this.p.dalga[t0 / 50 + i] || 0) / 255 * (SATIR - 6); g.fillRect(X(t0 + i * 50), (SATIR - v) / 2, Math.max(1, w / (PENCERE / 50) - 1), Math.max(1, v)); }
    g.fillStyle = r('--cizgi'); for (let b = 1; b < 7; b++) g.fillRect(0, b * SATIR, w, 1);
    this.p.olay.forEach((x, i) => {
      if (x[0] + x[1] < t0 || x[0] > t0 + PENCERE) return;
      const a = X(x[0]), l = Math.max(4, X(x[0] + x[1]) - a - 1), y = (x[2] + 1) * SATIR + 5, u = SATIR - 9;
      g.globalAlpha = !AZ.matches && simdi >= x[0] && simdi < x[0] + x[1] || i === this.sec ? 1 : 0.35 + x[4] / 100 * 0.4; g.fillStyle = r(x[2] < 2 ? '--beyaz' : '--kirmizi'); g.beginPath();
      /* tür biçimden de okunur: vuruş üçgen, sabit kutu, akış eğik, nefes tepe */
      if (x[3] === 'vur') { g.moveTo(a, y); g.lineTo(a, y + u); g.lineTo(a + l, y + u); } else if (x[3] === 'akis') { g.moveTo(a + Math.min(8, l / 2), y); g.lineTo(a + l, y); g.lineTo(a + l - Math.min(8, l / 2), y + u); g.lineTo(a, y + u); } else if (x[3] === 'nefes') { g.moveTo(a, y + u); g.quadraticCurveTo(a + l / 2, y - u, a + l, y + u); } else g.rect(a, y, l, u);
      g.fill(); g.globalAlpha = 1;
      if (i === this.sec) { g.strokeStyle = r('--beyaz'); g.lineWidth = 2; g.strokeRect(a - 2, y - 3, l + 4, u + 6); }
    });
    g.fillStyle = r('--beyaz'); g.fillRect(X(simdi) - 1, 0, 2, h);
  }
  secili() {
    if (!this.secKutu) return; const x = this.p.olay[this.sec], geri = this.gecmis.length;
    const d = (ad, f, et, pasif) => el('button', { type: 'button', class: 'kf-ikinci', 'aria-label': et, disabled: pasif, onclick: f }, ad);
    this.secKutu.replaceChildren(
      el('div', { class: 'kf-gezin' }, d('Önceki', () => this.gez(-1), 'Önceki ışığı seç'), d('Sonraki', () => this.gez(1), 'Sonraki ışığı seç'), d('Geri al', () => { this.p.olay = this.gecmis.pop(); this.sec = -1; this.sakla(); this.soyle(''); this.cizelge(); this.secili(); }, 'Son değişikliği geri al', !geri)),
      ...(x ? [el('p', { role: 'status' }, el('b', {}, YER[x[2]]), ' ', el('span', {}, TUR.find(([k]) => k === x[3])[1]), ' ', el('span', { class: 'kf-sayi' }, `${(x[0] / 1000).toFixed(2)} sn`)),
        el('div', { class: 'kf-dort' }, d('Öne', () => this.degis((y) => (y[0] -= 50, y)), 'Işığı biraz öne al'), d('Arkaya', () => this.degis((y) => (y[0] += 50, y)), 'Işığı biraz arkaya al'), d('Kısalt', () => this.degis((y) => (y[1] -= 100, y)), 'Işığı kısalt'), d('Uzat', () => this.degis((y) => (y[1] += 100, y)), 'Işığı uzat')),
        el('button', { type: 'button', class: 'kf-duz', onclick: () => { this.soyle(''); this.yaz(this.p.olay.filter((_, i) => i !== this.sec), -1); } }, 'Bu ışığı sil')] : []));
  }
  /* ---- ekran ---- */
  dugmeler() {
    if (!this.oynat) return; const e = this.D?.gosteri.engel, c = this.calan;
    this.oynat.textContent = c ? 'Durdur' : this.basliyor ? 'Hazırlanıyor' : 'Araçta oynat'; this.oynat.disabled = this.basliyor || !c && !!e; this.oynat.className = c ? 'kf-ikinci' : 'kf-ana';
    this.dinle.hidden = !!c; this.dinle.disabled = !!this.basliyor; this.engel.textContent = !c && e ? e : ''; this.engel.hidden = !this.engel.textContent;
  }
  ciz() {
    const p = this.p; this.oynat = this.secKutu = null;
    if (this.hal) { this.kok.replaceChildren(el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet', 'aria-hidden': 'true' }), el('p', {}, this.hal))); return; }
    if (!this.liste) { this.kok.replaceChildren(el('span', { class: 'kf-iskelet', 'aria-hidden': 'true' }), el('span', { class: 'kf-iskelet', 'aria-hidden': 'true' })); return; }
    const hata = el('p', { class: 'kf-hata', role: 'alert' }, this.hata);
    if (!p) {
      const dolu = this.liste.length >= EN_COK_PARCA, sec = el('input', { type: 'file', accept: 'audio/*', class: 'gizli', tabindex: -1, 'aria-hidden': 'true', onchange: (e) => this.dosya(e.target.files[0]) });
      this.kok.replaceChildren(
        el('p', {}, 'Telefonundaki bir parçayı seç, ışıklar vuruşlarına göre hazırlansın.'), el('p', { class: 'kf-gri' }, 'Ses bu telefonda kalır, araca yalnız ışık dizisi gider.'),
        el('button', { type: 'button', class: 'kf-ana', disabled: dolu, onclick: () => sec.click() }, 'Parça seç'), sec, dolu ? el('p', { class: 'kf-gri' }, 'En çok 8 parça saklanır, önce birini sil.') : el('button', { type: 'button', class: 'kf-ikinci', onclick: () => this.ornek() }, 'Hazır ritimle dene'), hata,
        this.silinen ? el('p', { class: 'kf-geri', role: 'status' }, 'Parça silindi', el('button', { type: 'button', class: 'kf-duz', onclick: () => this.geriAl() }, 'Geri al')) : '',
        this.liste.length ? el('ul', { class: 'kf-paketler' }, this.liste.map((x) => el('li', {}, el('button', { type: 'button', class: 'kf-paket', onclick: () => { this.silinen = null; this.hata = ''; this.sec_(x); } }, el('b', { class: 'kf-sure' }, saat(x.sure)), el('span', { translate: x.ad ? 'no' : null }, x.ad || 'Hazır ritim'))))) : '');
      return;
    }
    this.oynat = el('button', { type: 'button', 'data-o': 'gosteri', onclick: () => (this.calan ? this.dur() : this.cal('arac')) }); this.dinle = el('button', { type: 'button', class: 'kf-ikinci', onclick: () => this.cal('telefon') }, 'Yalnız dinle');
    this.engel = el('p', { class: 'kf-gri', role: 'status' }); this.secKutu = el('div', {});
    const turler = el('div', { class: 'kf-sec', role: 'group', 'aria-label': 'Işık türü' }, TUR.map(([k, ad]) => el('button', { type: 'button', 'aria-pressed': String(this.tur === k), onclick: (e) => { this.tur = k; for (const b of turler.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); } }, ad)));
    const kay = el('b', {}), kayYaz = () => { kay.textContent = this.kayma > 0 ? `${this.kayma} ms geç` : this.kayma ? `${-this.kayma} ms erken` : 'Sesle aynı anda'; };
    kayYaz();
    this.kok.replaceChildren(
      el('div', { class: 'kf-parca' }, el('button', { type: 'button', class: 'kf-duz', onclick: () => this.geri() }, 'Parçalar'), el('h2', { translate: p.ad ? 'no' : null }, p.ad || 'Hazır ritim')),
      this.engel, el('div', { class: 'kf-cal' }, this.oynat, this.dinle), hata,
      el('div', { class: 'kf-kaydir' }, el('span', {}, 'Parçadaki yer', this.yerYazi), this.yer), el('div', { class: 'kf-cizim' }, el('div', { 'aria-hidden': 'true' }, el('span', {}, 'Ses'), YER.map((ad) => el('span', {}, ad))), this.kanvas), this.duyuru,
      el('h2', {}, 'Işık ekle'), el('p', { class: 'kf-gri' }, 'Türünü seç, sonra yerine dokun. Parça çalarken ritme uyarak da dokunabilirsin.'), turler,
      el('div', { class: 'kf-yerler' }, YER.map((ad, b) => el('button', { type: 'button', class: 'kf-ikinci', onclick: () => this.koy(b) }, ad))),
      el('h2', {}, 'Işığı düzenle'), this.secKutu,
      el('label', { class: 'kf-kaydir' }, el('span', {}, 'Işık zamanı', kay), el('input', { type: 'range', min: -500, max: 500, step: 20, value: this.kayma, oninput: (e) => { this.kayma = +e.target.value; localStorage.setItem(KOPYA, this.kayma); kayYaz(); if (this.calan === 'arac') gonder('gosteriZaman', { bas: this.bas() }); } })),
      el('p', { class: 'kf-gri' }, 'Ses Bluetooth hoparlörden geliyorsa ışığı geciktir.'),
      el('button', { type: 'button', class: 'kf-duz', onclick: () => this.sil() }, 'Parçayı sil'));
    this.dugmeler(); this.secili(); this.cizelge();
  }
}

let g = null;
function bolum(D, S) { g ||= new Gosteri(); g.D = D; S.kapandi = () => g.dur(); if (!g.kok.childElementCount) g.ciz(); g.ac(); g.dugmeler(); return [g.kok, muzik(D, S)]; }
/* Müziği dinleyen ışık (pi/muzik_isik.py): mikrofon iPhone uygulamasındadır, burada yalnız görülür ve durdurulur */
function muzik(D, S) {
  if ((uyg.arka.g?.oz || {}).muzik_isigi === false || !D.muzik || g.p) return null;
  return [el('h2', {}, 'Çalan müziğe göre ışık'), el('p', { class: 'kf-gri', role: 'status' }, D.muzik.acik ? 'Bir iPhone çevredeki müziği dinliyor, ışıklar ona göre oynuyor.' : 'iPhone uygulaması çevrede çalan müziği dinler, duran aracın ışıkları ona göre oynar. Tarayıcı bu bağlantıda mikrofon vermez.'),
    D.muzik.acik && el('button', { type: 'button', class: 'kf-ikinci', 'data-o': 'muzikdur', onclick: () => S.iste('muzikAc', { kim: D.muzik.kim, acik: false }) }, 'Müzik ışığını durdur')];
}
BOLUM.splice(-1, 0, ['gosteri', 'Gösteri', () => (uyg.arka.g?.oz || {}).gosteri !== false, bolum]);
let ws = null; const mesaj = (e) => { if (!g) return; let m; try { m = JSON.parse(e.data); } catch { return; } g.mesaj(m); };
setInterval(() => { if (uyg.arka.ws === ws) return; ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); }, 250);
