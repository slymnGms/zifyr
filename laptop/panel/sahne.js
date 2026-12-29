/* Zifyr masa paneli: 3B sahne. Model ve konumlar ../../pi/static/uc/model içindendir, hiçbir parçası uydurulmaz.
   Model santim: x sol, y yukarı, z burun. Hız, direksiyon, ışık ve park sensörleri canlı veriden gelir; veri yoksa araç durur ve ışıkları söner. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

const RAD = Math.PI / 180, KIRMIZI = new THREE.Color(0xff3b2f), AZ = matchMedia('(prefers-reduced-motion: reduce)');
export const KARTLAR = { M: 'ana_kart', F: 'zone_F', R: 'zone_R' };
const OZEL = { ana_kart: 1, zone_F: 1, zone_R: 1, pi5: 1, guc_karti: 1, motor_karti: 1, kamera_karti: 1 };
/* Bakışlar: yön (0 = burundan), eğim, uzaklık (cm), hedef, gövde (1 dolu, 0 saydam) */
const BAKIS = {
  acilis: [38, 14, 128, [0, 7, 0], 1], surus: [38, 15, 162, [0, 6, 0], 1], kartlar: [52, 40, 156, [0, 7, 0], 0], olcum: [66, 26, 172, [0, 7, 0], 0],
  sistem: [146, 17, 165, [0, 7, 0], 1], kullan: [180, 19, 150, [0, 12, 10], 1],
};
const yak = (a, b, hiz, dt) => a + (b - a) * (1 - Math.exp(-hiz * dt));

function birlestir(L) {
  let nv = 0, ni = 0; for (const m of L) { const g = m.geometry; nv += g.attributes.position.count; ni += g.index ? g.index.count : g.attributes.position.count; }
  const p = new Float32Array(nv * 3), n = new Float32Array(nv * 3), ix = new Uint32Array(ni), v = new THREE.Vector3(), nm = new THREE.Matrix3(); let a = 0, b = 0;
  for (const m of L) {
    const g = m.geometry, P = g.attributes.position; if (!g.attributes.normal) g.computeVertexNormals(); const N = g.attributes.normal; nm.getNormalMatrix(m.matrixWorld);
    for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld).toArray(p, (a + i) * 3); v.fromBufferAttribute(N, i).applyMatrix3(nm).normalize().toArray(n, (a + i) * 3); }
    const k = g.index ? g.index.count : P.count; for (let i = 0; i < k; i++) ix[b + i] = (g.index ? g.index.getX(i) : i) + a;
    a += P.count; b += k;
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(n, 3)); g.setIndex(new THREE.BufferAttribute(ix, 1)); return g;
}
const holo = () => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { kat: { value: 1 }, tara: { value: 99 }, renk: { value: new THREE.Color(0x9fb4cc) }, kir: { value: KIRMIZI } },
  vertexShader: 'varying vec3 n,g,d;void main(){d=position;vec4 p=modelViewMatrix*vec4(position,1.);n=normalMatrix*normal;g=-p.xyz;gl_Position=projectionMatrix*p;}',
  fragmentShader: `varying vec3 n,g,d;uniform float kat,tara;uniform vec3 renk,kir;void main(){float k=pow(1.-abs(dot(normalize(n),normalize(g))),2.2);float s=.72+.28*step(.5,fract(d.y*1.6));
    float t=exp(-pow((d.z-tara)*.55,2.));gl_FragColor=vec4(mix(renk,kir,min(1.,t*1.4)),(.018+.36*k*s)*kat+t*.55*kat);}` });
const isikDoku = () => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'), d = x.createRadialGradient(32, 32, 0, 32, 32, 32); d.addColorStop(0, 'rgba(255,255,255,1)'); d.addColorStop(.3, 'rgba(255,255,255,.35)'); d.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = d; x.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); };

export class Sahne {
  constructor(tuval) {
    const r = this.r = new THREE.WebGLRenderer({ canvas: tuval, antialias: true, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.2; r.localClippingEnabled = true; r.setClearColor(0x060708);
    this.zayif = (navigator.hardwareConcurrency || 4) <= 4; this.oran = Math.min(this.zayif ? 1 : 2, devicePixelRatio); r.setPixelRatio(this.oran);
    this.s = new THREE.Scene(); this.s.fog = new THREE.Fog(0x060708, 170, 420); this.cam = new THREE.PerspectiveCamera(30, 1, 2, 900);
    this.arac = new THREE.Group(); this.s.add(this.arac); this.ayna = new THREE.Group(); this.ayna.scale.y = -1; this.s.add(this.ayna);
    this.duzlem = new THREE.Plane(new THREE.Vector3(0, 0, 1), -40); this.kurOran = 0; this.kurHedef = 0;
    this.bakis = 'acilis'; this.b = { yon: 70, egim: 8, uz: 175, h: new THREE.Vector3(0, 6, 0), govde: 1 }; this.don = 0; this.elle = [0, 0]; this.kay = [0, 0]; this.kayS = [0, 0];
    this.tel = null; this.v = 0; this.yol = new THREE.Vector2(); this.bas = 0; this.dir = 0; this.sec = null; this.canli = 0; this.kes = []; this.isimler = {};
    this.ortam(); this.dokun(tuval); addEventListener('resize', () => this.boyut()); this.boyut();
    this.son = performance.now(); this.t = 0; this.kareler = []; const don = (z) => { requestAnimationFrame(don); this.kare(z); }; requestAnimationFrame(don);
  }
  boyut() { const w = innerWidth, h = innerHeight; this.w = w; this.h = h; this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); }
  /* Aracın ortası, menü ile göstergelerin arasındaki boşluğa kayar */
  kaydir(x, y) { this.kay = [x, y]; }
  dokun(c) {
    let b = null; c.addEventListener('pointerdown', (e) => { b = [e.clientX, e.clientY, ...this.elle]; c.setPointerCapture(e.pointerId); });
    c.addEventListener('pointermove', (e) => { if (b) this.elle = [b[2] - (e.clientX - b[0]) * .35, Math.max(-12, Math.min(50, b[3] + (e.clientY - b[1]) * .25))]; }); c.addEventListener('pointerup', () => { b = null; });
  }
  ortam() {
    const s = new THREE.Scene(), pm = new THREE.PMREMGenerator(this.r), kutu = (w, h, d, x, y, z, k, c = 0xffffff) => { const q = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k) })); q.position.set(x, y, z); s.add(q); };
    s.add(new THREE.Mesh(new THREE.BoxGeometry(20, 8, 20), new THREE.MeshBasicMaterial({ color: 0x0d0f12, side: THREE.BackSide }))); kutu(.8, .05, 13, 0, 3.7, 0, 11); kutu(.5, .05, 11, -5.5, 2.2, 0, 7, 0xcfe0ff); kutu(.5, .05, 11, 5.5, 2.2, 0, 5); kutu(9, .05, .3, 0, 1.6, -8, 2.2, 0xff4030); kutu(9, .05, .4, 0, 2.2, 8, 4);
    this.s.environment = pm.fromScene(s, .02).texture; pm.dispose();
    const g = new THREE.DirectionalLight(0xffffff, .8); g.position.set(60, 120, 70); const k = this.arkaIsik = new THREE.DirectionalLight(0xff3b2f, .7); k.position.set(-60, 30, -110); this.s.add(g, k, new THREE.HemisphereLight(0xdfe6f0, 0x101215, .5));
    /* Zemin: 10 cm'lik ızgara gerçek hızla akar; ortada ışığın yere vurduğu yer */
    this.zemin = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { yol: { value: new THREE.Vector2() }, aci: { value: 0 }, isi: { value: new THREE.Color(0) }, guc: { value: 0 }, dur: { value: 0 } },
      vertexShader: 'varying vec2 p;void main(){p=(modelMatrix*vec4(position,1.)).xz;gl_Position=projectionMatrix*viewMatrix*modelMatrix*vec4(position,1.);}',
      fragmentShader: `varying vec2 p;uniform vec2 yol;uniform float aci,guc,dur;uniform vec3 isi;
        float iz(vec2 q,float a,float k){vec2 g=abs(fract(q/a-.5)-.5)*a,f=fwidth(q)*k;vec2 l=1.-smoothstep(f*.35,f*1.3,g);return max(l.x,l.y);}
        void main(){float r=length(p);float c=cos(aci),s=sin(aci);vec2 q=vec2(c*p.x+s*p.y,-s*p.x+c*p.y)+yol;float son=exp(-r*r/26000.);
          float g=iz(q,10.,1.)*.10*exp(-r*r/9000.)+iz(q,50.,1.2)*.30;vec3 k=vec3(.55,.62,.72)*g*son;
          float altta=exp(-pow(p.x/17.,2.)-pow(p.y/31.,2.));k+=isi*altta*guc;k+=vec3(1.,.13,.08)*dur*(1.-smoothstep(0.,1.6,abs(r-52.)))*.9;
          float a=mix(.80,.98,smoothstep(20.,120.,r));gl_FragColor=vec4(k+vec3(.016,.018,.021),a);}` }));
    this.zemin.rotation.x = -Math.PI / 2; this.zemin.renderOrder = 1; this.s.add(this.zemin);
    const g2 = new THREE.PlaneGeometry(.25, 26); g2.rotateX(-Math.PI / 2); this.cizgi = new THREE.InstancedMesh(g2, new THREE.MeshBasicMaterial({ color: 0xcfdcec, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }), 46);
    this.cizgiler = Array.from({ length: 46 }, () => [(Math.random() < .5 ? -1 : 1) * (26 + Math.random() * 110), 1 + Math.random() * 34, Math.random() * 500 - 250]); this.cizgi.frustumCulled = false; this.s.add(this.cizgi);
  }

  async yukle(ilerle = () => {}) {
    const draco = new DRACOLoader().setDecoderPath('/uc/draco/'); const [g, j] = await Promise.all([new GLTFLoader().setDRACOLoader(draco).loadAsync('/uc/model/zifyr_v3.glb', (e) => e.total && ilerle(e.loaded / e.total)), fetch('/uc/model/zifyr_v3.json').then((r) => r.json())]); draco.dispose();
    const kok = g.scene; kok.updateMatrixWorld(true); const L = { govde: [], sasi: [], kablo: [], metal: [] }, sil = []; this.kart = {}; this.teker = []; const T = {};
    kok.traverse((q) => {
      if (!q.isMesh) return; let grup = '', oz = null, tk = null; for (let a = q; a; a = a.parent) { if (/^\d+_/.test(a.name)) grup = a.name; if (OZEL[a.name]) oz = a.name; if (/^wheel_/.test(a.name)) tk = a.name.slice(6); }
      if (tk) { (T[tk] ||= []).push(q); return; } if (oz) { (this.kart[oz] ||= []).push(q); return; }
      sil.push(q); if (/^(vida_|cob_|led_)/.test(q.name)) return;
      const m = q.material; (/^(4_|12_)/.test(grup) ? L.govde : /^5_/.test(grup) ? L.kablo : m.metalness > .6 ? L.metal : L.sasi).push(q);
    });
    const mat = (c, r, m, ek = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: m, clippingPlanes: [this.duzlem], ...ek });
    const M = this.M = { govde: mat(0x0c0e10, .5, .4, { envMapIntensity: .8, transparent: true }), sasi: mat(0x181b20, .62, .3), kablo: mat(0x24282e, .8, 0), metal: mat(0x8b939e, .32, .9), lastik: mat(0x0f1113, .82, 0), jant: mat(0x3a4049, .3, .9) };
    const ekle = (ad, L2) => { const q = new THREE.Mesh(birlestir(L2), M[ad]); this.arac.add(q); return q; };
    this.G = { govde: ekle('govde', L.govde), sasi: ekle('sasi', L.sasi), kablo: ekle('kablo', L.kablo), metal: ekle('metal', L.metal) }; this.G.govde.renderOrder = 3;
    this.holo = holo(); this.G.holo = new THREE.Mesh(this.G.govde.geometry, this.holo); this.G.holo.renderOrder = 6; this.arac.add(this.G.holo);
    for (const ad in this.kart) { const gr = new THREE.Group(); this.arac.add(gr); this.kart[ad].forEach((q) => { gr.attach(q); q.material = q.material.clone(); q.material.clippingPlanes = [this.duzlem]; }); const k = new THREE.Box3().setFromObject(gr); this.kart[ad] = { gr, orta: k.getCenter(new THREE.Vector3()), kutu: k }; }
    for (const ad of ['FL', 'FR', 'RL', 'RR']) {
      const st = new THREE.Group(), sp = new THREE.Group(), kutu = new THREE.Box3(); T[ad].forEach((q) => kutu.expandByObject(q)); const o = kutu.getCenter(new THREE.Vector3()); st.position.copy(o); st.add(sp); this.arac.add(st); this.arac.updateMatrixWorld(true);
      const gr = { lastik: [], jant: [] }; T[ad].forEach((q) => gr[/tire|plastic/.test(q.material.name) ? 'lastik' : 'jant'].push(q));
      for (const k in gr) if (gr[k].length) { const ge = birlestir(gr[k]); ge.translate(-o.x, -o.y, -o.z); sp.add(new THREE.Mesh(ge, M[k])); } this.teker.push({ st, sp, on: ad[0] === 'F', r: (kutu.max.y - kutu.min.y) / 2 });
    }
    sil.forEach((q) => { q.geometry.dispose(); });
    /* Yansıma: aynı ağlar, y ters. Zemin üstünü örttüğü için koyu görünür */
    if (!this.zayif) for (const q of [this.G.govde, this.G.sasi]) this.ayna.add(new THREE.Mesh(q.geometry, q.material)); else this.ayna.add(new THREE.Mesh(this.G.govde.geometry, M.govde));
    this.aynaTeker = this.teker.map((t) => { const q = t.st.clone(); this.ayna.add(q); return q; });
    this.isiklar(j.led); this.parkKur(j.points); this.hatKur(); this.hazir = true;
  }
  isiklar(led) {
    const k = Object.fromEntries(led.cols.map((c, i) => [c, i])), n = led.px.length, d = new THREE.Object3D(), siyah = new THREE.Color(0x15171a); this.ledYer = led.px.map((p) => p[k.zone]);
    const kur = (ge, m, b, o) => { const q = new THREE.InstancedMesh(ge, m, n); led.px.forEach((p, i) => { d.position.set(p[k.x], p[k.y], p[k.z]); d.quaternion.set(p[k.qx], p[k.qy], p[k.qz], p[k.qw]); d.translateZ(o); d.scale.set(p[k.sx] * b + (b > 1 ? 3 : 0), p[k.sy] * b + (b > 1 ? 3.6 : 0), 1); d.updateMatrix(); q.setMatrixAt(i, d.matrix); q.setColorAt(i, siyah); }); q.frustumCulled = false; this.arac.add(q); return q; };
    this.led = kur(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ toneMapped: false, side: THREE.DoubleSide, clippingPlanes: [this.duzlem] }), 1, .12);
    this.hale = kur(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: isikDoku(), toneMapped: false, transparent: true, opacity: .34, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, clippingPlanes: [this.duzlem] }), 1.6, .5); this.hale.renderOrder = 5; this.ledSon = '';
  }
  isikYaz(z) {
    const a = JSON.stringify(z); if (a === this.ledSon) return; this.ledSon = a; const c = new THREE.Color(), kap = new THREE.Color(0x15171a), top = new THREE.Color(0);
    this.ledYer.forEach((y, i) => { const h = z && z[y]; c.set(h || 0); const dolu = h && (c.r + c.g + c.b) > .02; if (dolu && y === 'sill') top.add(c); this.led.setColorAt(i, dolu ? c.clone().multiplyScalar(1.9) : kap); this.hale.setColorAt(i, dolu ? c : c.set(0)); });
    this.led.instanceColor.needsUpdate = this.hale.instanceColor.needsUpdate = true; const n = this.ledYer.filter((y) => y === 'sill').length || 1; this.zemin.material.uniforms.isi.value.copy(top.multiplyScalar(1 / n)); this.zemin.material.uniforms.guc.value = .55;
  }
  /* Park: her sensörün önünde ölçülen uzaklığa kadar yelpaze ve engelde kalın yay. Ölçüm yoksa hiçbir şey çizilmez */
  parkKur(P) {
    this.park = {}; const N = 18; for (const ad in P) if (/^park_/.test(ad)) {
      const id = ad.slice(5), { p, d } = P[ad], yon = Math.atan2(d[0], d[2]), ge = new THREE.BufferGeometry(); ge.setAttribute('position', new THREE.BufferAttribute(new Float32Array((N + 1) * 4 * 3), 3)); ge.setAttribute('color', new THREE.BufferAttribute(new Float32Array((N + 1) * 4 * 4), 4));
      const ix = []; for (let i = 0; i < N; i++) for (const b of [0, 2]) { const o = i * 4 + b; ix.push(o, o + 1, o + 4, o + 1, o + 5, o + 4); } ge.setIndex(ix); const q = new THREE.Mesh(ge, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, blending: THREE.AdditiveBlending })); q.frustumCulled = false; q.renderOrder = 2; q.visible = false; this.s.add(q); this.park[id] = { q, p, yon, d: null, N };
    }
  }
  parkYaz(k, d) {
    k.q.visible = typeof d === 'number'; if (!k.q.visible) { k.d = null; return; } k.d = k.d === null ? d : k.d + (d - k.d) * .45; const cm = k.d * 100, yakin = Math.max(0, Math.min(1, (60 - cm) / 45)), c = new THREE.Color(0x93a8c2).lerp(KIRMIZI, yakin), P = k.q.geometry.attributes.position, C = k.q.geometry.attributes.color, w = (id) => id * RAD;
    for (let i = 0; i <= k.N; i++) { const u = i / k.N * 2 - 1, a = k.yon + w(13) * u, son = 1 - Math.pow(Math.abs(u), 3), R = [3, cm - .5, cm - .5, cm + 1.1 + yakin]; R.forEach((r, n) => { P.setXYZ(i * 4 + n, k.p[0] + Math.sin(a) * r, 1, k.p[2] + Math.cos(a) * r); C.setXYZW(i * 4 + n, c.r, c.g, c.b, son * (n < 1 ? .02 : n < 2 ? .10 + .2 * yakin : .85)); }); } P.needsUpdate = C.needsUpdate = true;
  }
  /* Kartlar arası hat: ana karttan öne ve arkaya. Taneler yalnız canlı veri varken akar */
  hatKur() {
    const y = (ad) => this.kart[ad]?.orta.clone(), m = y('ana_kart'); this.hat = []; if (!m) return; const ust = (a, b) => { const o = a.clone().lerp(b, .5); o.y = Math.max(a.y, b.y) + 7; return new THREE.CatmullRomCurve3([a, o, b]); };
    for (const [ad, k] of [['F', 'zone_F'], ['R', 'zone_R'], ['P', 'pi5']]) { const h = y(k); if (!h) continue; const c = ust(m, h), t = new THREE.Mesh(new THREE.TubeGeometry(c, 40, .16, 6), new THREE.MeshBasicMaterial({ color: 0xaab6c6, transparent: true, opacity: 0, depthTest: false, depthWrite: false })), n = new THREE.InstancedMesh(new THREE.SphereGeometry(.42, 8, 6), new THREE.MeshBasicMaterial({ color: ad === 'P' ? 0xffffff : 0xff5b4c, toneMapped: false, transparent: true, depthTest: false }), 7); t.renderOrder = 8; n.renderOrder = 9; n.frustumCulled = false; this.arac.add(t, n); this.hat.push({ c, t, n }); }
  }

  /* ---------- Dışarıdan ---------- */
  git(ad) { if (this.bakis !== ad) { this.bakis = ad; this.elle = [0, 0]; } }
  kurulum(o) { this.kurHedef = o; }
  veri(t) { this.tel = t; if (this.hazir) { this.isikYaz(t ? t.isik : null); for (const id in this.park) this.parkYaz(this.park[id], t && t.park[id] ? t.park[id][0] : null); } }
  kartSec(k) { this.sec = k; }
  dur() { this.durT = 1; }
  /* Kartın ekrandaki yeri: çağrı çizgisi için */
  yer(ad) { const k = this.kart?.[ad]; if (!k) return null; const v = k.orta.clone().project(this.cam); return [(v.x + 1) / 2 * this.w, (1 - v.y) / 2 * this.h]; }

  kare(z) {
    const en = this.zayif ? 31 : 15, dt0 = z - this.son; if (dt0 < en || document.hidden) return; const dt = Math.min(.1, dt0 / 1000); this.son = z; this.t += dt; const az = AZ.matches, t = this.tel, U = this.zemin.material.uniforms;
    /* Yavaş ekran kartı: önce yansıma, sonra çözünürlük düşer */
    this.kareler.push(dt0); if (this.kareler.length > 60) { const o = this.kareler.reduce((a, b) => a + b) / 61; this.kareler = []; if (this.hazir && o > 60) { if (this.ayna.visible) this.ayna.visible = false; else if (this.oran > .7) this.r.setPixelRatio(this.oran -= .15); } }
    const hiz = t && typeof t.hiz === 'number' ? t.hiz : 0, dir = t && typeof t.dir === 'number' ? t.dir : 0; this.v = yak(this.v, hiz, 9, dt); this.dir = yak(this.dir, dir, 12, dt); this.canli = yak(this.canli, t ? 1 : 0, 4, dt);
    this.kurOran = az ? this.kurHedef : yak(this.kurOran, this.kurHedef, 3.2, dt); const kz = 32 - this.kurOran * 68; this.duzlem.constant = -kz;
    const [yon, eg, uz, h, gv] = BAKIS[this.bakis], b = this.b, k = az ? 60 : 2.6; if (!az && this.bakis !== 'kullan') this.don += dt * (this.bakis === 'sistem' ? 5 : 1.6); const sal = this.bakis === 'sistem' ? this.don : Math.sin(this.don * .12) * 9;
    b.yon = yak(b.yon, yon + (this.bakis === 'kullan' ? -this.dir * .35 : sal) + this.elle[0], k, dt); b.egim = yak(b.egim, eg + this.elle[1], k, dt); b.uz = yak(b.uz, uz * (this.w / this.h < 1.5 ? 1.06 : 1) * (this.bakis === 'kullan' ? 1 + Math.min(.35, Math.abs(this.v) * .05) : 1), k, dt); b.h.lerp(new THREE.Vector3(...h), 1 - Math.exp(-k * dt)); b.govde = yak(b.govde, gv, az ? 60 : 4, dt);
    const a = b.yon * RAD, e = b.egim * RAD; this.cam.position.set(b.h.x + Math.sin(a) * Math.cos(e) * b.uz, b.h.y + Math.sin(e) * b.uz, b.h.z + Math.cos(a) * Math.cos(e) * b.uz); this.cam.lookAt(b.h);
    this.kayS = this.kayS.map((q, i) => yak(q, this.kay[i], az ? 60 : 5, dt)); this.cam.setViewOffset(this.w, this.h, -this.kayS[0], -this.kayS[1], this.w, this.h);
    /* Dünya aracın altından akar: ileri z+, sola dönüş x+ */
    this.bas -= this.v * Math.tan(this.dir * RAD) / .329 * dt; const c = Math.cos(this.bas), s = Math.sin(this.bas), ad = this.v * 100 * dt; this.yol.x = (this.yol.x + s * ad) % 5000; this.yol.y = (this.yol.y + c * ad) % 5000; U.yol.value.copy(this.yol); U.aci.value = this.bas;
    this.durT = Math.max(0, (this.durT || 0) - dt * 1.4); U.dur.value = this.durT * this.durT;
    const o = this.cizgi.material, sv = Math.min(1, Math.max(0, Math.abs(this.v) - 1.2) / 5); o.opacity = az ? 0 : sv * .16; if (o.opacity > .002) { const D = this.dD ||= new THREE.Object3D(); this.cizgiler.forEach((q, i) => { q[2] -= ad * 1.0; if (q[2] < -250) q[2] += 500; if (q[2] > 250) q[2] -= 500; D.position.set(q[0], q[1], q[2]); D.scale.set(1, 1, .4 + sv); D.updateMatrix(); this.cizgi.setMatrixAt(i, D.matrix); }); this.cizgi.instanceMatrix.needsUpdate = true; } this.cizgi.visible = o.opacity > .002;
    if (this.hazir) {
      this.teker.forEach((q, i) => { q.sp.rotation.x += this.v * 100 / q.r * dt; q.st.rotation.y = q.on ? -this.dir * RAD : 0; const y = this.aynaTeker[i]; y.rotation.y = q.st.rotation.y; y.children[0].rotation.x = q.sp.rotation.x; });
      const g = this.v * this.v * Math.tan(this.dir * RAD) / .329 / 9.81; this.arac.rotation.z = yak(this.arac.rotation.z, Math.max(-.035, Math.min(.035, -g * .02)), 6, dt);
      const M = this.M.govde; M.opacity = b.govde; M.depthWrite = b.govde > .5; this.G.govde.visible = b.govde > .02; this.ayna.children[0].visible = b.govde > .3; this.holo.uniforms.kat.value = Math.max(1 - b.govde, (1 - this.kurOran) * .9); this.holo.uniforms.tara.value = this.kurOran > .985 ? 999 : kz; this.G.holo.visible = this.holo.uniforms.kat.value > .02;
      const xr = 1 - b.govde, nab = .5 + .5 * Math.sin(this.t * 4); for (const ad2 in this.kart) { const sec = this.sec && KARTLAR[this.sec] === ad2; this.kart[ad2].gr.traverse((q) => { if (q.isMesh && q.material.emissive) { q.material.emissive.copy(sec ? KIRMIZI : ACIK); q.material.emissiveIntensity = xr * (sec ? .35 + .3 * (az ? .5 : nab) : ad2 in { ana_kart: 1, zone_F: 1, zone_R: 1, pi5: 1 } ? .07 : 0); } }); }
      this.M.sasi.transparent = xr > .05; this.M.sasi.opacity = 1 - xr * .72; this.M.sasi.depthWrite = xr < .3; this.M.kablo.transparent = xr > .05; this.M.kablo.opacity = 1 - xr * .5;
      const hatG = this.bakis === 'olcum' ? 1 : this.bakis === 'kartlar' ? .5 : 0, D = this.dH ||= new THREE.Object3D(); for (const q of this.hat) { q.t.material.opacity = yak(q.t.material.opacity, hatG * .55, 5, dt); q.t.visible = q.t.material.opacity > .01; q.n.visible = q.t.visible && this.canli > .05; if (q.n.visible) { for (let i = 0; i < 7; i++) { const u = (this.t * .42 + i / 7) % 1; q.c.getPointAt(i % 2 ? 1 - u : u, D.position); D.scale.setScalar(this.canli * hatG * Math.min(1, u * 7, (1 - u) * 7)); D.updateMatrix(); q.n.setMatrixAt(i, D.matrix); } q.n.instanceMatrix.needsUpdate = true; } }
    }
    this.r.render(this.s, this.cam); this.herKare?.();
  }
}
const ACIK = new THREE.Color(0xb8c8dc);
