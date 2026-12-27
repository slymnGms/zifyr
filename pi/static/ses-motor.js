/* V8 motor sesi: devir modeli, tanecik sentezi, lastik ve rüzgâr. DOM yok, ağ yok; ses iş parçacığında da çalışır.
   pi/devir.py ve pi/v8_ses.py'nin eşidir, sayılar ses/motor.bin'den gelir (tests/test_motor_ortak.py karşılaştırır). Belge: ../../arac-sesi.md */
export const HZ = 22050, TAVAN = 0.8, GENIS = 0, KUCUK = 1;
const UST = 1.1, MARS = 0.55, PARLAMA = 0.35, { min, max, sin, floor, sqrt, log, tanh } = Math;

export class Tablo {
  /** veri: motor.bin (ArrayBuffer) */
  constructor(veri) {
    const u = new Uint8Array(veri), D = new DataView(veri); if (String.fromCharCode(...u.subarray(0, 4)) !== 'ZMS1') throw new Error('motor.bin tanınmadı');
    const n = 8 + D.getUint32(4, true), utf = (b) => { let s = ''; for (let i = 0; i < b.length; i += 4096) s += String.fromCharCode(...b.subarray(i, i + 4096)); return decodeURIComponent(escape(s)); };      // TextDecoder ses iş parçacığında yok
    this.bas = JSON.parse(utf(u.subarray(8, n))); this.t = {};
    for (const [ad, x] of Object.entries(this.bas.tablo)) {
      const m = x.boyut.reduce((a, b) => a * b, 1), v = new Float32Array(m); for (let i = 0; i < m; i++) v[i] = D.getInt16(n + 2 * (x.yer + i), true) * x.carpan; this.t[ad] = v;
    }
  }
}

export class Devir {
  constructor(p) { this.p = p; this.sifirla(); }
  sifirla() { this.devir = this.yuk = this.t = 0; this.mars = -1; this.no = 1; this.gecti = this.ates = 0; this.g = 9; this.yon = 0; this.kes = this.sinirda = false; this.gy = 0; }
  tavan(no, vmax) { return UST * vmax * this.p.oranlar[no - 1]; }
  /** gaz 0…1; v işaretsiz m/sn; vmax: o an izin verilen en yüksek hız; bosta: gaz yalnız motoru döndürür */
  adim(dt, gaz, v, vmax, calis, { vitesli = true, fren = false, bosta = false } = {}) {
    const p = this.p; this.gecti = 0; if (!calis) { this.sifirla(); return; }
    const rol = p.rolanti, sinir = p.sinir; gaz = max(0, min(1, gaz)); v = max(0, v); vmax = max(0.1, vmax);
    this.t += dt; this.g += dt; this.gy = max(gaz, this.gy - 0.7 * dt); if (this.mars < 0) this.mars = 0; this.mars += dt;
    if (this.mars < MARS) { this.devir = 230 + 40 * sin(this.t * 34); this.yuk = 0; this.ates = 0; return; }
    let ral = rol * (1 + p.gezinme * (0.6 * sin(this.t * 5.3) + 0.4 * sin(this.t * 13.7 + 1))); if (this.mars < MARS + PARLAMA) ral = rol * 1.9;
    const n = vitesli ? p.oranlar.length : 1; this.no = min(this.no, n); let yuk = gaz, tek;
    if (bosta || !vitesli) this.no = 1;
    if (bosta) tek = 0;
    else if (vitesli) { this.sec(v / this.tavan(this.no, vmax), gaz, this.gy, n, fren); tek = sinir * v / this.tavan(this.no, vmax); }
    else tek = v > 0.05 ? rol + 0.9 * (sinir - rol) * min(1, v / vmax) ** 0.8 : 0;
    this.sinirda = tek > sinir; tek = min(tek, sinir); const ks = p.kesinti;
    if (this.yon > 0 && this.g < ks) { this.devir += (max(tek, ral) - this.devir) * min(1, dt / max(dt, ks - this.g + dt)); yuk = 0; this.ates = 0; }
    else if (this.yon < 0 && this.g < 0.2) { this.devir += (max(tek * 1.04, ral) - this.devir) * min(1, dt / 0.045); yuk = max(gaz, this.g < 0.12 ? 0.6 : 0.2); this.ates = 1; }
    else {
      this.ates = 1;
      const serbest = gaz > 0.02 ? ral + ((bosta ? 1.03 : p.kalkis) * sinir - ral) * gaz ** (bosta ? 0.8 : 0.7) : ral;
      if (tek >= serbest && !bosta) this.devir += (tek - this.devir) * min(1, dt / 0.05);
      else { this.serbest(dt, serbest, gaz, sinir); if (!bosta && gaz > 0.02) yuk = min(1, 0.15 + gaz); }
    }
    if (this.devir >= sinir * 0.998) this.kes = true; else if (this.devir < sinir * 0.965 || (this.sinirda && floor(this.t * 13) % 2)) this.kes = false;
    if (this.kes) { this.ates = 0; yuk = 0; }
    this.devir = max(0.35 * rol, min(sinir, this.devir)); this.yuk += (yuk - this.yuk) * min(1, dt / (yuk > this.yuk ? 0.012 : 0.03));
  }
  serbest(dt, hedef, gaz, sinir) {
    const p = this.p, x = this.devir / sinir; if (this.kes) hedef = 0;
    const h = this.devir < hedef ? p.yukselme * (0.35 + 0.65 * gaz) * min(1, (hedef - this.devir) / (0.07 * sinir) + 0.1) : -p.dusme * (0.35 + x) * min(1, (this.devir - hedef) / (0.05 * sinir));
    this.devir += h * sinir * dt;
  }
  sec(x, gaz, gy, n, fren) {
    const yukari = 0.42 + 0.52 * gy ** 1.3, asagi = fren ? 0.4 : 0.22 + 0.22 * gaz;
    if (this.no < n && !fren && ((x >= yukari && gaz > 0.02) || x >= 0.98) && (this.g >= this.p.ara || (x >= 0.98 && this.g >= this.p.kesinti + 0.12))) {
      const o = this.p.oranlar; let k = this.no + 1; while (k < n && x * o[this.no - 1] / o[k - 1] >= 0.85 * yukari) k++; this.no = k; this.gec(1);      // hız vitesten çabuk artıyorsa vites atlar
    } else if (this.no > 1 && x < asagi && this.g >= 0.3) { this.no--; this.gec(-1); }
  }
  gec(yon) { this.gecti = this.yon = yon; this.g = 0; }
}

export class V8Ses {
  constructor(tablo, ad, cikis = KUCUK) {
    const b = tablo.bas; this.tb = tablo; this.ad = ad; this.p = b.motorlar[ad]; this.boy = b.boy; this.izgara = b.izgara; this.egri = b.egri; this.hava = tablo.t.hava; this.mek = tablo.t.mek; this.patla = tablo.t.patla;
    this.hb = b.tablo.hava.boyut[1]; this.mb = b.tablo.mek.boyut[1]; this.pb = b.tablo.patla.boyut[1]; this.cikis = cikis;
    this.zar = 2463534242; this.faz = 0; this.no = 0; this.d = this.y = this.isi = this.marsG = 0; this.marsI = 0; this.kesik = false;
    this.ku = new Float32Array(8192); this.K = [new Float32Array(this.boy), new Float32Array(this.boy)]; this.n = this.p.sira.length; this.pib = b.tablo.pist.boyut[1]; this.tub = b.tablo.tu.boyut[1]; this.turboSifirla();
  }
  turboSifirla() { this.bas = this.tu = this.tuT = 0; this.tuN = 0; this.kurulu = false; this.ton = { islik: [0, 0, 0], vin: [0, 0, 0] }; }
  sus() { this.turboSifirla(); this.ku.fill(0); this.d = this.y = this.isi = this.marsG = 0; }
  at() { let x = this.zar; x ^= x << 13; x ^= x >>> 17; x ^= x << 5; this.zar = x >>> 0; return this.zar / 4294967296; }
  ekle(h, h0, n, t, g) { const i = floor(t), o = t - i, a = g * (1 - o), b = g * o, ku = this.ku; for (let k = 0; k < n; k++) { const v = h[h0 + k]; ku[i + k] += a * v; ku[i + k + 1] += b * v; } }
  /** Tek turluk dalga kuyruğa eklenir; perdesi ve düzeyi blok içinde doğrusal kayar */
  tonEkle(ad, n, f, g1) {
    const h = this.ton[ad], w = this.tb.t[ad], M = w.length, ku = this.ku, z1 = f * M / HZ, z0 = h[1] || z1, g0 = h[2], y0 = h[0];
    for (let s = 0; s < n; s++) { const y = (y0 + z0 * s + (z1 - z0) * s * s / (2 * n)) % M, a = floor(y), o = y - a; ku[s] += (w[a] * (1 - o) + w[(a + 1) % M] * o) * (g0 + (g1 - g0) * s / n); }
    h[0] = (y0 + z0 * n + (z1 - z0) * n / 2) % M; h[1] = z1; h[2] = g1;
  }
  /** Basınç yükte dolar; gaz kesilince geri kaçar (tu tu tu) ya da valften çıkar (pışt) */
  turbo(n, x, y, dt) {
    const p = this.p, t = this.tb.t, hedef = y * min(1, 0.1 + 1.6 * x); this.bas += (hedef - this.bas) * min(1, dt / (hedef > this.bas ? p.dolma : 0.3));
    if (y > 0.5) { this.tu = 0; if (this.bas > 0.35) this.kurulu = true; }
    else if (this.kurulu && y < 0.25) { this.kurulu = false; this.tu = p.tutu > 0 ? this.bas : 0; this.tuT = 0; this.tuN = 0; if (p.pist > 0) this.ekle(t.pist, floor(this.at() * 2) * this.pib, this.pib, 0, p.pist * this.bas); }
    while (this.tu > 0.06 && this.tuT < n) { const r1 = this.at(), r2 = this.at(); this.ekle(t.tu, floor(r1 * 4) * this.tub, this.tub, this.tuT, p.tutu * this.tu * (0.85 + 0.3 * r2)); this.tuT += HZ * (0.05 + 0.006 * this.tuN); this.tuN++; this.tu *= 0.85; }
    this.tuT = max(0, this.tuT - n);
  }
  /** out'u doldurur (en çok 1024 örnek). devir, yuk: bloğun sonundaki değer */
  al(out, devir, yuk, ates) {
    const { p, boy, izgara, egri, cikis, ku, K } = this, n = out.length, d0 = this.d || devir, y0 = this.y; this.d = devir; this.y = yuk;
    const rol = p.rolanti, sinir = p.sinir, x = max(0, min(1, (devir - rol) / (sinir - rol))), y = 0.5 * (y0 + yuk), dt = n / HZ, mars = !ates && devir < 0.5 * rol;
    const yer = max(0, min(izgara - 1, log(max(devir, rol) / rol) / log(sinir / rol) * (izgara - 1))), j = min(floor(yer), izgara - 2), o = yer - j, u = yer / (izgara - 1) * (egri - 1), c = min(floor(u), egri - 2);
    const G = this.tb.t[this.ad + '.duzey'], T = this.tb.t[this.ad], E = this.tb.t[this.ad + '.emme'], gk = (w, l) => { const s = (cikis * 2 + l) * egri + c; return w * (G[s] + (u - c) * (G[s + 1] - G[s])); }, gb = gk(1 - y, 0), gt = gk(y, 1);
    const e = p.emme * y ** 1.3 * (0.35 + 0.65 * x), e0 = cikis * boy, yr = (l, jj, b) => (((cikis * 2 + l) * izgara + jj) * 2 + b) * boy;
    for (let b = 0; b < 2; b++) { const k = K[b], a0 = yr(0, j, b), a1 = yr(0, j + 1, b), a2 = yr(1, j, b), a3 = yr(1, j + 1, b), g0 = gb * (1 - o), g1 = gb * o, g2 = gt * (1 - o), g3 = gt * o; for (let i = 0; i < boy; i++) k[i] = g0 * T[a0 + i] + g1 * T[a1 + i] + g2 * T[a2 + i] + g3 * T[a3 + i] + e * E[e0 + i]; }
    const hedef = y > 0.5 ? x : 0; this.isi += (hedef - this.isi) * min(1, dt / (hedef > this.isi ? 0.4 : 1.1));
    const kesik = !ates && !mars, ilk = kesik && !this.kesik; this.kesik = kesik;
    const pat = (y < 0.2 && x > 0.22) || kesik ? p.patlama * this.isi * (kesik ? 7 : 1) : 0;
    const a = (devir - d0) / (2 * n), q1 = 120 / this.n * HZ, toplam = this.faz + 0.5 * (d0 + devir) * n / q1, sap = p.sapma[0] + p.sapma[1] * (1 - y) * (1 - x) ** 2, zay = p.zayif * (1 - y) * (1 - x) ** 3;
    const hava = p.hava * (0.12 + 0.88 * y) * (0.3 + 0.7 * x), mek = p.mek * (0.35 + 0.65 * x), oyna = 1.5 / (6 * max(devir, 200)) * HZ;
    for (let m = 1; m <= toplam; m++) {
      const q = (m - this.faz) * q1, s = 2 * q / (d0 + sqrt(max(0, d0 * d0 + 4 * a * q))), i = this.no; this.no = (i + 1) % this.n;
      const r1 = this.at(), r2 = this.at(), r3 = this.at(), r4 = this.at(); let g = p.sil[i] * (1 + sap * (2 * r1 - 1)); if (r4 < zay) g *= 0.5; if (!ates) g *= 0.2;
      const t = max(0, min(n - 0.001, s)) + p.gec[i] + oyna * r2 + p.kay[i] * q1 / max(devir, 200);
      this.ekle(K[p.sira[i]], 0, boy, t, g); this.ekle(this.hava, floor(r3 * 8) * this.hb, this.hb, t, g * hava); this.ekle(this.mek, floor(r1 * 4) * this.mb, this.mb, t, mek * (0.5 + 0.5 * r3));
      if (r4 > 1 - pat || (ilk && m === 1 && r4 < 0.8 * this.isi)) this.ekle(this.patla, floor(r2 * 4) * this.pb, this.pb, t, p.patla * (0.25 + 0.5 * r1));
    }
    this.faz = toplam - floor(toplam);
    if (p.islik > 0) { this.turbo(n, x, y, dt); this.tonEkle('islik', n, p.islikHz[0] + (p.islikHz[1] - p.islikHz[0]) * this.bas, p.islik * this.bas ** 2 * (0.3 + 0.7 * y)); }
    if (p.vin > 0) this.tonEkle('vin', n, p.vinOran * devir, p.vin * (0.1 + 0.9 * y) * x ** 0.7);
    const mg = mars ? 1 : 0, W = this.tb.t.mars, wn = W.length, dolu = mars || this.marsG > 0, c1 = p.doyma;
    for (let i = 0; i < n; i++) { let v = ku[i]; if (dolu) v += W[(this.marsI + i) % wn] * (this.marsG + (mg - this.marsG) * (i + 1) / n); out[i] = TAVAN * tanh(c1 * v); }
    if (dolu) this.marsI = (this.marsI + n) % wn; this.marsG = mg;
    ku.copyWithin(0, n); ku.fill(0, ku.length - n);
  }
}

export class YolSes {
  constructor(tablo) { this.w = ['yuvar', 'ruzgar', 'ciyak'].map((a) => tablo.t[a]); this.g = [0, 0, 0]; this.yer = [0, 0, 0]; this.z = [1, 1, 1]; }
  sus() { this.g.fill(0); }
  /** out'a ekler. hiz: en yüksek hıza oran; kayma 0…1; duz: düzey */
  ekle(out, hiz, kayma, duz) {
    const n = out.length, h = max(0, min(1, hiz)), k = h < 0.03 ? 0 : max(0, min(1, kayma)), H = [0.75 * h ** 0.8, 1.1 * h ** 2, 1.15 * k ** 0.7], Z = [0.55 + 0.8 * h, 0.8 + 0.5 * h, 0.88 + 0.2 * k + 0.08 * h];
    for (let i = 0; i < 3; i++) {
      const w = this.w[i], m = w.length, g0 = this.g[i], z0 = this.z[i]; let g1 = g0 + (H[i] - g0) * (i === 2 ? 0.25 : 0.12); const z1 = z0 + (Z[i] - z0) * 0.12; if (g1 < 1e-4) g1 = 0; this.g[i] = g1; this.z[i] = z1; if (!g0 && !g1) continue;
      for (let s = 0; s < n; s++) { const y = (this.yer[i] + z0 * s + (z1 - z0) * s * s / (2 * n)) % m, a = floor(y), o = y - a; out[s] += duz * (w[a] * (1 - o) + w[(a + 1) % m] * o) * (g0 + (g1 - g0) * s / n); }
      this.yer[i] = (this.yer[i] + z0 * n + (z1 - z0) * n / 2) % m;
    }
  }
}

/** Hepsi bir arada: girdiler (gaz, hiz, vmax, kayma, …) her an yazılır, uret() bir blok verir. */
export class MotorSesi {
  constructor(tablo) { this.tb = tablo; this.yol = new YolSes(tablo); this.gir = { calis: false, gaz: 0, hiz: 0, vmax: 8, tam: 8, kayma: 0, fren: false, bosta: false, vitesli: true, motor: 0.7, yolDuzey: 0.4, kis: 1 }; this.k = 0; this.my = 0; this.ky = 0; this.durdu = false; this.ad = 'v8'; this.cikis = KUCUK; this.ist = ['v8', KUCUK]; this.devir = new Devir(tablo.bas.motorlar.v8); this.v8 = new V8Ses(tablo, 'v8', KUCUK); }
  sec(ad, cikis = KUCUK) { this.ist = [this.tb.bas.motorlar[ad] ? ad : 'v8', cikis]; }
  /** STOP: 3 ms'de söner, kuyruk silinir */
  kes() { this.gir.calis = false; this.gir.gaz = 0; this.durdu = true; }
  sifirla() { this.k = 0; this.devir.sifirla(); this.v8.sus(); this.yol.sus(); }
  uret(out) {
    const g = this.gir, n = out.length, durdu = this.durdu, [ad, cikis] = this.ist, degis = ad !== this.ad || cikis !== this.cikis; this.durdu = false;
    if (degis && !this.k) { if (ad !== this.ad) this.devir = new Devir(this.tb.bas.motorlar[ad]); this.ad = ad; this.cikis = cikis; this.v8 = new V8Ses(this.tb, ad, cikis); }      // önce söner, sessizken değişir
    const k0 = this.k, m0 = this.my, y0 = this.ky, bekle = degis && k0 > 0; let k1 = k0 + ((g.calis && !bekle ? g.kis : 0) - k0) * 0.5; if ((!g.calis || bekle) && k1 < 0.01) k1 = 0;
    if (g.calis) this.devir.adim(n / HZ, g.gaz, g.hiz, g.vmax, true, g);
    this.k = k1; if (!k0 && !k1) { out.fill(0); if (!g.calis && this.devir.t) this.sifirla(); return; }
    this.my += (g.motor - m0) * 0.3; this.ky += (g.yolDuzey - y0) * 0.3;
    this.v8.al(out, max(150, this.devir.devir), this.devir.yuk, this.devir.ates);
    for (let i = 0; i < n; i++) out[i] *= m0 + (this.my - m0) * i / n;
    if (this.ky > 1e-3 || y0 > 1e-3) this.yol.ekle(out, g.hiz / max(0.1, g.tam), g.kayma, this.ky);
    for (let i = 0; i < n; i++) out[i] = max(-TAVAN, min(TAVAN, out[i] * (durdu ? k0 * max(0, 1 - i / 64) : k0 + (k1 - k0) * (i + 1) / n)));
    if (durdu) this.sifirla();
  }
}
