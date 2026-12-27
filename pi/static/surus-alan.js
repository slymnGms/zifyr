/* Zifyr sürüş uygulaması, test alanı: gece otoparkı (three.js). Aynı tuvale iki görüntü çizer: büyük alan ve küçük ekran.
   Görüntüler: 'on' ve 'arka' araçtaki kameralar, 'takip' aracı arkasından gösterir. Fizik ve engeller surus-demo.js'te. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ALAN } from './surus-demo.js';
import { KAM, odak, YANKAM } from './surus-yol.js';
import { KARE, kesim } from './surus-ayna.js';

const tohum = (s) => () => ((s = (s * 16807) % 2147483647) / 2147483647);
function doku(n, ciz, tekrar) { const c = document.createElement('canvas'); c.width = c.height = n; ciz(c.getContext('2d'), n); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...tekrar); t.anisotropy = 4; return t; }
const V = new THREE.Vector3(), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), O = new THREE.Vector3(), E = new THREE.Euler(), REN = new THREE.Color();

export class Alan {
  constructor(ayar) {
    this.ayar = ayar; const r = this.r = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.25; r.autoClear = false; r.setClearColor(0x07080a);
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
    this.tuval = r.domElement; this.tuval.setAttribute('role', 'img'); this.tuval.setAttribute('aria-label', 'Test alanı: aracın kamerasından canlı görüntü'); this.tuval.style.cssText = 'display:block;position:absolute;left:0;top:0;width:100%;height:100%';
    this.s = new THREE.Scene(); this.s.fog = new THREE.FogExp2(0x07080a, 0.052);
    this.cam = new THREE.PerspectiveCamera(50, 1, 0.04, 60); this.dunya = new THREE.Group(); this.s.add(this.dunya); this.takip = null;
  }
  async yukle(oran) {
    const m = this.ayar.model, draco = new DRACOLoader().setDecoderPath(this.ayar.draco), yuk = new GLTFLoader().setDRACOLoader(draco);
    const [g, d] = await Promise.all([yuk.loadAsync(`${m}zifyr_v3.glb`, (e) => oran(Math.min(1, e.loaded / (e.lengthComputable ? e.total : 2069184)))), fetch(`${m}zifyr_v3.json`).then((x) => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); })]);
    draco.dispose(); this.ortam(); this.alanKur(); this.aracKur(g.scene, d); this.hazir = true; oran(1);
  }
  ortam() {
    const s = new THREE.Scene(), pm = new THREE.PMREMGenerator(this.r);
    s.add(new THREE.Mesh(new THREE.BoxGeometry(20, 8, 20), new THREE.MeshBasicMaterial({ color: 0x0b0d12, side: THREE.BackSide })));
    for (const [w, x, y, z, k] of [[12, 0, 3.6, 0, 9], [10, -5, 3, 0, 4], [10, 5, 3, 0, 4]]) { const q = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.05, w), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xcfe0ff).multiplyScalar(k) })); q.position.set(x, y, z); s.add(q); }
    this.s.environment = pm.fromScene(s, 0.02).texture; this.s.environmentIntensity = 0.5; pm.dispose();
    this.dunya.add(new THREE.HemisphereLight(0xb9c8e6, 0x14110f, 0.42));
    const ay = new THREE.DirectionalLight(0xc9d8ff, 0.5); ay.position.set(2, 6, -1); this.dunya.add(ay);
  }
  /* Engeller tek ağ: ıslak zemin yansıması için aynısı zeminin altına ters çizilir */
  alanKur() {
    const r = tohum(11), G = new THREE.Group(), kut = new THREE.BoxGeometry(1, 1, 1);
    const mat = (renk, ro, em) => new THREE.MeshStandardMaterial({ color: renk, roughness: ro, ...(em ? { emissive: em[0], emissiveIntensity: em[1] } : {}) });
    const L = {}, ek = (ad, x, y, z, w, h, d, rot = 0) => (L[ad] ||= []).push(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rot, 0)), new THREE.Vector3(w, h, d)));
    for (const e of ALAN.engel) {
      const w = e.hx * 2, d = e.hz * 2, yan = (a, b) => [e.x + a * e.c + b * e.s, e.z - a * e.s + b * e.c];
      if (e.tur === 'sutun') { ek('beton', e.x, 1.5, e.z, w, 3, d); ek('kirmizi', e.x, 0.42, e.z, w + 0.006, 0.2, d + 0.006); }
      else if (e.tur === 'duvar') { ek('duvar', e.x, 1.5, e.z, w, 3, d); ek('serit', e.x, 1.1, e.z, w > 1 ? w : w + 0.02, 0.06, d > 1 ? d : d + 0.02); }
      else if (e.tur === 'araba') {
        ek('oto', e.x, 0.55, e.z, w, 0.62, d, e.rot); let [a, b] = yan(0, -0.15); ek('cam', a, 1.05, b, w * 0.86, 0.44, d * 0.52, e.rot);
        for (const y of [-1, 1]) { [a, b] = yan(y * 0.6, 2.105); ek('uyur', a, 0.68, b, 0.42, 0.05, 0.01, e.rot); [a, b] = yan(y * 0.62, -2.105); ek('stop', a, 0.72, b, 0.44, 0.05, 0.01, e.rot); for (const z of [-1.3, 1.3]) { [a, b] = yan(y * 0.82, z); ek('lastik', a, 0.3, b, 0.2, 0.6, 0.6, e.rot); } }
      } else if (e.tur === 'koli') { ek('koli', e.x, e.y + e.h / 2, e.z, w, e.h, d, e.rot); ek('bant', e.x, e.y + e.h / 2, e.z, 0.06, e.h + 0.004, d + 0.004, e.rot); }
      else { ek('duvar', e.x, 0.03, e.z, w, 0.06, 0.3, e.rot); ek('beyaz', e.x, 0.24, e.z, w, 0.3, 0.05, e.rot); for (let i = -2; i <= 2; i++) { const [a, b] = yan(i * 0.34, 0); ek('kirmizi', a, 0.24, b, 0.17, 0.302, 0.054, e.rot); } }
    }
    for (let i = 0; i < 6; i++) for (const x of [-5.4, 0, 5.4]) ek('isik', x, 2.96, -14.2 + i * 5.7, 0.09, 0.04, 2.6);
    for (let i = 0; i < 7; i++) for (const y of [-1, 1]) { ek('cizgi', y * 1.75, 0.003, -17 + i * 5.7, 0.07, 0.002, 2.6); }
    for (let i = 0; i < 14; i++) for (const y of [-1, 1]) ek('cizgi', y * 10, 0.003, -17 + i * 2.85, 4, 0.002, 0.06);
    const D = { beton: mat(0x5c6067, 0.8), duvar: mat(0x2b2e34, 0.7), kirmizi: mat(0x9c1208, 0.45), serit: mat(0x2a0503, 0.5, [0xff2414, 0.5]), oto: mat(0x16191f, 0.25), cam: mat(0x05070a, 0.08), lastik: mat(0x08090a, 0.9), uyur: mat(0x333a44, 0.3), stop: mat(0x2a0302, 0.3, [0xff1a0c, 1.8]), koli: mat(0x6b482a, 0.85), bant: mat(0x8d7452, 0.5), beyaz: mat(0xb4b4ae, 0.5), isik: mat(0x000000, 1, [0xd6e4ff, 7]), cizgi: mat(0x8a8d90, 0.6) };
    for (const ad in L) { const q = new THREE.InstancedMesh(kut, D[ad], L[ad].length); L[ad].forEach((x, i) => q.setMatrixAt(i, x)); q.castShadow = ['sutun', 'beton', 'koli', 'beyaz', 'kirmizi', 'oto'].includes(ad); q.receiveShadow = true; q.frustumCulled = false; q.userData.alt = ad !== 'cizgi'; G.add(q); }
    // koniler: gövde, bant, ayak
    const n = ALAN.koni.length; this.koni = [[new THREE.CylinderGeometry(0.018, 0.115, 0.42, 28), mat(0xd9400c, 0.42), 0.23], [new THREE.CylinderGeometry(0.057, 0.083, 0.1, 28), mat(0xd8d8d2, 0.35), 0.255], [new THREE.BoxGeometry(0.27, 0.024, 0.27), mat(0xb8340a, 0.5), 0.012]].map(([g, m, y]) => { const q = new THREE.InstancedMesh(g, m, n); q.castShadow = q.receiveShadow = true; q.frustumCulled = false; q.userData = { y, alt: true }; G.add(q); return q; });
    this.koniYaz(true);
    const ayna = new THREE.Group(); for (const q of G.children) if (q.userData.alt) { const k = new THREE.InstancedMesh(q.geometry, q.material, q.count); k.instanceMatrix = q.instanceMatrix; k.frustumCulled = false; ayna.add(k); }
    ayna.scale.y = -1; this.ayna = ayna;
    const kaba = doku(512, (c, n2) => { c.fillStyle = '#c6c6c6'; c.fillRect(0, 0, n2, n2); for (let i = 0; i < 46; i++) { const x = r() * n2, y = r() * n2, q = 24 + r() * 90; for (const [a, b] of [[0, 0], [n2, 0], [-n2, 0], [0, n2], [0, -n2]]) { const g = c.createRadialGradient(x + a, y + b, 0, x + a, y + b, q); const k = r() < 0.6 ? '120,120,120' : '232,232,232'; g.addColorStop(0, `rgba(${k},.55)`); g.addColorStop(1, `rgba(${k},0)`); c.fillStyle = g; c.fillRect(0, 0, n2, n2); } } for (let i = 0; i < 5000; i++) { const v = 150 + r() * 90; c.fillStyle = `rgba(${v},${v},${v},.16)`; c.fillRect(r() * n2, r() * n2, 1 + r() * 2, 1 + r() * 2); } }, [5, 8]);
    const z = new THREE.Mesh(new THREE.PlaneGeometry(24.4, 40.4), new THREE.MeshStandardMaterial({ color: 0x1b1d21, roughness: 0.46, alphaMap: kaba, map: kaba, transparent: true, depthWrite: true })); z.rotation.x = -Math.PI / 2; z.receiveShadow = true; z.renderOrder = 2;
    const tavan = new THREE.Mesh(new THREE.PlaneGeometry(24.4, 40.4), mat(0x101216, 0.9)); tavan.rotation.x = Math.PI / 2; tavan.position.y = 3;
    this.dunya.add(ayna, G, z, tavan);
  }
  koniYaz(hep) {
    ALAN.koni.forEach((k, i) => {
      if (!hep && !k.dus && !k.oynadi) return; k.oynadi = k.dus > 0;
      Q.setFromAxisAngle(V.set(Math.cos(k.yon), 0, -Math.sin(k.yon)), k.dus * 1.36); O.set(1, 1, 1);
      for (const q of this.koni) { P.set(0, q.userData.y, 0).applyQuaternion(Q); P.x += k.x; P.z += k.z; P.y += k.dus * 0.1; q.setMatrixAt(i, M.compose(P, Q, O)); q.instanceMatrix.needsUpdate = true; }
    });
  }
  /* Dikiz aynasının kesik alt köşeleri: derinlik önce bütün kutuda en yakına, camın içinde en uzağa çekilir; sahne yalnız camın içine çizilir */
  camKes(p) {
    if (!this.cam2) {
      this.cam2 = new THREE.OrthographicCamera(0, 1, 1, 0, 0, 1); const m = this.camAg = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: 0x07080a, depthFunc: THREE.AlwaysDepth, side: THREE.DoubleSide, toneMapped: false, fog: false })); m.frustumCulled = false; m.position.z = -1;
      this.camS = new THREE.Scene(); this.camS.add(m);
    }
    const a = p.kes / p.w, b = p.kes / p.h, n = p.ad ? [[0, 1], [0, 0], [1 - a, 0], [1, b], [1, 1 - b], [1 - a, 1]].map(([x, y]) => [p.ad === 'sol' ? x : 1 - x, y]) : [[0, 1], [0, b], [a, 0], [1 - a, 0], [1, b], [1, 1]], v = []; for (let i = 1; i < 5; i++) for (const q of [n[0], n[i], n[i + 1]]) v.push(q[0], q[1], 0);
    this.camAg.geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(v), 3));
    const gl = this.r.getContext(); this.r.state.buffers.depth.setMask(true); this.r.state.buffers.depth.setClear(0); gl.clear(gl.DEPTH_BUFFER_BIT); this.r.state.buffers.depth.setClear(1); this.r.render(this.camS, this.cam2);
  }
  aracKur(sahne, d) {
    const A = this.arac = new THREE.Group(), ic = new THREE.Group(); ic.scale.setScalar(0.01); A.add(ic); sahne.updateMatrixWorld(true);
    const boya = new THREE.MeshStandardMaterial({ color: 0x0f1013, roughness: 0.62, metalness: 0.1, flatShading: true }), grup = new Map(), alt = (o) => { for (let q = o; q; q = q.parent) if (/^\d+_/.test(q.name)) return q.name; return ''; };
    this.teker = [];
    sahne.traverse((o) => {
      if (!o.isMesh || /^(2_|5_|7_|9_)/.test(alt(o)) || /^vida_/.test(o.parent.name) || /^vida_/.test(o.name)) return;
      const tek = d.rig && Object.keys(d.rig).find((k) => /^spin_/.test(k) && d.rig[k].kids.some((c) => { for (let q = o; q; q = q.parent) if (q.name === c) return true; return false; })), m = /^mat_body(?!_in)/.test(o.material.name) ? boya : o.material, g = new THREE.BufferGeometry(); if (m.transparent) return;
      const kay = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry; g.setAttribute('position', kay.attributes.position.clone()); if (kay.attributes.normal) g.setAttribute('normal', kay.attributes.normal.clone()); else g.computeVertexNormals(); g.applyMatrix4(o.matrixWorld);
      const an = `${tek || ''}|${m === boya ? 'boya' : m.name.replace(/\.\d+$/, '')}`; if (!grup.has(an)) grup.set(an, { tek, m, l: [] }); grup.get(an).l.push(g);
    });
    const duz = (g) => { for (const k of ['position', 'normal']) { const a = g.attributes[k]; if (a.array instanceof Float32Array && !a.isInterleavedBufferAttribute) continue; const f = new Float32Array(a.count * 3); for (let i = 0; i < a.count; i++) { f[i * 3] = a.getX(i); f[i * 3 + 1] = a.getY(i); f[i * 3 + 2] = a.getZ(i); } g.setAttribute(k, new THREE.BufferAttribute(f, 3)); } return g; };
    const kose = {};
    for (const { tek, m, l } of grup.values()) {
      const q = new THREE.Mesh(mergeGeometries(l.map(duz)), m); q.castShadow = true;
      if (!tek) { ic.add(q); continue; }
      if (!kose[tek]) { const p = d.rig[tek].p, y = new THREE.Group(), s = new THREE.Group(); y.position.set(...p); y.add(s); ic.add(y); kose[tek] = { y, s, p, on: /_F/.test(tek) }; this.teker.push(kose[tek]); }
      q.position.set(...kose[tek].p.map((x) => -x)); kose[tek].s.add(q);
    }
    // ışık pikselleri
    const c = Object.fromEntries(d.led.cols.map((k, i) => [k, i])), px = d.led.px; this.led = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ toneMapped: false }), px.length); this.bolge = px.map((p) => p[c.zone]);
    px.forEach((p, i) => { Q.set(p[c.qx], p[c.qy], p[c.qz], p[c.qw]); V.set(0, 0, 1).applyQuaternion(Q); P.set(p[c.x], p[c.y], p[c.z]).addScaledVector(V, 0.09); this.led.setMatrixAt(i, M.compose(P, Q, O.set(p[c.sx] * 0.98, p[c.sy] * 1.1, 0.05))); this.led.setColorAt(i, REN.set(0)); }); this.led.frustumCulled = false; ic.add(this.led);
    const hal = document.createElement('canvas'); hal.width = hal.height = 128; const h = hal.getContext('2d'), gr = h.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(255,255,255,.75)'); gr.addColorStop(0.25, 'rgba(255,255,255,.22)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); h.fillStyle = gr; h.fillRect(0, 0, 128, 128); const ht = new THREE.CanvasTexture(hal);
    const hale = (renk, x, y, z, w, b) => { const q = new THREE.Sprite(new THREE.SpriteMaterial({ map: ht, color: renk, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true })); q.position.set(x, y, z); q.scale.set(w, b, 1); ic.add(q); return q; };
    this.hale = { stop: [hale(0xff2a18, 0, 11.6, -25.5, 46, 13)], fin: [hale(0xff2414, 13, 14, -19, 13, 17), hale(0xff2414, -13, 14, -19, 13, 17)], far: [hale(0xdfe9ff, 8, 7, 28, 16, 10), hale(0xdfe9ff, -8, 7, 28, 16, 10)] };
    const golge = new THREE.Mesh(new THREE.PlaneGeometry(52, 78), new THREE.MeshBasicMaterial({ map: ht, color: 0, transparent: true, opacity: 0.85, depthWrite: false })); golge.rotation.x = -Math.PI / 2; golge.position.y = 0.5; golge.renderOrder = 3; ic.add(golge);
    this.dunya.add(A); this.aracAyna = A.clone(); this.aracAyna.scale.y = -1; this.dunya.add(this.aracAyna); this.aracAyna.traverse((q) => { if (q.isInstancedMesh) { q.instanceColor = this.led.instanceColor; q.instanceMatrix = this.led.instanceMatrix; } });
    this.aracAyna.traverse((q) => { q.castShadow = false; });
    this.konuk = A.clone(); this.konuk.visible = false; this.dunya.add(this.konuk); this.konuk.traverse((q) => { if (q.isInstancedMesh) { q.instanceColor = this.led.instanceColor; q.instanceMatrix = this.led.instanceMatrix; } });      // arkadan gelen araç
    this.far = new THREE.SpotLight(0xf2f5ff, 0, 11, 0.62, 0.75, 1.25); this.far.castShadow = true; this.far.shadow.mapSize.set(1024, 1024); this.far.shadow.camera.near = 0.15; this.far.shadow.bias = -0.002; this.far.shadow.normalBias = 0.01;
    this.arkaI = new THREE.PointLight(0xff3420, 0, 3.4, 1.4); this.ustI = new THREE.PointLight(0xcfdcff, 0, 2.2, 1.2); this.dunya.add(this.far, this.far.target, this.arkaI, this.ustI);
  }
  boyut(w, h, z) {
    this.w = w; this.h = h; this.z = z; const o = Math.min(Math.min(devicePixelRatio, 2) * z, Math.sqrt(2.6e6 / (w * h))) * (this.kalite ||= 1);
    this.r.setPixelRatio(o); this.r.setSize(w, h, false); this.kare = 0; this.sure = 0;
  }
  /* Yavaş cihazda çözünürlüğü kademeli düşürür: akıcılık netlikten önce gelir */
  olcKalite(dt) { if (dt > 0.09) return; this.kare++; this.sure += dt; if (this.kare < 50) return; const o = this.sure / this.kare; this.kare = this.sure = 0; if (o > 0.024 && this.kalite > 0.5) { this.kalite *= 0.82; this.boyut(this.w, this.h, this.z); } }
  kamera(tur, A, w, h, cam = false) {
    const c = this.cam, s = Math.sin(A.yon), k = Math.cos(A.yon), yanda = tur === 'sol' ? 1 : tur === 'sag' ? -1 : 0, ayna = tur === 'arka' || yanda ? -1 : 1, st = A.sarsinti ? (Math.random() - 0.5) * 0.02 * A.sarsinti : 0;
    if (tur === 'takip') { const t = this.takip; c.fov = w / h > 1.2 ? 46 : 58; c.position.copy(t.p); c.lookAt(A.x + s * 0.42, w > 400 ? 0.02 : 0.1, A.z + k * 0.42); }
    else if (yanda) {                                    // x sol: aracın solu (cos, −sin)
      const K = YANKAM, a = K.yon * Math.PI / 180, e = K.egim * Math.PI / 180, px = A.x + s * K.z + k * K.x * yanda, pz = A.z + k * K.z - s * K.x * yanda, dx = -s * Math.cos(a) + k * Math.sin(a) * yanda, dz = -k * Math.cos(a) - s * Math.sin(a) * yanda;
      c.fov = 2 * Math.atan(0.5 / odak(K, w / h)) * 180 / Math.PI; c.position.set(px * ayna, K.y, pz); c.lookAt((px + dx * Math.cos(e)) * ayna, K.y - Math.sin(e), pz + dz * Math.cos(e));
    } else {
      const K = KAM[tur], yon = tur === 'on' ? 1 : -1, e = K.egim * Math.PI / 180, px = A.x + s * K.z, pz = A.z + k * K.z; c.fov = 2 * Math.atan(0.5 / odak(K, w / h)) * 180 / Math.PI;
      c.position.set(px * ayna, K.y + st, pz); c.lookAt((px + s * yon * Math.cos(e)) * ayna, K.y + st - Math.sin(e), pz + k * yon * Math.cos(e));
    }
    // aynanın kesimi araçtaki görüntüyle aynıdır: en dolar, boy kesim() kadar yukarıdan kırpılır (ufuk camın ortasına yakın durur)
    if (cam && tur !== 'takip' && !yanda) { const H = w / KARE; c.fov = 2 * Math.atan(0.5 / odak(KAM[tur], KARE)) * 180 / Math.PI; c.aspect = KARE; c.setViewOffset(w, H, 0, (H - h) * kesim(KAM[tur], KARE, w / h), w, h); }
    else { c.aspect = w / h; c.clearViewOffset(); c.updateProjectionMatrix(); } this.dunya.scale.x = ayna; this.dunya.updateMatrixWorld(true);
    this.konuk.visible = this.konukVar; const gor = tur === 'takip' || !!yanda; this.arac.visible = this.aracAyna.visible = gor; this.ustI.intensity = tur === 'takip' ? 1.5 : 0;
  }
  isikYaz(L, A) {
    const t = performance.now() / 1000, B = { v: [1, 0.96, 0.9, L.far * 1.6], hood: [1, 0.96, 0.9, L.beyaz * 0.9], gill: [1, 0.96, 0.9, L.beyaz], intake: [1, 0.35, 0, A.frende && Math.abs(A.v) > 0.05 ? (Math.floor(t * 8) % 2 ? 1 : 0.2) : 0.05], sill: [1, 0.06, 0.03, L.kirmizi], fin: [1, 0.06, 0.03, L.kirmizi * 1.2], tail: [1, 0.05, 0.02, L.stop * 1.5] };
    const im = JSON.stringify(B); if (im !== this.im) { this.im = im; this.bolge.forEach((b, i) => { const q = B[b] || B.sill; this.led.setColorAt(i, REN.setRGB(q[0] * q[3], q[1] * q[3], q[2] * q[3])); }); this.led.instanceColor.needsUpdate = true; }
    for (const [ad, k] of [['stop', L.stop * 0.8], ['fin', L.kirmizi * 0.4], ['far', L.far * 0.55]]) for (const q of this.hale[ad]) q.material.opacity = k;
    this.far.intensity = 16 * L.far; this.arkaI.intensity = 0.55 * L.stop + 0.12 * L.kirmizi;
  }
  ciz(A, { ana, pip, pipYeri: p, yanlar = [], izleyen: I, yer, isik, dt }) {
    this.olcKalite(dt);
    const s = Math.sin(A.yon), k = Math.cos(A.yon);
    for (const g of [this.arac, this.aracAyna]) { g.position.set(A.x, 0, A.z); g.rotation.y = A.yon; }
    for (const t of this.teker) { t.y.rotation.y = t.on ? -A.direk : 0; t.s.rotation.x = A.teker; }
    this.far.position.set(A.x + s * 0.27, 0.14, A.z + k * 0.27); this.far.target.position.set(A.x + s * 3, 0.02, A.z + k * 3); this.arkaI.position.set(A.x - s * 0.34, 0.16, A.z - k * 0.34);
    this.konukVar = !!I?.var_; if (this.konukVar) { this.konuk.position.set(I.x, 0, I.z); this.konuk.rotation.y = I.yon; }
    this.ustI.position.set(A.x - s * 0.5, 0.95, A.z - k * 0.5);
    // takip kamerası: aracın arkasında, gecikmeli; direğin ve duvarın içine girmez
    const ger = A.v < -0.3 ? 1.15 : 1; let u = 1.08 * ger; const yy = this.takip ? this.takip.a + Math.atan2(Math.sin(A.yon - this.takip.a), Math.cos(A.yon - this.takip.a)) * (1 - Math.exp(-4.5 * dt)) : A.yon;
    const dolu = (m) => { const x = A.x - Math.sin(yy) * m, z = A.z - Math.cos(yy) * m; return ALAN.engel.some((e) => { if (Math.abs(e.x - x) > 13 || e.h < 0.5) return false; const px = x - e.x, pz = z - e.z; return Math.abs(px * e.c - pz * e.s) < e.hx + 0.08 && Math.abs(px * e.s + pz * e.c) < e.hz + 0.08; }); };
    for (let m = 0.4; m <= u; m += 0.08) if (dolu(m)) { u = Math.max(0.4, m - 0.1); break; }
    const uz = this.takip ? this.takip.u + (u - this.takip.u) * (1 - Math.exp(-(u < this.takip.u ? 18 : 3) * dt)) : u;
    this.takip = { a: yy, u: uz, p: this.takip?.p || new THREE.Vector3() }; this.takip.p.set(A.x - Math.sin(yy) * uz, 0.44 + (1.08 - Math.min(1.08, uz)) * 0.5, A.z - Math.cos(yy) * uz);
    this.koniYaz(); this.isikYaz(isik, A);
    const r = this.r, W = this.w, H = this.h; r.setScissorTest(false); r.setViewport(0, 0, W, H); r.clear(); if (yer) r.setViewport(yer.x, H - yer.y - yer.h, yer.w, yer.h); this.kamera(ana, A, yer ? yer.w : W, yer ? yer.h : H); r.render(this.s, this.cam);
    // arka görüntü gerçek kameradaki gibi kendi pozlamasıyla açılır: arkada far yok
    for (const [p2, tur] of [[p, pip], ...yanlar.map((q) => [q, q.ad])]) if (p2) { const p = p2, pip = tur, y = H - p.y - p.h; r.setScissorTest(true); r.setScissor(p.x, y, p.w, p.h); r.setViewport(p.x, y, p.w, p.h); this.camKes(p); this.kamera(pip, A, p.w, p.h, true); const pz = r.toneMappingExposure; if (pip !== 'on' && pip !== 'takip') r.toneMappingExposure = pz * 2.6; r.render(this.s, this.cam); r.toneMappingExposure = pz; r.setScissorTest(false); }
  }
}
