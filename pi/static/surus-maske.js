/* Zifyr, videoyu paylaşmadan önce: hız ve g yazısı, istenen yeri kapatma (cekimler.md). surus-cekim.js açar. Her şey telefonda olur, araçtaki
   video değişmez. Kapatılan yer bulanık değil kaba karedir: en çok 6 renk hücresi kalır, geri çevrilemez. Kutu kendi kendine yüz aramaz. */
import { el } from './surus-konfor.js';
import { yaziAn, bindir } from './surus-hesap.js';
import { kaydet, videoTuru } from './surus-video.js';
const EN_AZ = 0.05, HAZIR = 0.22, HUCRE = 6;
const kis = (x, a, b) => Math.max(a, Math.min(b, x));

/* Kutular görüntünün oranıyla tutulur: {x, y, w, h} 0…1. Tests: tests/test_panel_cekim.py node ile sınar. */
export function kutuYap(x0, y0, x1, y1) {
  let [x, y, w, h] = [Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0)];
  if (w < EN_AZ && h < EN_AZ) { w = h = HAZIR; x = x0 - w / 2; y = y0 - h / 2; }      // sürüklemeden dokunuş: hazır boy
  return sigdir({ x, y, w: Math.max(w, EN_AZ), h: Math.max(h, EN_AZ) });
}
export function sigdir(k) { const w = kis(k.w, EN_AZ, 1), h = kis(k.h, EN_AZ, 1); return { x: kis(k.x, 0, 1 - w), y: kis(k.y, 0, 1 - h), w, h }; }
export function boyla(k, kat) { const w = kis(k.w * kat, EN_AZ, 1), h = kis(k.h * kat, EN_AZ, 1); return sigdir({ x: k.x + (k.w - w) / 2, y: k.y + (k.h - h) / 2, w, h }); }
export function bul(kutular, x, y) { for (let i = kutular.length - 1; i >= 0; i--) { const k = kutular[i]; if (x >= k.x && x <= k.x + k.w && y >= k.y && y <= k.y + k.h) return i; } return -1; }
/* Aracın ölçümü (video.olcum_oku) → surus-hesap.js'in beklediği sütunlar */
export const olcumSutun = (o) => (o?.t.length > 1 ? { t: o.t, s: { v: o.v, ax: o.g, ay: o.g.map(() => 0) } } : null);

function kapla(c, ara, W, H, k) {
  const x = Math.floor(k.x * W), y = Math.floor(k.y * H), w = Math.ceil(k.w * W), h = Math.ceil(k.h * H), n = w >= h ? HUCRE : Math.max(1, Math.round(HUCRE * w / h)), m = h >= w ? HUCRE : Math.max(1, Math.round(HUCRE * h / w)), a = ara.getContext('2d');
  ara.width = 48; ara.height = 48; a.imageSmoothingEnabled = true; a.drawImage(c.canvas, x, y, w, h, 0, 0, 48, 48); a.drawImage(ara, 0, 0, 48, 48, 0, 0, n, m);
  c.imageSmoothingEnabled = false; c.drawImage(ara, 0, 0, n, m, x, y, w, h); c.imageSmoothingEnabled = true;
}

export const MASKE_CSS = `
.mk{display:grid;gap:14px}.mk canvas{display:block;width:auto;max-width:100%;height:auto;max-height:52dvh;margin:auto;background:#060708;touch-action:none;cursor:crosshair}
.mk input[type=range]{width:100%;height:44px;margin:0;accent-color:var(--vurgu,#ff3b2f)}.mk .mk-uc{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.mk p{margin:0}
.mk progress{width:100%;height:6px;accent-color:var(--vurgu,#ff3b2f)}`;

export class Duzenle {
  constructor(x, olcumVar) {
    this.x = x; this.kutular = []; this.secili = -1; this.yazi = false; this.durum = 'hazirlaniyor'; this.o = null; this.ara = document.createElement('canvas');
    this.v = el('video', { src: `/cekim/${x.id}/video`, muted: true, playsinline: true, preload: 'auto' }); this.v.muted = true;
    this.T = el('canvas', { role: 'img', 'aria-label': 'Video önizlemesi', width: '640', height: '480' }); this.c = this.T.getContext('2d');
    this.kay = el('input', { type: 'range', min: '0', max: '1000', value: '0', 'aria-label': 'Videonun yeri', oninput: () => { if (this.v.duration) this.v.currentTime = this.kay.value / 1000 * this.v.duration; } });
    this.alt = el('div', { class: 'mk' }); this.kok = el('div', { class: 'mk' }, this.T, this.kay, this.alt);
    this.v.addEventListener('loadeddata', () => { this.T.width = this.v.videoWidth & ~1; this.T.height = this.v.videoHeight & ~1; this.durum = 'duzen'; this.kare(); this.ciz(); });
    this.v.addEventListener('seeked', () => this.durum !== 'yapiliyor' && this.kare());
    this.v.addEventListener('error', () => { if (this.bitti) return; this.durum = 'hata'; this.neden = 'Video açılamadı. Bağlantıyı kontrol edip yeniden aç.'; this.ciz(); });
    this.T.addEventListener('pointerdown', (e) => { if (this.durum !== 'duzen') return; this.T.setPointerCapture(e.pointerId); this.bas = this.yer(e); this.gecici = null; });
    this.T.addEventListener('pointermove', (e) => { if (!this.bas) return; const [x1, y1] = this.yer(e), k = kutuYap(...this.bas, x1, y1); this.gecici = Math.abs(x1 - this.bas[0]) + Math.abs(y1 - this.bas[1]) > EN_AZ ? k : null; this.kare(); });
    this.T.addEventListener('pointerup', (e) => { if (!this.bas) return; const [x0, y0] = this.bas, i = this.gecici ? -1 : bul(this.kutular, x0, y0); this.bas = null;
      if (i >= 0) this.secili = i; else { this.kutular.push(this.gecici || kutuYap(x0, y0, ...this.yer(e))); this.secili = this.kutular.length - 1; } this.gecici = null; this.kare(); this.ciz(); });
    this.T.addEventListener('pointercancel', () => { this.bas = this.gecici = null; this.kare(); });
    if (olcumVar) fetch(`/cekim/${x.id}/olcum`).then((r) => (r.ok ? r.json() : null)).then((d) => { this.o = olcumSutun(d); this.yazi = !!this.o; this.kare(); this.ciz(); }).catch(() => {});
    this.ciz();
  }
  yer(e) { const r = this.T.getBoundingClientRect(); return [kis((e.clientX - r.left) / r.width, 0, 1), kis((e.clientY - r.top) / r.height, 0, 1)]; }
  kare() {
    const { c, T } = this, W = T.width, H = T.height; if (this.v.readyState < 2) return;
    c.drawImage(this.v, 0, 0, W, H); const L = this.gecici ? [...this.kutular, this.gecici] : this.kutular; for (const k of L) kapla(c, this.ara, W, H, k);
    if (this.yazi && this.o) bindir(c, W, H, yaziAn(this.o.t, this.o.s, this.v.currentTime), getComputedStyle(document.body).fontFamily);
    if (this.durum === 'duzen') L.forEach((k, i) => { c.lineWidth = Math.max(2, W / 260); c.strokeStyle = i === this.secili || k === this.gecici ? '#ff3b2f' : '#eef1f5'; c.strokeRect(k.x * W, k.y * H, k.w * W, k.h * H); });
  }
  dugme(yazi, f, tur = 'ikinci') { return el('button', { type: 'button', class: `kf-${tur}`, onclick: f }, yazi); }
  degis(f) { f(); this.kare(); this.ciz(); }
  ciz() {
    const s = this.secili, k = this.kutular[s], D = this.durum; this.kay.hidden = D !== 'duzen';
    this.alt.replaceChildren(...[
      D === 'hazirlaniyor' && el('p', { role: 'status' }, 'Video açılıyor'),
      D === 'hata' && el('p', { role: 'alert' }, this.neden),
      D === 'duzen' && [el('p', {}, k ? 'Kutu videonun başından sonuna aynı yeri kapatır.' : 'Görünmesini istemediğin yere dokun ya da parmağınla çerçeve çiz.'),
        k && el('div', { class: 'mk-uc' }, this.dugme('Küçült', () => this.degis(() => { this.kutular[s] = boyla(k, 1 / 1.25); })), this.dugme('Büyüt', () => this.degis(() => { this.kutular[s] = boyla(k, 1.25); })), this.dugme('Kutuyu sil', () => this.degis(() => { this.kutular.splice(s, 1); this.secili = this.kutular.length - 1; }))),
        this.o && el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'aria-checked': this.yazi, onclick: () => this.degis(() => { this.yazi = !this.yazi; }) }, el('span', {}, 'Hız ve g yazısı'), el('b', {}, this.yazi ? 'Açık' : 'Kapalı')),
        videoTuru() ? this.dugme('Videoyu hazırla', () => this.yap(), 'ana') : el('p', { role: 'status' }, 'Bu tarayıcı video kaydedemiyor. Güncel Safari ya da Chrome ile dene.'),
        el('p', { class: 'kf-gri' }, 'Yüzleri kendi bulmaz ve hareket edeni izlemez. Paylaşmadan önce videoyu baştan sona izle.')],
      D === 'yapiliyor' && [el('p', { role: 'status' }, this.gizli ? 'Bu sekme arkada, video bekliyor.' : 'Video hazırlanıyor. Ekranı açık tut.'), this.cubuk = el('progress', { max: '1', value: '0', 'aria-label': 'İlerleme' }), this.dugme('Vazgeç', () => this.kes.abort())],
      D === 'bitti' && [el('p', { role: 'status' }, 'Video hazır.'), el('a', { class: 'kf-ana', href: this.url, download: `zifyr-${this.x.id}-paylas.${this.tur}` }, 'Telefona kaydet'), this.dugme('Düzenlemeye dön', () => { this.durum = 'duzen'; this.kare(); this.ciz(); })],
    ].flat(2).filter(Boolean));
  }
  async yap() {
    const v = this.v; this.durum = 'yapiliyor'; this.gizli = false; this.kes = new AbortController(); this.ciz();
    try {
      v.currentTime = 0; await new Promise((r) => v.addEventListener('seeked', r, { once: true })); this.kare(); await v.play();
      const b = await kaydet(this.T, 30, v.duration, this.kes.signal, (o, evre) => {
        const g = evre === 'gizli'; if (g !== this.gizli) { this.gizli = g; if (g) v.pause(); else v.play(); this.ciz(); } this.cubuk.value = o;
      }, async () => this.kare());
      if (this.url) URL.revokeObjectURL(this.url); this.url = URL.createObjectURL(b); this.tur = b.type.includes('mp4') ? 'mp4' : 'webm'; this.durum = 'bitti';
    } catch (e) { this.durum = e.name === 'AbortError' ? 'duzen' : 'hata'; this.neden = 'Video hazırlanamadı. Sayfayı kapatıp yeniden dene.'; }
    v.pause(); this.kare(); this.ciz();
  }
  kapat() { this.bitti = true; this.kes?.abort(); this.v.pause(); this.v.removeAttribute('src'); this.v.load(); if (this.url) URL.revokeObjectURL(this.url); }
}
