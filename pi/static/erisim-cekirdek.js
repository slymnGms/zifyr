/* Zifyr Erişim sayfasının saf kuralları: yön tarama ve tepki oyunu. Ekrana ve araca dokunmaz; testi tests/test_erisim_js.py (node). */
export const TUR = 5, EN_GEC = 3000;                         // oyundaki tur sayısı; bu kadar ms dokunulmazsa tur böyle sayılır

export const ortanca = (l) => { const s = [...l].sort((a, b) => a - b), n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : null; };
/* Ortanca süreye uyan ilk kademe (kademeler araçtan gelir: pi/tepki.py KADEME) */
export const oner = (ms, kademeler) => { const i = kademeler.findIndex((k) => k.en_cok_ms === null || ms <= k.en_cok_ms); return i < 0 ? kademeler.length - 1 : i; };

/* Işık yanınca dokun. Erken dokunuş turu yakar ama saymaz; süreler yalnız burada, bellekte durur. */
export class Oyun {
  constructor(rastgele = Math.random) { this.r = rastgele; this.hal = 'hazir'; this.sureler = []; this.erken = false; }
  basla(t) { this.sureler = []; this.erken = false; this.kur(t); }
  kur(t) { this.hal = 'bekle'; this.yanacak = t + 1500 + this.r() * 2500; }
  adim(t) {
    if (this.hal === 'bekle' && t >= this.yanacak) { this.hal = 'yandi'; this.t0 = t; this.erken = false; }
    else if (this.hal === 'yandi' && t - this.t0 >= EN_GEC) this.yaz(EN_GEC, t);
  }
  dokun(t) {
    if (this.hal === 'yandi') this.yaz(Math.min(EN_GEC, t - this.t0), t);
    else if (this.hal === 'bekle') { this.erken = true; this.kur(t); }
  }
  yaz(ms, t) { this.sureler.push(ms); if (this.sureler.length >= TUR) this.hal = 'bitti'; else this.kur(t); }
  get sonuc() { return this.hal === 'bitti' ? Math.round(ortanca(this.sureler)) : null; }
}

/* Yönler sırayla yanar. Basılıyken durur: basılan yön parmağın altında değişmesin. İki anahtarda kendiliğinden ilerlemez. */
export class Tarama {
  constructor(yonler, sure = 1500) { this.l = yonler; this.sure = sure; this.i = 0; this.t = null; this.oto = true; }
  get yon() { return this.l[this.i]; }
  sec(yon, t) { const i = this.l.indexOf(yon); if (i >= 0) { this.i = i; this.t = t; } }
  ileri(t) { this.i = (this.i + 1) % this.l.length; this.t = t; }
  adim(t, basili) { if (this.t === null || basili || !this.oto) { this.t = t; return false; } if (t - this.t < this.sure) return false; this.ileri(t); return true; }
}
