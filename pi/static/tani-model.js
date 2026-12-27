/* Zifyr Tanı: aracın benzetim modeli (../../tani.md § Karşılaştır). Aynı gaz ve direksiyonla modelin beklediği hız, dönme, ivme ve akım.
   simulasyon/ayarla.py → Oynatici ve canli_ikiz.py → Karsilastir ile aynı hesap, düz zeminde; simulasyon/tests/test_tani_urun.py ikisini aynı sürüşle karşılaştırır.
   Model her PENCERE saniyede ölçülen hızdan yeniden başlar: küçük hata birikmez, fark aracın şu anki davranışını gösterir. */
export const ARAC = { aks: 0.329, tam: 8.0, tau: 0.45, kalkis: 4.5, birak: 3.5, surt: 0.35, fren: 9.0, dir: 24.0, servo: 0.12, mu: 0.9, yuv: 0.6, bosA: 0.9, gazA: 14.0 };
const G = 9.81, ADIM = 0.005, PENCERE = 1.0, R = Math.PI / 180, kis = (x, a, b) => Math.max(a, Math.min(b, x)), yonlu = (b, y) => (y < 0 || Object.is(y, -0) ? -Math.abs(b) : Math.abs(b));

export class Dunya {
  constructor(p = ARAC, v = 0) { this.p = p; this.v = this.w = v; this.a = this.donus = this.servo = 0; this.ileri = v >= -0.02; this.notr = 0; this.cekis = this.fren = 0; }
  adim(gaz, dir) {
    const p = this.p, dt = ADIM, x = kis(gaz, -1, 1);
    this.cekis = this.fren = 0;                        // motor sürücüsü: ileri, fren, geri kipi (kopru.Esc)
    if (Math.abs(x) < 0.02) this.notr = Math.abs(this.v) < 0.1 ? this.notr + dt : 0;
    else if (x > 0) { this.ileri = true; this.notr = 0; this.cekis = x; } else { if (this.ileri && this.notr >= 0.1) this.ileri = false; if (this.ileri) { this.notr = 0; this.fren = -x; } else this.cekis = x; }
    const h = dt / p.servo; this.servo += kis(kis(dir, -1, 1) - this.servo, -h, h);
    const { cekis: c, fren: f } = this, v0 = this.v, tut = p.mu * G; let istek;
    if (f > 0.02) istek = this.w ? -yonlu(Math.min(f * p.fren, Math.abs(this.w) / dt), this.w) : 0;
    else if (c > 0.02) istek = kis((c * p.tam - this.w) / p.tau, -p.birak, p.kalkis);
    else if (c < -0.02) istek = kis((c * p.tam - this.w) / p.tau, -p.kalkis, p.birak);
    else istek = this.w ? -yonlu(Math.min(p.yuv + p.surt * Math.abs(this.w), Math.abs(this.w) / dt), this.w) : 0;
    const enCok = tut / Math.max(Math.abs(this.v), 1e-3), oran = kis((this.v * Math.tan(this.servo * p.dir * R)) / p.aks, -enCok, enCok), boy = tut * Math.sqrt(Math.max(0.05, 1 - ((this.v * oran) / tut) ** 2));
    if (Math.abs(istek) <= boy && Math.abs(this.w - this.v) < 0.05) { this.v += istek * dt; this.w = this.v; }
    else {                                             // patinaj ya da kilitlenme
      const fark = this.w + istek * dt - this.v, it = yonlu(boy, fark); this.v += it * dt;
      let w = this.w + (istek - 0.8 * it) * 5 * dt; const sinir = Math.abs(c) > 0.02 ? Math.abs(c) * p.tam : 0;
      if (f > 0.02 || !sinir) w = w * this.w <= 0 ? 0 : w; else if (Math.abs(w) > sinir) w = yonlu(sinir, w);
      this.w = (w - this.v) * fark < 0 ? this.v : w;
    }
    this.donus = -oran; this.a = (this.v - v0) / dt;
  }
}

/* Ekrandaki ölçümle (o) beslenir, aynı anahtarlarla beklenen değerleri verir. Ölçüm yoksa, araç kilitliyse ya da akış kesilirse baştan başlar ve null döner */
export class Beklenen {
  constructor(p = ARAC) { this.p = p; this.sil(); }
  sil() { this.t = this.d = null; this.gecmis = []; }
  basla(t, v) {
    this.d = new Dunya(this.p, 0); this.bas = t;        // son yarım saniyenin komutları önden: servo ve motor o anki hâlinde olsun
    const L = this.gecmis; for (let i = 0; i < L.length; i++) { const son = i + 1 < L.length ? L[i + 1][0] : t; for (let n = Math.min(100, Math.round((son - L[i][0]) / ADIM)); n > 0; n--) this.d.adim(L[i][1], L[i][2]); }
    this.d.v = this.d.w = v; this.d.ileri = v >= -0.02;
  }
  ver(t, o) {
    const g = (o.gaz ?? 0) / 100, s = (o.dir ?? 0) / this.p.dir, dt = this.t === null ? 0 : t - this.t;
    if (typeof o.hiz !== 'number' || o.kilitli || !(dt >= 0 && dt < 0.5)) { this.sil(); this.t = t; return null; }
    let v = o.hiz / 3.6; if (g < -0.02 && (!this.d || !this.d.ileri)) v = -Math.abs(v);
    if (!this.d || t - this.bas >= PENCERE) this.basla(t - dt, this.d ? this.sonV : v);
    for (let n = Math.round(dt / ADIM); n > 0; n--) this.d.adim(g, s);
    this.gecmis.push([t, g, s]); while (t - this.gecmis[0][0] > 0.5) this.gecmis.shift();
    this.t = t; this.sonV = v; const d = this.d;
    return { hiz: d.v * 3.6, 'imu.gz': d.donus / R, 'imu.ax': d.a / G, 'imu.ay': (d.v * d.donus) / G, 'pil.a': this.p.bosA + this.p.gazA * Math.abs(d.cekis) ** 1.5 };
  }
}

/* Farkın olağan payı: bunun içi modelin ve ölçümün kendi hatasıdır (canli_ikiz.py → _bak ile aynı eşikler) */
export const PAY = { hiz: (b) => (0.12 + (0.08 * Math.abs(b)) / 3.6) * 3.6, 'imu.gz': (b) => 8 + 0.25 * Math.abs(b), 'imu.ax': () => 0.25, 'imu.ay': (b) => 0.08 + 0.25 * Math.abs(b), 'pil.a': (b) => 1.5 + 0.25 * Math.abs(b), park: (b, v) => 0.05 + 0.5 * Math.abs(v || 0), kart: () => 3 };
/* v: aracın hızı (m/sn). On iki sensör sırayla dinlenir; okuma yarım saniye eski olabilir, araç hızlandıkça park payı büyür */
export function fark(k, olculen, beklenen, v = 0) {
  if (typeof olculen !== 'number' || typeof beklenen !== 'number') return null;
  const pay = (PAY[k] || PAY[k.split('.')[0]] || (() => Infinity))(beklenen, v), f = olculen - beklenen; return { f, pay, buyuk: Math.abs(f) > pay };
}
