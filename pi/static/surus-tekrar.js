/* Zifyr sürüş tekrarı: kara kutu kaydını 3D araçla yeniden çizer. Yalnız izlemedir: bu dosyada araca giden hiçbir istek ya da mesaj yoktur.
   Araç, ışıklar ve kalite ayarı test alanındaki Alan sınıfından gelir (surus-alan.js); burada zemin, gidilen yol, sensör yayları ve bakış açısı var. */
import * as THREE from 'three';
import { Alan } from './surus-alan.js';
import { yakin, ara, olculer } from './surus-hesap.js';
import { plan, gecis, kamera } from './surus-yonetmen.js';
const RAD = Math.PI / 180, kis = (x, a, b) => Math.max(a, Math.min(b, x));
export const BAKIS = [['Arkadan', Math.PI * 0.94, 0.42, 1.25], ['Yandan', Math.PI * 0.55, 0.24, 1.2], ['Üstten', Math.PI, 1.45, 2.3], ['Otomatik']];   // ad, yön (burundan), yükseklik açısı, uzaklık

export class Tekrar extends Alan {
  constructor(ayar) {
    super(ayar); this.olcu = ayar.olcu || olculer(); this.bakis = 0; this.donus = 0; this.kalkis = 0; this.kam = null;
    this.tuval.setAttribute('aria-label', 'Aracın 3D tekrarı'); this.tuval.style.touchAction = 'pan-y'; this.tuval.style.cursor = 'grab';
    // Sürükleyince bakış döner; aynı iş için dokunmalık "Görünüş" düğmesi de var (surus-kayit.js)
    let son = null; const t = this.tuval;
    t.addEventListener('pointerdown', (e) => { son = [e.clientX, e.clientY]; t.setPointerCapture(e.pointerId); });
    t.addEventListener('pointermove', (e) => { if (!son || !BAKIS[this.bakis][1]) return; this.donus -= (e.clientX - son[0]) * 0.008; this.kalkis = kis(this.kalkis + (e.clientY - son[1]) * 0.006, -1.2, 1.2); son = [e.clientX, e.clientY]; this.degisti?.(); });
    for (const x of ['pointerup', 'pointercancel']) t.addEventListener(x, () => { son = null; });
  }
  koniYaz() {}
  alanKur() {
    const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); g.fillStyle = '#1b1f24'; g.fillRect(0, 0, 256, 256); g.strokeStyle = '#2f353d'; g.lineWidth = 3; g.strokeRect(0, 0, 256, 256);
    const d = new THREE.CanvasTexture(c); d.wrapS = d.wrapT = THREE.RepeatWrapping; d.repeat.set(400, 400); d.anisotropy = 8; d.colorSpace = THREE.SRGBColorSpace;      // kare = 1 metre
    const z = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ map: d, roughness: 0.92 })); z.rotation.x = -Math.PI / 2; z.receiveShadow = true; this.dunya.add(z); this.zemin = z;
    this.s.fog = new THREE.FogExp2(0x0a0b0d, 0.075); this.r.setClearColor(0x0a0b0d); this.iz = new THREE.Group(); this.dunya.add(this.iz);
    // Sensör yayları: yalnız engel ölçülünce görünür; yaklaştıkça kalınlaşır ve kızarır
    this.yay = this.olcu.sensor.map(([f, r, a]) => {
      const q = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ transparent: true, side: THREE.DoubleSide, depthWrite: false, toneMapped: false })); q.visible = false; q.renderOrder = 4;
      q.userData = { x: -r, z: f - this.olcu.aks, a: a * RAD, d: -1 }; return q;
    });
    this.sens = new THREE.Group(); this.sens.position.y = 0.012; this.sens.add(...this.yay); this.dunya.add(this.sens);
  }
  /* Yeni kayıt: yol şeridi (gidilen kısım açık renk) ve olay halkaları */
  kaydiAc(V, Y, olaylar) {
    this.V = V; this.Y = Y; this.kam = null; this.plan = plan(V.t, Y, V.s.v);
    for (const q of [...this.iz.children]) { q.geometry.dispose(); q.material.dispose(); this.iz.remove(q); }
    const n = Y.x.length, p = new Float32Array(n * 6), ix = [];
    for (let i = 0; i < n; i++) { const c = Math.cos(Y.yon[i]) * 0.014, s = Math.sin(Y.yon[i]) * 0.014; p.set([Y.x[i] + c, 0, Y.z[i] - s, Y.x[i] - c, 0, Y.z[i] + s], i * 6); if (i) { const a = i * 2; ix.push(a - 2, a - 1, a, a, a - 1, a + 1); } }
    const serit = (renk, y, sira) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setIndex(ix); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: renk, side: THREE.DoubleSide, toneMapped: false })); m.position.y = y; m.renderOrder = sira; m.frustumCulled = false; this.iz.add(m); return m; };
    serit(0x4a5059, 0.004, 1); this.gidilen = serit(0xc9ced6, 0.007, 2);
    for (const o of olaylar) { const i = yakin(V.t, o.t), d = new THREE.Mesh(new THREE.RingGeometry(0.39, 0.415, 64), new THREE.MeshBasicMaterial({ color: 0xff3b2f, side: THREE.DoubleSide, toneMapped: false })); d.rotation.x = -Math.PI / 2; d.renderOrder = 3; d.position.set(Y.x[i], 0.009, Y.z[i]); this.iz.add(d); }
  }
  bakisDegis() { this.bakis = (this.bakis + 1) % BAKIS.length; this.donus = this.kalkis = 0; return BAKIS[this.bakis][0]; }
  sensorCiz(u, A) {
    this.sens.position.x = A.x; this.sens.position.z = A.z; this.sens.rotation.y = A.yon;
    this.yay.forEach((q, i) => {
      const m = u?.[i], b = q.userData; q.visible = m != null && m >= 0; if (!q.visible || b.d === m) return; b.d = m;
      const yk = kis((1.5 - m) / 1.25, 0.06, 1), R = Math.max(0.05, m), en = 0.012 + 0.028 * yk, p = [], ix = [];
      for (let k = 0; k <= 10; k++) { const a = b.a + (k / 10 - 0.5) * 30 * RAD, s = -Math.sin(a), c = Math.cos(a); p.push(b.x + s * R, 0, b.z + c * R, b.x + s * (R + en), 0, b.z + c * (R + en)); if (k) { const j = k * 2; ix.push(j - 2, j - 1, j, j, j - 1, j + 1); } }
      q.geometry.dispose(); q.geometry = new THREE.BufferGeometry(); q.geometry.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); q.geometry.setIndex(ix);
      q.material.color.set(m < 0.4 ? 0xff3b2f : m < 0.8 ? 0xff8a80 : 0xc9ced6); q.material.opacity = 0.55 + 0.45 * yk;
    });
  }
  /* x anını çizer. dt: son çizimden beri geçen süre (kamera yumuşatması); 0 ise kamera doğrudan yerine geçer. */
  an(x, dt) {
    const { V, Y } = this; if (!V || !this.hazir || !this.w) return;
    const { t, s } = V, i = yakin(t, x), al = (d) => ara(t, d, x), v = al(s.v) ?? 0, d = al(s.d) ?? 0;
    const A = { x: al(Y.x), z: al(Y.z), yon: al(Y.yon), teker: al(Y.teker), direk: d * RAD, v, frende: (s.fr?.[i] ?? 0) > 0.05 };
    const egim = (al(s.pitch) ?? 0) * RAD, yat = (al(s.roll) ?? 0) * RAD, g = this.arac;
    g.rotation.order = 'YXZ'; g.rotation.set(egim, A.yon, yat); g.position.set(A.x, 0.16 * Math.abs(Math.sin(yat)) + 0.08 * (1 - Math.cos(yat)) + 0.25 * Math.abs(Math.sin(egim)), A.z);   // yatınca zemine gömülmesin
    g.visible = true; this.aracAyna.visible = false;
    for (const q of this.teker) { q.y.rotation.y = q.on ? -A.direk : 0; q.s.rotation.x = A.teker; }
    const sn = Math.sin(A.yon), cs = Math.cos(A.yon);
    this.far.position.set(A.x + sn * 0.27, 0.14, A.z + cs * 0.27); this.far.target.position.set(A.x + sn * 3, 0.02, A.z + cs * 3); this.arkaI.position.set(A.x - sn * 0.34, 0.16, A.z - cs * 0.34); this.ustI.position.set(A.x - sn * 0.3, 1.1, A.z - cs * 0.3); this.ustI.intensity = 5;
    this.isikYaz({ far: 0.6, beyaz: 0.8, kirmizi: 0.9, stop: A.frende || (s.g?.[i] ?? 0) < -0.02 ? 1 : 0.35 }, A);
    this.sensorCiz(s.u?.[i], A); this.gidilen.geometry.setDrawRange(0, Math.max(0, i) * 6);
    // Kamera aracı izler; dönüşlerde gecikerek gelir
    const [, yon, kalk, uz] = BAKIS[this.bakis], K = this.kam, y = dt && K ? K.y + Math.atan2(Math.sin(A.yon - K.y), Math.cos(A.yon - K.y)) * (1 - Math.exp(-4 * dt)) : A.yon;
    this.kam = { y };
    if (yon == null) {
      const c = this.cam, k = kamera(gecis(this.plan, x), x, A, y, this.w / this.h); c.fov = k.fov; c.aspect = this.w / this.h; c.updateProjectionMatrix(); c.position.set(...k.yer); c.lookAt(...k.bak); return this.ciz(dt);
    }
    const a = y + yon + this.donus, e = kis(kalk + this.kalkis, 0.06, 1.5), W = this.w, H = this.h, dar = W / H < 1.1 ? 1.25 : 1, c = this.cam;
    c.fov = 42; c.aspect = W / H; c.updateProjectionMatrix(); c.position.set(A.x + Math.sin(a) * Math.cos(e) * uz * dar, 0.06 + Math.sin(e) * uz * dar, A.z + Math.cos(a) * Math.cos(e) * uz * dar); c.lookAt(A.x, 0.05, A.z); this.ciz(dt);
  }
  ciz(dt) {
    const c = this.cam, W = this.w, H = this.h;
    this.r.setScissorTest(false); this.r.setViewport(0, 0, W, H); this.r.clear(); this.r.render(this.s, c);
    if (dt && !this.cekim) this.olcKalite(dt);
  }
  /* Video için sabit boy; dönen işlev eski boya döndürür. Çekerken çözünürlük düşürülmez. */
  cekimAc(w, h) {
    const { w: w0, h: h0, z, pip, kam } = this; this.cekim = true; this.w = w; this.h = h; this.kam = null; this.r.setPixelRatio(1); this.r.setSize(w, h, false);
    return () => { this.cekim = false; this.kam = kam; this.boyut(w0, h0, z, pip); };
  }
}
