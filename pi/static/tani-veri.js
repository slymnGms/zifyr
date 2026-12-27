/* Zifyr Tanı: ölçümün geldiği üç yer: canlı akış (/ws/tani), kara kutu kaydı (/kayit/…/veri) ve pakete gömülü örnek kayıt. Hepsi aynı kareyi verir:
   { t, o, g, led, dtc, can }. Eksik değer null kalır, hiçbir yerde tamamlanmaz. Ekrana dokunmaz; node ile de çalışır. */
import { Beklenen } from './tani-model.js';

const PENCERE = 60, PARK = ['F1', 'F2', 'F3', 'F4', 'SFL', 'SRL', 'SRR', 'SFR', 'R1', 'R2', 'R3', 'R4'];
/* Karşılaştırma: dünyanın bildirdiği gerçek (yalnız benzetimde) modelin tahmininden önce gelmez; ikisi ayrı şeydir. Hareket modelden, uzaklık ve ısı dünyadan */
const birlestir = (model, g) => { const b = { ...(model || {}) }; if (g) for (const k in g) if (/^(park|kart)\./.test(k)) b[k] = g[k]; return b; };

/* Son 60 saniye */
export class Tampon {
  constructor(sn = PENCERE + 2) { this.L = []; this.sn = sn; this.model = new Beklenen(); }
  ekle(k) { k.b = birlestir(this.model.ver(k.t, k.o), k.g); this.L.push(k); while (this.L.length && k.t - this.L[0].t > this.sn) this.L.shift(); return k; }
  sil() { this.L = []; this.model.sil(); }
  /* [t, ölçülen, beklenen] */
  seri(k, son = this.L.at(-1)?.t) { const c = []; for (const q of this.L) if (q.t <= son && son - q.t <= PENCERE) { const v = q.o[k], x = Array.isArray(v) ? v[0] : v; c.push([q.t, typeof x === 'number' ? x : null, typeof q.b?.[k] === 'number' ? q.b[k] : null]); } return c; }
}

/* ---------- Kayıt: kara kutu ya da örnek ---------- */
class Kayit {
  /* O: kare başına ölçümler · G: kare başına benzetim dünyasındaki doğru değerler ya da null */
  constructor(t, olaylar, O, G = null) {
    this.t = t; this.bas = t[0] ?? 0; this.sure = t.length ? t.at(-1) - this.bas : 0; this.olaylar = olaylar; this.O = O;
    const m = new Beklenen(); this.bek = t.map((x, i) => birlestir(m.ver(x, O[i]), G && G[i]));
  }
  sira(t) { let a = 0, b = this.t.length - 1; while (a < b) { const o = (a + b + 1) >> 1; if (this.t[o] <= t) a = o; else b = o - 1; } return a; }
  seri(k, son) { const c = [], j = this.sira(son); for (let i = j; i >= 0 && son - this.t[i] <= PENCERE; i--) { const v = this.O[i][k], x = Array.isArray(v) ? v[0] : v; c.push([this.t[i], typeof x === 'number' ? x : null, typeof this.bek[i][k] === 'number' ? this.bek[i][k] : null]); } return c.reverse(); }
}

export class KaraKutu extends Kayit {
  constructor(d, kodTablosu = {}) {
    const s = d.s;
    const O = d.t.map((_, i) => {
      const x = (k) => s[k]?.[i] ?? null, o = { gaz: x('g') === null ? null : x('g') * 100, gaz_istek: x('gi') === null ? null : x('gi') * 100, dir: x('d'), hiz: x('v') === null ? null : x('v') * 3.6, 'pil.v': x('e'), 'pil.a': x('i'), 'pil.pct': x('pc'), 'pil.c': x('sb'), 'pi.c': x('sp'), 'gps.uydu': x('sat') };
      if (o['pil.v'] !== null && o['pil.a'] !== null) o['pil.w'] = o['pil.v'] * o['pil.a'];
      for (const k of ['ax', 'ay', 'az', 'gx', 'gy', 'gz', 'gt', 'pitch', 'roll']) o['imu.' + k] = x(k);
      (x('hc') || []).forEach((v, j) => { o['pil.h' + (j + 1)] = v; }); ['F', 'M', 'R'].forEach((z, j) => { o[`kart.${z}.c`] = x('sk')?.[j] ?? null; });
      PARK.forEach((id, j) => { const u = x('u') ? x('u')[j] : -1; o['park.' + id] = u > 0 ? u : null; o['park_st.' + id] = u === null ? 'clear' : u > 0 ? 'ok' : u === 0 ? 'near' : 'lost'; });
      return o;
    });
    super(d.t, (d.olaylar || []).map((e) => ({ t: e.t, ad: e.metin || e.ad, kod: e.kod })), O);
    this.kodlar = d.kodlar || []; this.tablo = kodTablosu;
  }
  kare(t) {
    const i = this.sira(t), acik = new Set(); for (const [z, a, k] of this.kodlar) { if (z > this.t[i]) break; a.forEach((x) => acik.add(x)); k.forEach((x) => acik.delete(x)); }
    return { t: this.t[i], o: this.O[i], b: this.bek[i], led: null, can: null, dtc: [...acik].map((code) => ({ code, text: this.tablo[code]?.[0] || '', sev: this.tablo[code]?.[1] || 'B' })) };
  }
}

/* Örnek kayıt (tani-demo.json, tools/tani_demo.py): sütun sütun; tek değerli sütun bir kez yazılır */
export class Ornek extends Kayit {
  constructor(d) { const coz = (S) => d.t.map((_, i) => { const o = {}; for (const k in S) o[k] = S[k].length === 1 ? S[k][0] : S[k][i]; return o; }); super(d.t, d.olaylar, coz(d.o), d.g && coz(d.g)); this.d = d; }
  kare(t) {
    const i = this.sira(t), d = this.d, son = (L) => { let r = null; for (const x of L || []) { if (x[0] > i) break; r = x[1]; } return r; }, c = son(d.can);
    return { t: this.t[i], o: this.O[i], b: this.bek[i], led: son(d.led), dtc: son(d.dtc) || [], can: c && { no: i, dugum: c.dugum, ham: c.ham, satir: c.s.map(([j, hz, yas, deger]) => ({ ...d.kareler[j], hz, yas, deger })) } };
  }
}

/* ---------- Canlı akış ---------- */
export class Canli {
  constructor({ selam, kare, hal }) { this.al = { selam, kare, hal }; this.bekle = 500; this.can = { acik: false, suz: null }; this.ac(); }
  ac() {
    const w = this.w = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/tani`);
    w.onmessage = (e) => { let d; try { d = JSON.parse(e.data); } catch { return; } this.son = performance.now(); if (d.type === 'selam') { this.bekle = 500; this.al.selam(d); this.canYolla(); } else if (d.type === 'tani') this.al.kare(d); else if (d.type === 'hata') this.al.hal('hata'); };
    w.onclose = (e) => { if (this.bitti) return; this.al.hal(e.code === 4401 ? 'yetki' : 'kopuk'); if (e.code !== 4401) this.z = setTimeout(() => this.ac(), this.bekle); this.bekle = Math.min(4000, this.bekle * 2); };
  }
  yolla(d) { if (this.w.readyState === 1) this.w.send(JSON.stringify(d)); }
  canYolla() { this.yolla({ type: 'can', ...this.can }); }
  canIste(acik, suz) { if (this.can.acik === acik && this.can.suz === suz) return; this.can = { acik, suz }; this.canYolla(); }
  /* İki yoldan birden: açık bağlantı ve ayrı istek. Biri takılırsa öbürü durdurur */
  async dur() { this.yolla({ type: 'stop' }); const r = await fetch('/api/dur', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}', keepalive: true, signal: AbortSignal.timeout(4000) }); if (!r.ok) throw new Error(r.status); }
  kapat() { this.bitti = true; clearTimeout(this.z); this.w.close(); }
}
const json = async (y) => { const r = await fetch(y); if (!r.ok) throw new Error(r.status); return r.json(); };
export const kayitListesi = () => json('/kayit/liste');
export const kayitAc = async (id, tablo) => new KaraKutu(await json(`/kayit/${id}/veri`), tablo);
export const ornekAc = async () => new Ornek(await json(new URL('./tani-demo.json', import.meta.url)));
