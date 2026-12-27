/* Kaplama stüdyosunun 3B aracı: gerçek model + üstüne yapışan folyo üçgenleri (mm, model cm). Yalnız bir şey değişince çizer. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

export const BAKIS = { sol: [90, 12], sag: [-90, 12], ust: [180, 84], arka: [180, 20], capraz: [38, 22] };
const RAD = Math.PI / 180;

export class Sahne {
  constructor(yer) {
    const r = this.r = new THREE.WebGLRenderer({ antialias: true });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.3; r.setClearColor(0x2b2f35); r.setPixelRatio(Math.min(2, devicePixelRatio));
    this.tuval = r.domElement; this.tuval.setAttribute('role', 'img'); this.tuval.setAttribute('aria-label', 'Kaplanmış aracın 3B görünümü'); yer.append(this.tuval);
    this.s = new THREE.Scene(); this.cam = new THREE.PerspectiveCamera(32, 1, 0.05, 20); [this.yon, this.egim] = BAKIS.capraz; this.uzak = 1.45;
    this.folyolar = new THREE.Group(); this.folyolar.scale.setScalar(0.001); this.s.add(this.folyolar); this.ortam();
    new ResizeObserver(() => { const w = yer.clientWidth, h = yer.clientHeight; if (!w || !h) return; r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); this.ciz(); }).observe(yer);
    let once = null; const t = this.tuval;
    t.addEventListener('pointerdown', (e) => { once = [e.clientX, e.clientY]; t.setPointerCapture(e.pointerId); });
    t.addEventListener('pointermove', (e) => { if (!once) return; this.yon -= (e.clientX - once[0]) * 0.45; this.egim = Math.max(2, Math.min(88, this.egim + (e.clientY - once[1]) * 0.3)); once = [e.clientX, e.clientY]; this.ciz(); });
    for (const o of ['pointerup', 'pointercancel']) t.addEventListener(o, () => { once = null; });
  }
  ortam() {                                            // beyaz stüdyo: siyahın üstünde koyu gri seçilsin
    const s = new THREE.Scene(), pm = new THREE.PMREMGenerator(this.r);
    s.add(new THREE.Mesh(new THREE.BoxGeometry(20, 8, 20), new THREE.MeshBasicMaterial({ color: 0x3a3e45, side: THREE.BackSide })));
    for (const [w, x, y, z, k] of [[12, 0, 3.6, 0, 8], [10, -6, 2.5, 0, 5], [10, 6, 2.5, 0, 5]]) { const q = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.05, w), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xffffff).multiplyScalar(k) })); q.position.set(x, y, z); s.add(q); }
    this.s.environment = pm.fromScene(s, 0.03).texture; pm.dispose();
    const g = new THREE.DirectionalLight(0xffffff, 1.4); g.position.set(1.5, 3, 2); this.s.add(g, new THREE.HemisphereLight(0xffffff, 0x6a6e75, 0.9));
  }
  async yukle() {
    const draco = new DRACOLoader().setDecoderPath('/s/uc/draco/'), g = await new GLTFLoader().setDRACOLoader(draco).loadAsync('/s/uc/model/zifyr_v3.glb'); draco.dispose();
    const ic = (o) => { for (let q = o; q; q = q.parent) if (/^(2_|5_|7_|9_)/.test(q.name) || /^vida_/.test(q.name)) return true; return false; };      // kabuğun altındakiler çizilmez
    g.scene.traverse((o) => { if (!o.isMesh) return; if (ic(o)) o.visible = false; if (o.material.name === 'mat_body') this.govde = o.material; });
    this.govdeHex = this.govde?.color.getHex(); this.boya();
    g.scene.scale.setScalar(0.01); this.s.add(g.scene); this.ciz();
  }
  /* Renk hesap beklemeden görünür. L: [[anahtar, renk]], ilk öğe zemindir (varsa). Folyoların kesimi araçtan gelince folyo() yerini alır */
  hemen(L) {
    const m = this.folyolar.children;
    if (m.length === L.length && m.every((q, i) => q.name === L[i][0])) m.forEach((q, i) => q.material.color.set(L[i][1]));
    this.zemin = L[0]?.[0] === 'zemin' ? L[0][1] : null; this.boya(); this.ciz();
  }
  boya() { if (this.govde) { if (this.zemin && !this.folyolar.children.length) this.govde.color.set(this.zemin); else this.govde.color.setHex(this.govdeHex); } }
  folyo(L, ad = []) {
    for (const q of [...this.folyolar.children]) { q.geometry.dispose(); q.material.dispose(); this.folyolar.remove(q); }
    for (const [i, f] of L.entries()) {
      if (!f.xyz.length) continue;
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(f.xyz, 3)); g.computeVertexNormals();
      const q = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: f.hex, roughness: 0.78, metalness: 0, side: THREE.DoubleSide })); q.name = ad[i] ?? ''; this.folyolar.add(q);
    }
    this.boya(); this.ciz();
  }
  bak(ad) { [this.yon, this.egim] = BAKIS[ad]; this.ciz(); }
  ciz() {
    if (this.bekler) return; this.bekler = true;
    requestAnimationFrame(() => {
      this.bekler = false; const a = this.yon * RAD, b = this.egim * RAD, u = this.uzak * Math.max(.72 + .32 * Math.sin(b) ** 2, 1.2 / this.cam.aspect);
      this.cam.position.set(Math.sin(a) * Math.cos(b) * u, 0.07 + Math.sin(b) * u, 0.01 + Math.cos(a) * Math.cos(b) * u); this.cam.lookAt(0, 0.07, 0.01); this.r.render(this.s, this.cam);
    });
  }
}
