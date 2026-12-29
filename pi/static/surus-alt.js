/* Zifyr sürüş uygulaması, altı bakış ekranı (cekimler.md): büyütülen canlı görüntü, yerdeki ölçek, notlu fotoğraf.
   surus-cekim.js açar. Not ve işaretler telefonda fotoğrafa işlenir; araca yazılmaz. */
import { el } from './surus-konfor.js';
import { yer, cubuk } from './surus-olcek.js';
const kis = (x, a, b) => Math.max(a, Math.min(b, x)), ZUM = [1, 2, 3, 4];
export const ALT_CSS = `
.ck-goz{position:relative;overflow:hidden;aspect-ratio:4/3;margin:0 0 10px;background:#060708;touch-action:none;cursor:grab}
.kf .ck-goz img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:fill;transform-origin:0 0;user-select:none;-webkit-user-drag:none}
.ck-goz canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.ck-goz p{position:absolute;inset:0;display:grid;place-items:center;margin:0;max-width:none;text-align:center;background:#060708}
.ck-goz p[hidden]{display:none}
.ck-zum{display:flex;align-items:center;gap:10px;margin-bottom:12px}.ck-zum button{flex:none;width:48px;min-height:48px;background:var(--yuzey3);font-size:22px}.ck-zum button:disabled{color:var(--soluk);opacity:.6}.ck-goz:focus-visible{outline:2px solid var(--beyaz);outline-offset:2px}
.kf .ck-stop{min-width:76px;min-height:44px;margin-right:12px;font-weight:700;color:var(--ust);background:#c4231a;clip-path:polygon(12px 0,calc(100% - 12px) 0,100% 50%,calc(100% - 12px) 100%,12px 100%,0 50%)}.kf .ck-stop[hidden]{display:none}
.ck-zum span{flex:1;font-size:15px;line-height:20px}
/* Yatay telefon: görüntü ekranı kaplayıp düğmeleri aşağıda bırakmasın (üstünden kaydırılamaz); düğmeler yanına geçer */
@media (max-height:460px) and (min-width:560px){.kf-govde:has(>.ck-goz){display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:0 16px;align-content:start}.kf-govde>.ck-goz{grid-column:1;grid-row:1/span 12;position:sticky;top:0;align-self:start}.kf-govde:has(>.ck-goz)>:not(.ck-goz){grid-column:2}.kf-govde:has(>.ck-goz) .kf-iki{grid-template-columns:1fr;gap:0}}`;

export class Goz {
  /* K: ölçek geometrisi. degisti: düğme yazıları yenilensin */
  constructor(K, degisti) {
    this.K = K; this.degisti = degisti; this.z = 1; this.u = this.v = 0.5; this.isaret = []; this.donuk = null; this.not = '';
    this.img = el('img', { alt: 'Ön kameradan canlı görüntü', draggable: 'false', onload: () => { this.bos.hidden = true; this.ciz(); }, onerror: () => { if (this.img.getAttribute('src')) { this.bos.textContent = 'Kameradan görüntü gelmiyor'; this.bos.hidden = false; clearTimeout(this.yine); this.yine = setTimeout(() => { if (!this.donuk && this.img.getAttribute('src')) this.img.src = `/stream.mjpg?alt=${Date.now()}`; }, 3000); } } });
    this.ust = el('canvas', { 'aria-hidden': 'true' }); this.bos = el('p', { role: 'status' }, 'Görüntü bekleniyor');
    this.kutu = el('div', { class: 'ck-goz', tabindex: '0', role: 'group', 'data-o': 'goz', 'aria-label': 'Görüntü. Yakınlaştırınca ok tuşlarıyla gez, dondurunca Enter ortaya işaret koyar' }, this.img, this.ust, this.bos);
    let bas = null;
    this.kutu.addEventListener('pointerdown', (e) => { bas = { x: e.clientX, y: e.clientY, u: this.u, v: this.v, kay: false }; this.kutu.setPointerCapture(e.pointerId); });
    this.kutu.addEventListener('pointermove', (e) => { if (!bas) return; const r = this.kutu.getBoundingClientRect(), dx = e.clientX - bas.x, dy = e.clientY - bas.y; if (Math.hypot(dx, dy) > 8) bas.kay = true; if (bas.kay) this.git(bas.u - dx / r.width / this.z, bas.v - dy / r.height / this.z); });
    // Dokunmak: canlıda orayı ortaya alır (sürüklemenin tek dokunuşluk karşılığı), dondurulmuş karede işaret koyar
    this.kutu.addEventListener('pointerup', (e) => {
      if (bas && !bas.kay) { const r = this.kutu.getBoundingClientRect(), u = this.u + ((e.clientX - r.left) / r.width - 0.5) / this.z, v = this.v + ((e.clientY - r.top) / r.height - 0.5) / this.z; if (this.donuk) this.isaretle(u, v); else this.git(u, v); }
      bas = null;
    });
    this.kutu.addEventListener('keydown', (e) => {
      const y = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (y) { e.preventDefault(); this.git(this.u + y[0] * 0.1 / this.z, this.v + y[1] * 0.1 / this.z); }
      else if (e.key === 'Enter' && this.donuk && !e.repeat) this.isaretle(this.u, this.v);
    });
    this.kutu.addEventListener('pointercancel', () => { bas = null; });
    new ResizeObserver(() => this.ciz()).observe(this.kutu);
  }
  isaretle(u, v) { this.isaret = [...this.isaret, [u, v]].slice(-5); this.ciz(); this.degisti(); }
  /* Canlı akış yalnız ekrandayken açıktır */
  canli(ac) { if (this.donuk) { URL.revokeObjectURL(this.donuk); this.donuk = null; } this.isaret = []; this.not = ''; if (ac) { this.bos.textContent = 'Görüntü bekleniyor'; this.bos.hidden = false; this.img.src = `/stream.mjpg?alt=${Date.now()}`; } else this.img.removeAttribute('src'); }
  async dondur() {
    const r = await fetch('/cekim/kare', { cache: 'no-store' }); if (!r.ok) throw new Error(r.status < 500 ? await r.text() : 'Kameradan görüntü gelmiyor');
    const a = URL.createObjectURL(await r.blob()); this.canli(false); this.donuk = a; this.img.src = a;
  }
  git(u, v) { const p = 0.5 / this.z; this.u = kis(u, p, 1 - p); this.v = kis(v, p, 1 - p); this.ciz(); }
  zum(yon) { this.z = ZUM[kis(ZUM.indexOf(this.z) + yon, 0, ZUM.length - 1)]; this.git(this.u, this.v); this.degisti(); }
  oran() { return this.img.naturalWidth ? this.img.naturalWidth / this.img.naturalHeight : 4 / 3; }
  yerde() { return yer(this.K, this.u, this.v, this.oran()); }
  yazi() { const y = this.yerde(); return !y ? 'Ölçek için ortaya yerden bir nokta getir' : y.burundan < 0.02 ? 'Burnun hemen önü' : `Ortası burundan yaklaşık ${Math.round(y.burundan * 100)} cm`; }
  ciz() {
    const w = this.kutu.clientWidth, h = this.kutu.clientHeight, r = devicePixelRatio || 1; if (!w) return;
    this.kutu.style.aspectRatio = this.oran(); this.img.style.transform = `translate(${w / 2 - this.u * w * this.z}px,${h / 2 - this.v * h * this.z}px) scale(${this.z})`;
    this.ust.width = w * r; this.ust.height = h * r; const c = this.ust.getContext('2d'); c.scale(r, r); this.bindir(c, w, h); if (this.bilgi) { const y = this.yazi(), t = this.z > 1 ? `${this.z}× · ${y}` : y; if (this.bilgi.dataset.y !== t) { this.bilgi.dataset.y = t; this.bilgi.textContent = t; } }
  }
  /* Ölçek çubuğu, artı ve işaretler: ekrana da kaydedilen fotoğrafa da aynı işlev çizer */
  bindir(c, w, h) {
    const k = Math.max(1, w / 420), y = this.yerde(), aile = getComputedStyle(document.body).fontFamily; c.lineCap = 'round';
    const cift = (f) => { c.strokeStyle = 'rgb(7 8 10/.75)'; c.lineWidth = 5 * k; f(); c.stroke(); c.strokeStyle = '#eef1f5'; c.lineWidth = 2 * k; f(); c.stroke(); };
    const metin = (s, x, a, hiza = 'center') => { c.font = `600 ${15 * k}px ${aile}`; c.textAlign = hiza; c.lineWidth = 4 * k; c.lineJoin = 'round'; c.strokeStyle = 'rgb(7 8 10/.75)'; c.strokeText(s, x, a); c.fillStyle = '#eef1f5'; c.fillText(s, x, a); };
    if (y) {
      const px = y.metre * w * this.z, cm = cubuk(px, w);
      if (cm) { const L = cm / 100 * px, a = w / 2 - L / 2, b = h / 2, n = cm === 1 || cm === 2 ? cm : 5; cift(() => { c.beginPath(); c.moveTo(a, b); c.lineTo(a + L, b); for (let i = 0; i <= n; i++) { const d = (i === 0 || i === n ? 8 : 4) * k, x = a + L * i / n; c.moveTo(x, b - d); c.lineTo(x, b + d); } }); metin(`${cm} cm`, w / 2, b - 16 * k); }
    } else cift(() => { c.beginPath(); c.moveTo(w / 2 - 9 * k, h / 2); c.lineTo(w / 2 + 9 * k, h / 2); c.moveTo(w / 2, h / 2 - 9 * k); c.lineTo(w / 2, h / 2 + 9 * k); });
    this.isaret.forEach(([u, v], i) => { const x = w / 2 + (u - this.u) * w * this.z, a = h / 2 + (v - this.v) * h * this.z; c.beginPath(); c.arc(x, a, 18 * k, 0, 7); c.strokeStyle = 'rgb(7 8 10/.75)'; c.lineWidth = 6 * k; c.stroke(); c.strokeStyle = '#ff3b2f'; c.lineWidth = 3 * k; c.stroke(); metin(String(i + 1), x + 26 * k, a - 14 * k, 'left'); });
  }
  /* Ekranda görünen bölüm, ölçek, işaretler ve not tek JPEG olur */
  async foto() {
    const i = this.img, W = Math.max(960, Math.min(1920, Math.round(i.naturalWidth / this.z))), H = Math.round(W / this.oran()), n = this.not.trim(), T = el('canvas', { width: W, height: H + (n ? 84 : 48) }), c = T.getContext('2d'), sw = i.naturalWidth / this.z, sh = i.naturalHeight / this.z;
    c.fillStyle = '#060708'; c.fillRect(0, 0, T.width, T.height); c.drawImage(i, this.u * i.naturalWidth - sw / 2, this.v * i.naturalHeight - sh / 2, sw, sh, 0, 0, W, H);
    c.save(); c.beginPath(); c.rect(0, 0, W, H); c.clip(); this.bindir(c, W, H); c.restore();
    const aile = getComputedStyle(document.body).fontFamily, z = new Intl.DateTimeFormat(document.documentElement.lang || 'tr', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date()); c.textAlign = 'left'; c.fillStyle = '#eef1f5';
    if (n) { c.font = `600 28px ${aile}`; c.fillText(n, 20, H + 36, W - 40); } c.font = `20px ${aile}`; c.fillStyle = '#a0a7b1'; c.fillText(`${z}. ${this.yazi()}`, 20, H + (n ? 68 : 32), W - 40);
    return new Promise((ok, hata) => T.toBlob((b) => (b ? ok(b) : hata(new Error('Fotoğraf hazırlanamadı'))), 'image/jpeg', 0.9));
  }
}
