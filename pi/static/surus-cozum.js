/* Zifyr sürüş uygulaması, arızadan çözüme: Tanılama'da koda dokununca açılan ekran.
   İlgili parça küçük 3D modelde yanar, altında çözüm adımları durur. Metin ve parça eşlemesi: ariza-cozum.json. Model: ariza-model.bin (tools/ariza_model.sh).
   Araçta internet yok: çizim kendi WebGL2 kodumuzla, dış kütüphane yok. WebGL yoksa parça adı ve adımlar yine görünür. */
import { renkle } from './surus-tema.js';
const h = (ad, oz = {}, ...ic) => {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'class') e.className = v; else e.setAttribute(k, v === true ? '' : v); }
  e.append(...ic.flat().filter((x) => x != null && x !== false)); return e;
};
const SVG = (yol) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', width: 24, height: 24, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v); const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', yol); s.append(p); return s; };
const AZ = matchMedia('(prefers-reduced-motion: reduce)');

const CSS = `
dialog.czm{border:0;margin:0;padding:0;width:100%;height:100%;max-width:none;max-height:none;background:#0a0b0d;color:#eef1f5;font-size:17px;line-height:24px;overflow:hidden}
dialog.czm::backdrop{background:#060708}
.czm button{-webkit-tap-highlight-color:transparent}.czm :focus-visible{outline:2px solid #fff;outline-offset:2px}
.czm .cer{height:100%;box-sizing:border-box;display:flex;flex-direction:column;max-width:1100px;margin:0 auto;padding:env(safe-area-inset-top) max(16px,env(safe-area-inset-right)) env(safe-area-inset-bottom) max(16px,env(safe-area-inset-left))}
.czm header{display:flex;align-items:flex-start;gap:8px;padding:10px 0;margin-left:-12px}.czm header>button{width:44px;height:44px;display:grid;place-items:center;flex:none}
.czm header>div{flex:1;min-width:0;padding-top:8px}.czm h1{margin:0;font-size:22px;line-height:28px;font-weight:600;text-wrap:balance}
.czm small{display:block;font-size:15px;line-height:20px;color:#a0a7b1}.czm code{font:14px/20px ui-monospace,Menlo,monospace}.czm small.uy{color:#ff8a80}
.czm .ic{flex:1;min-height:0;overflow:hidden auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}
.czm .sah{position:relative;height:min(40vh,330px)}.czm canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:pan-y;cursor:grab}.czm canvas:active{cursor:grabbing}
.czm .sah>p{position:absolute;inset:0;display:grid;place-content:center;margin:0;text-align:center;color:#a0a7b1;font-size:15px}
.czm .cev{position:absolute;bottom:0;width:44px;height:44px;display:grid;place-items:center;color:#a0a7b1}.czm .cev.s{left:-6px}.czm .cev.g{right:-6px}
.czm .prc{display:flex;flex-wrap:wrap;gap:0 20px;padding:0}.czm .prc>*{min-height:44px;display:flex;align-items:center;font-size:16px;color:#a0a7b1;text-align:left}.czm .prc [aria-pressed=true],.czm .prc span{color:#ff8a80;font-weight:600}
.czm .prc button[aria-pressed=true]{text-decoration:underline;text-underline-offset:.3em;text-decoration-thickness:2px}
.czm ol{list-style:none;counter-reset:a;margin:0;padding:12px 0 20px;display:grid;gap:16px}.czm li{counter-increment:a;display:flex;gap:14px;text-wrap:pretty;max-width:60ch}
.czm li::before{content:counter(a);flex:none;width:24px;height:24px;display:grid;place-items:center;transform:skewX(-12deg);background:#20242a;font-size:15px;font-weight:600;font-variant-numeric:tabular-nums}
.czm .kyb{min-height:48px;padding:0 20px;margin-bottom:12px;background:#20242a;color:#fff;font-size:16px;font-weight:600;clip-path:polygon(9px 0,100% 0,calc(100% - 9px) 100%,0 100%)}
.czm .kyb.ana{background:#c4231a;color:var(--ust);margin-right:12px}.czm .bos{flex:1;display:grid;place-content:center;justify-items:center;gap:16px;text-align:center}
@media (min-width:640px) and (orientation:landscape){.czm .ic{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:28px;overflow:hidden;grid-template-rows:minmax(0,1fr)}.czm .sol{display:flex;flex-direction:column;min-height:0}.czm .sah{flex:1;height:auto;min-height:0}.czm .sag{overflow:hidden auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:#3a4049 transparent}.czm header{padding:4px 0}.czm ol{padding-top:4px}}
@media (prefers-reduced-motion:no-preference){dialog.czm[open]{animation:czg .2s cubic-bezier(.2,.8,.2,1)}@keyframes czg{from{opacity:0;transform:scale(.98)}}}`;

/* ---------- Veri: bir kez okunur, hata olursa yeniden denenir ---------- */
let tablo = null, model = null;
const oku = (ad, nasil) => fetch(new URL(ad, import.meta.url)).then((r) => { if (!r.ok) throw new Error(r.status); return r[nasil](); });
export const tabloOku = () => (tablo ??= oku('./ariza-cozum.json', 'json').catch((e) => { tablo = null; throw e; }));
const modelOku = () => (model ??= oku('./ariza-model.bin', 'arrayBuffer').then(coz).catch((e) => { model = null; throw e; }));
function coz(b) {
  const g = new DataView(b), n = g.getUint32(4, true); if (g.getUint32(0, false) !== 0x5a464131) throw new Error('model');
  const m = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 8, n))), k = 8 + n;
  return { ...m, xyz: new Int16Array(b, k, m.kose * 4), uc: new Uint16Array(b, k + m.kose * 8, m.ucgen) };
}

/* ---------- Çizim: gövde kenarları belli saydam siluet, parça önünde ---------- */
const KV = `#version 300 es
in vec3 p;uniform mat4 m;uniform mat3 d;out vec3 q;void main(){vec3 w=p*.01;q=d*w;gl_Position=m*vec4(w,1.);}`;
const KF = `#version 300 es
precision highp float;in vec3 q;uniform vec4 renk;uniform float saydam;out vec4 o;
void main(){vec3 n=normalize(cross(dFdx(q),dFdy(q)));if(n.z<0.)n=-n;if(saydam>.5){float k=pow(1.-n.z,1.6);o=vec4(renk.rgb,renk.a*(.10+k));o.rgb*=o.a;}
else{float i=.42+.58*max(dot(n,normalize(vec3(-.3,.65,.7))),0.);o=vec4(renk.rgb*i,1.);}}`;
class Sahne {
  constructor(tuval, m) {
    this.t = tuval; this.m = m; const g = this.g = tuval.getContext('webgl2', { antialias: true, alpha: true, premultipliedAlpha: true }); if (!g) throw new Error('webgl');
    const go = (tur, s) => { const x = g.createShader(tur); g.shaderSource(x, s); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(x)); return x; };
    const pr = this.pr = g.createProgram(); g.attachShader(pr, go(g.VERTEX_SHADER, KV)); g.attachShader(pr, go(g.FRAGMENT_SHADER, KF)); g.bindAttribLocation(pr, 0, 'p'); g.linkProgram(pr); g.useProgram(pr);
    this.u = Object.fromEntries(['m', 'd', 'renk', 'saydam'].map((x) => [x, g.getUniformLocation(pr, x)]));
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, m.xyz, g.STATIC_DRAW); g.enableVertexAttribArray(0);
    g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ELEMENT_ARRAY_BUFFER, m.uc, g.STATIC_DRAW);
    this.poz = { a: 0, x: 0, y: 0, z: 6, r: 64 }; this.par = 1; this.secili = []; this.oteki = [];
    this.goz = new ResizeObserver(() => this.iste()); this.goz.observe(tuval);
  }
  orta(adlar) { const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const a of adlar) { const [b, n] = this.m.nesne[a]; for (let i = b * 4; i < (b + n) * 4; i += 4) for (let k = 0; k < 3; k++) { const v = this.m.xyz[i + k] / 100; lo[k] = Math.min(lo[k], v); hi[k] = Math.max(hi[k], v); } } return { o: lo.map((v, k) => (v + hi[k]) / 2), boy: Math.hypot(...lo.map((v, k) => hi[k] - v)) }; }
  /* Araç bütünüyle anlaşılır kalsın: küçük parçaya yarım yol yaklaşılır */
  goster(secili, oteki, bak) {
    this.secili = secili; this.oteki = oteki; const { o, boy } = this.orta(secili), y = Math.min(1, boy / 30), b = { ...this.poz }, k = 0.62 * (1 - y);
    let da = bak * Math.PI / 180 - b.a; da = Math.atan2(Math.sin(da), Math.cos(da));
    const s = { a: b.a + da, x: o[0] * k, y: o[1] * k, z: 6 + (o[2] - 6) * k, r: 64 - 24 * (1 - y) }, t0 = performance.now(), sure = AZ.matches || !this.acildi ? 0 : 280; this.acildi = true; cancelAnimationFrame(this.k1);
    const adim = (t) => { const q = sure ? Math.min(1, (t - t0) / sure) : 1, e = 1 - (1 - q) ** 3; for (const n in s) this.poz[n] = b[n] + (s[n] - b[n]) * e; this.ciz(); if (q < 1) this.k1 = requestAnimationFrame(adim); }; adim(t0);
    // Yanma: iki kısa nabız, sonra sabit. Sürekli hareket yok.
    cancelAnimationFrame(this.k2); this.par = 1; if (AZ.matches) return; const n0 = performance.now(), nab = (t) => { const q = Math.max(0, t - n0) / 1100; this.par = q >= 1 ? 1 : 1 - 0.55 * Math.sin(q * 2 * Math.PI) ** 2; this.ciz(); if (q < 1) this.k2 = requestAnimationFrame(nab); }; this.k2 = requestAnimationFrame(nab);
  }
  cevir(a) { cancelAnimationFrame(this.k1); this.poz.a += a; this.iste(); }
  iste() { if (!this.q) { this.q = true; requestAnimationFrame(() => { this.q = false; this.ciz(); }); } }
  ciz() {
    const g = this.g, t = this.t, r = Math.min(2, devicePixelRatio || 1), w = Math.round(t.clientWidth * r), b = Math.round(t.clientHeight * r); if (!w || !b || g.isContextLost()) return;
    if (t.width !== w || t.height !== b) { t.width = w; t.height = b; }
    const p = this.poz, e = 0.44, oran = w / b, sa = Math.sin(p.a), ca = Math.cos(p.a), ce = Math.cos(e), se = Math.sin(e), f = 1 / Math.tan(0.36), uz = p.r * Math.max(1, 1.45 / oran);
    // Göz ekseni: ileri (ekrana doğru) k, sağ s, yukarı u
    const k = [sa * ce, -ca * ce, se], s = [ca, sa, 0], u = [-sa * se, ca * se, ce], c = [p.x, p.y, p.z], nk = (v) => -(v[0] * c[0] + v[1] * c[1] + v[2] * c[2]);
    const M = [s, u, k], T = [nk(s), nk(u), nk(k) - uz], n = 5, fz = 260, A = f / oran, C = -(fz + n) / (fz - n), D = -2 * fz * n / (fz - n), m = new Float32Array(16);
    for (let j = 0; j < 3; j++) { m[j * 4] = A * M[0][j]; m[j * 4 + 1] = f * M[1][j]; m[j * 4 + 2] = C * M[2][j]; m[j * 4 + 3] = -M[2][j]; }
    m[12] = A * T[0]; m[13] = f * T[1]; m[14] = C * T[2] + D; m[15] = -T[2];
    g.viewport(0, 0, w, b); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.uniformMatrix4fv(this.u.m, false, m); g.uniformMatrix3fv(this.u.d, false, new Float32Array([s[0], u[0], k[0], s[1], u[1], k[1], s[2], u[2], k[2]]));
    const nesne = (ad) => { const [kb, , ub, un] = this.m.nesne[ad]; g.vertexAttribPointer(0, 3, g.SHORT, false, 8, kb * 8); g.drawElements(g.TRIANGLES, un, g.UNSIGNED_SHORT, ub * 2); };
    g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE); g.disable(g.DEPTH_TEST); g.uniform1f(this.u.saydam, 1); g.uniform4f(this.u.renk, 0.66, 0.72, 0.82, 0.24); for (const a of this.m.govde) if (!this.secili.includes(a)) nesne(a);
    g.disable(g.BLEND); g.enable(g.DEPTH_TEST); g.uniform1f(this.u.saydam, 0); g.uniform4f(this.u.renk, 0.52, 0.2, 0.18, 1); this.oteki.forEach(nesne);
    g.uniform4f(this.u.renk, 1.25 * this.par, 0.3 * this.par, 0.24 * this.par, 1); this.secili.forEach(nesne);
  }
  kapat() { this.goz.disconnect(); cancelAnimationFrame(this.k1); cancelAnimationFrame(this.k2); this.g.getExtension('WEBGL_lose_context')?.loseContext(); }
}

export class Cozum {
  constructor(uyg) { this.uyg = uyg; document.head.append(h('style', {}, renkle(CSS))); }
  /* Telemetriden: açık ekrandaki kodun son durumu. Arıza düzelince ekranda da görünür. */
  telemetri(kodlar, tur) { this.tur = tur; if (!this.kod) return; const q = kodlar.find((x) => x.kod === this.kod); this.durumYaz(q); }
  durumYaz(q) {
    if (!this.durum) return; const y = !q ? 'Düzeldi, kod artık yok' : q.alt; if (this.durum.dataset.y === y) return; this.durum.dataset.y = y;
    this.durum.className = q?.uy ? 'uy' : ''; this.durum.replaceChildren(h('code', {}, this.kod), `  ${y}`);
  }
  ac(q) {
    if (this.pencere) return; const d = this.pencere = h('dialog', { class: 'czm', 'aria-labelledby': 'czm-ad' }); this.kod = q.kod;
    d.addEventListener('keydown', (e) => e.stopPropagation()); d.addEventListener('close', () => { this.sahne?.kapat(); this.sahne = this.pencere = this.kod = this.durum = null; d.remove(); });
    this.durum = h('small', { role: 'status' });
    this.bas = h('header', {}, h('button', { 'aria-label': 'Arızalara dön', onclick: () => d.close(), autofocus: true }, SVG('M15 4L7 12L15 20')), h('div', {}, h('h1', { id: 'czm-ad' }, q.yazi), this.durum));
    d.append(h('div', { class: 'cer' }, this.bas)); this.durumYaz(q); document.body.append(d); d.showModal(); this.yukle(q, d.firstChild);
  }
  /* Kirli kamera: sahip camı silince ölçüm baştan başlar (pi/kamera_temiz.py) */
  silDug(kod) {
    const kam = { 'C-055': 'on', 'C-056': 'arka' }[kod]; if (!kam) return null;
    const b = h('button', { class: 'kyb ana', onclick: async () => { b.disabled = true; try { const r = await fetch(`/kamera/${kam}/silindi`, { method: 'POST', headers: { 'X-Zifyr': '1' } }); if (!r.ok) throw 0; this.pencere?.close(); this.uyg.soyle('Teşekkürler, sürdükçe yeniden bakılır'); } catch { b.disabled = false; this.uyg.soyle('Yapılamadı, yeniden dene'); b.textContent = 'Olmadı, yeniden dene'; } } }, 'Temizledim'); return b;
  }
  async yukle(q, cer) {
    const yer = h('div', { class: 'bos', role: 'status' }, 'Çözüm açılıyor'); cer.replaceChildren(this.bas, yer);
    let T; try { T = await tabloOku(); } catch { yer.replaceChildren(h('div', { role: 'alert' }, 'Çözüm adımları okunamadı', h('small', {}, 'Araçla bağlantıyı kontrol et.')), h('button', { class: 'kyb', onclick: () => this.yukle(q, cer) }, 'Yeniden dene')); return; }
    if (!cer.isConnected) return;
    const K = T[this.tur]?.[q.kod] || T.kodlar[q.kod];
    if (!K) { yer.replaceChildren(h('div', {}, 'Bu kod için çözüm yazılmamış', h('small', {}, 'Aracı kapatıp aç. Kod kalırsa kartın bağlantılarını kontrol et.'))); return; }
    const P = K.parca.map((a) => T.parcalar[a]), tuval = h('canvas', { role: 'img' }), sah = h('div', { class: 'sah' }, h('p', { role: 'status' }, 'Model yükleniyor')), kayit = q.kay ? h('button', { class: 'kyb', onclick: () => { this.pencere.close(); q.kayTap(); } }, 'Bu kodun kaydını aç') : null;
    const dug = P.length > 1 ? P.map((p, i) => h('button', { onclick: () => sec(i) }, p.ad)) : [h('span', {}, P[0].ad)];
    const sec = (i) => { if (P.length > 1) dug.forEach((e, n) => e.setAttribute('aria-pressed', String(n === i))); tuval.setAttribute('aria-label', `Araç modelinde yanan parça: ${P[i].ad}`); this.sahne?.goster(P[i].dugum, P.filter((_, n) => n !== i).flatMap((p) => p.dugum), P[i].bak); };
    yer.replaceWith(h('div', { class: 'ic' }, h('div', { class: 'sol' }, sah, h('div', { class: 'prc', role: P.length > 1 ? 'group' : null, 'aria-label': P.length > 1 ? 'İlgili parçalar' : null }, dug)), h('div', { class: 'sag' }, h('ol', { 'aria-label': 'Çözüm adımları' }, K.adim.map((a) => h('li', {}, a))), this.silDug(q.kod), kayit)));
    sec(0);
    try {
      const m = await modelOku(); if (!cer.isConnected) return; sah.replaceChildren(tuval, h('button', { class: 'cev s', 'aria-label': 'Modeli sola çevir', onclick: () => this.sahne.cevir(-Math.PI / 6) }, SVG('M14 6L8 12L14 18')), h('button', { class: 'cev g', 'aria-label': 'Modeli sağa çevir', onclick: () => this.sahne.cevir(Math.PI / 6) }, SVG('M10 6L16 12L10 18')));
      this.sahne = new Sahne(tuval, m); let x = null; tuval.addEventListener('pointerdown', (e) => { x = e.clientX; tuval.setPointerCapture(e.pointerId); }); tuval.addEventListener('pointermove', (e) => { if (x == null) return; this.sahne?.cevir(-(e.clientX - x) * 0.011); x = e.clientX; }); for (const o of ['pointerup', 'pointercancel']) tuval.addEventListener(o, () => { x = null; });
      sec(0);
    } catch { if (cer.isConnected) sah.replaceChildren(h('p', {}, 'Model bu telefonda çizilemedi. Adımlar aşağıda.')); }
  }
}
