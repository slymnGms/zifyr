/* Zifyr Tanı: döndürülebilen 3B araç ve üstündeki ölçümler (../../tani.md). Model uc/model/tani.glb: araç modelinin hafif kopyası (../../tools/tani_model.py).
   Çerçeve modelinkidir: x sol, y yukarı, z burun; model santim, sahne metre. Ölçülmeyen şey çizilmez ya da kesik çizgidir. Yalnız bir şey değişince çizer. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { PARCALAR, PARCA, KABLO, HAT, enKotu } from './tani-parca.js';

const RAD = Math.PI / 180, V = (a, k = 0.01) => new THREE.Vector3(...a).multiplyScalar(k), KIRMIZI = 0xff3b2f, ACIK = 0xc9ced6, SOLUK = 0x7d8590, UYARI = 0xff8a80;
export const BAKIS = { capraz: ['Çapraz', 40, 30], on: ['Ön', 0, 12], yan: ['Yan', 90, 8], arka: ['Arka', 180, 14], ust: ['Üst', 0, 88] };
const AZ = matchMedia('(prefers-reduced-motion: reduce)'), UC = new URL('./uc/', import.meta.url).href;
/* Isı rengi: soğuk gri → kırmızı → açık. Tek ton ve parlaklık birlikte artar; sayı her zaman yanında yazar */
export const ISI_RENK = [[20, 0x39424d], [40, 0x7a3f3a], [60, 0xe0352a], [90, 0xffd9d2]];
export const isiRenk = (c) => { const L = ISI_RENK; if (c <= L[0][0]) return new THREE.Color(L[0][1]); for (let i = 1; i < L.length; i++) if (c <= L[i][0]) return new THREE.Color(L[i - 1][1]).lerp(new THREE.Color(L[i][1]), (c - L[i - 1][0]) / (L[i][0] - L[i - 1][0])); return new THREE.Color(L.at(-1)[1]); };

const GOVDE_X = () => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { kat: { value: 1 } },
  vertexShader: 'varying vec3 n,g;void main(){vec4 p=modelViewMatrix*vec4(position,1.);n=normalMatrix*normal;g=-p.xyz;gl_Position=projectionMatrix*p;}',
  fragmentShader: 'varying vec3 n,g;uniform float kat;void main(){float k=pow(1.-abs(dot(normalize(n),normalize(g))),2.4);gl_FragColor=vec4(vec3(.62,.68,.76),(.022+.42*k)*kat);}' });

/* Dünya konumunda tek ağ: 600 parçanın 600 çizim çağrısı yerine birkaç tane */
function birlestir(L, kok) {
  let nv = 0, ni = 0; const ters = new THREE.Matrix4().copy(kok.matrixWorld).invert();
  for (const m of L) { nv += m.geometry.attributes.position.count; ni += m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count; }
  const p = new Float32Array(nv * 3), n = new Float32Array(nv * 3), ix = new Uint32Array(ni), v = new THREE.Vector3(), q = new THREE.Matrix4(), nm = new THREE.Matrix3(); let a = 0, b = 0;
  for (const m of L) {
    const g = m.geometry, P = g.attributes.position; if (!g.attributes.normal) g.computeVertexNormals(); const N = g.attributes.normal; q.multiplyMatrices(ters, m.matrixWorld); nm.getNormalMatrix(q);
    for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(q).toArray(p, (a + i) * 3); v.fromBufferAttribute(N, i).applyMatrix3(nm).normalize().toArray(n, (a + i) * 3); }
    if (g.index) for (let i = 0; i < g.index.count; i++) ix[b + i] = g.index.getX(i) + a; else for (let i = 0; i < P.count; i++) ix[b + i] = a + i;
    a += P.count; b += g.index ? g.index.count : P.count;
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(n, 3)); g.setIndex(new THREE.BufferAttribute(ix, 1)); return g;
}
const cizgiGeo = (n) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3)); return g; };
const boru = (N, r, mat) => new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(N, false, 'centripetal'), Math.max(40, N.length * 5), r, 8), mat);

/* Etiketler: B yan sütunda satır aralığı · GRUP küçük ekranda park sensörlerinin toplandığı dört yan */
const B = 46, GRUP = [['on', 'Ön', 'Ön park sensörleri', ['F1', 'F2', 'F3', 'F4']], ['sag', 'Sağ', 'Sağ yan sensörler', ['SFR', 'SRR']], ['arka', 'Arka', 'Arka park sensörleri', ['R4', 'R3', 'R2', 'R1']], ['sol', 'Sol', 'Sol yan sensörler', ['SRL', 'SFL']]].map(([id, kisa, ad, u]) => ({ id: 'grup.' + id, kisa, ad, uye: u.map((x) => 'park.' + x) }));
/* Etiketin (e: istenen orta x, y; en, boy; uz: önceki uzaklığı) dolu kutulara (D) değmeyen en yakın yeri; önceki yerine yakın olan yeğlenir. Boş yer varsa bulur: en yakın boş nokta hep bir kutunun ya da sınırın kenarındadır */
function yerBul(e, D, [x0, y0, x1, y1]) {
  const { en, boy } = e, ix = e.x - en / 2, iy = e.y - boy / 2, kx = (x) => Math.max(x0, Math.min(x1 - en, x)), ky = (y) => Math.max(y0, Math.min(y1 - boy, y)), X = [kx(ix), x0, x1 - en], Y = [ky(iy), y0, y1 - boy]; if (x1 - x0 < en || y1 - y0 < boy) return null;
  for (const [x, y, w, h] of D) { X.push(x - en - 5, x + w + 5); Y.push(y - boy - 1, y + h + 1); } let iyi = null, puan = Infinity;
  for (const x of X) if (x >= x0 && x <= x1 - en) for (const y of Y) if (y >= y0 && y <= y1 - boy) { const p = Math.hypot(x - ix, y - iy) + (e.uz ? 0.5 * Math.hypot(x - e.x - e.uz[0], y - e.y - e.uz[1]) : 0); if (p < puan && !D.some((d) => x < d[0] + d[2] + 4 && x + en + 4 > d[0] && y < d[1] + d[3] && y + boy > d[1])) { puan = p; iyi = [x, y]; } }
  return iyi;
}

export class Sahne {
  constructor(yer, { sec, ustunde, listeye } = {}) {
    this.yer = yer; this.sec = sec; this.ustunde = ustunde; this.listeye = listeye;
    const r = this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.15; r.setPixelRatio(Math.min(2, devicePixelRatio));
    this.tuval = r.domElement; Object.assign(this.tuval, { tabIndex: 0 }); this.tuval.setAttribute('role', 'application'); this.tuval.setAttribute('aria-label', 'Aracın 3B görünümü. Ok tuşlarıyla döndür, artı ve eksiyle yaklaştır');
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); this.svg.setAttribute('aria-hidden', 'true'); this.svg.classList.add('kilavuz');
    this.etk = document.createElement('div'); this.etk.className = 'etiketler'; yer.prepend(this.tuval, this.svg, this.etk);
    this.s = new THREE.Scene(); this.cam = new THREE.PerspectiveCamera(30, 1, 0.02, 30); [, this.yon, this.egim] = BAKIS.capraz; this.kat = 1; this.hedef = null;
    this.arac = new THREE.Group(); this.arac.scale.setScalar(0.01); this.ek = new THREE.Group(); this.s.add(this.arac, this.ek); this.G = {}; this.E = new Map(); this.parca = {}; this.katmanlar = new Set(); this.o = {}; this.faz = 0;
    this.ortam(); this.dokun(); new ResizeObserver(() => this.boyut()).observe(yer); document.addEventListener('visibilitychange', () => this.kirlet());
  }
  boyut() { const w = this.yer.clientWidth, h = this.yer.clientHeight; if (!w || !h) return; this.r.setSize(w, h, false); this.w = w; this.h = h; this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); this.svg.setAttribute('viewBox', `0 0 ${w} ${h}`); for (const e of this.E.values()) { e.el.style.minWidth = ''; e.olc = true; e.uz = e.im = null; } if (this.L) this.etiketle(this.L); this.kirlet(); }
  ortam() {
    const s = new THREE.Scene(), pm = new THREE.PMREMGenerator(this.r), kutu = (w, h, d, x, y, z, k) => { const q = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xffffff).multiplyScalar(k) })); q.position.set(x, y, z); s.add(q); };
    s.add(new THREE.Mesh(new THREE.BoxGeometry(20, 8, 20), new THREE.MeshBasicMaterial({ color: 0x191c20, side: THREE.BackSide }))); kutu(1.4, 0.05, 12, 0, 3.7, 0, 9); kutu(0.6, 0.05, 10, -6, 2.4, 0, 6); kutu(0.6, 0.05, 10, 6, 2.4, 0, 4); kutu(10, 0.05, 0.5, 0, 2, -8, 5);
    this.s.environment = pm.fromScene(s, 0.03).texture; pm.dispose();
    const g = new THREE.DirectionalLight(0xffffff, 1.5); g.position.set(1.4, 3, 1.6); this.s.add(g, new THREE.HemisphereLight(0xdfe6f0, 0x23272d, 0.9));
    const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), d = x.createRadialGradient(64, 64, 8, 64, 64, 64); d.addColorStop(0, 'rgba(0,0,0,.9)'); d.addColorStop(0.55, 'rgba(0,0,0,.45)'); d.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = d; x.fillRect(0, 0, 128, 128);
    const golge = new THREE.Mesh(new THREE.PlaneGeometry(0.56, 0.86), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false })); golge.rotation.x = -Math.PI / 2; golge.position.y = 0.001; this.s.add(golge);
  }

  /* ---------- Model ---------- */
  async yukle(ilerleme) {
    const draco = new DRACOLoader().setDecoderPath(UC + 'draco/').preload(); const [g, j] = await Promise.all([new GLTFLoader().setDRACOLoader(draco).loadAsync(UC + 'model/tani.glb', ilerleme), fetch(UC + 'model/zifyr_v3.json').then((r) => r.json())]); draco.dispose();
    this.nokta = j.points; this.kabloYol = j.kablo || {}; this.arac.add(g.scene); this.arac.updateMatrixWorld(true);
    const parcaAdi = new Map(); PARCALAR.forEach((p) => p.dugum.forEach((d) => parcaAdi.has(d) || parcaAdi.set(d, p.id)));
    const L = { govde: [], sasi: [], kablo: [], metal: [] }, sil = [];
    g.scene.traverse((q) => {
      if (!q.isMesh) return; let grup = '', ad = null, tekerlek = false; for (let a = q; a; a = a.parent) { if (parcaAdi.has(a.name) && !ad) ad = parcaAdi.get(a.name); if (/^wheel_/.test(a.name)) tekerlek = true; if (/^\d+_/.test(a.name)) grup = a.name; }
      if (tekerlek) { q.material = this.mat('teker', 0x121417, 0.8, 0); return; }
      if (ad) { q.material = new THREE.MeshStandardMaterial({ color: /^(4_|3_)/.test(grup) ? 0x20242a : 0x2f353d, roughness: 0.5, metalness: 0.25 }); q.userData.renk = q.material.color.getHex(); q.userData.parca = ad; (this.parca[ad] ||= []).push(q); return; }
      sil.push(q); if (/^vida_/.test(q.name)) return;
      (/^(4_|12_|8_)/.test(grup) ? L.govde : /^5_/.test(grup) ? L.kablo : /^(11_|6_|9_|7_)/.test(grup) ? L.sasi : L.sasi).push(q);
    });
    /* Işık şeritlerinin kendi ağı koyu kalır, üstüne gerçek pikseller gelir */
    this.govdeX = GOVDE_X(); this.govdeD = this.mat('govde', 0x15181c, 0.42, 0.55);
    this.G.govde = new THREE.Mesh(birlestir(L.govde, this.arac), this.govdeX); this.G.govde.renderOrder = 4;
    this.G.sasi = new THREE.Mesh(birlestir(L.sasi, this.arac), this.mat('sasi', 0x14171b, 0.7, 0.3)); this.G.kablo = this.kabloKur(L.kablo); this.arac.add(this.G.sasi, this.G.kablo, this.G.govde);
    sil.forEach((q) => { q.removeFromParent(); q.geometry.dispose(); });
    this.teker = ['FL', 'FR', 'RL', 'RR'].map((a) => { const w = g.scene.getObjectByName('wheel_' + a), sp = new THREE.Group(), st = new THREE.Group(), p = j.rig['spin_' + a].p; st.position.set(...p); st.add(sp); this.arac.add(st); this.arac.updateMatrixWorld(true); if (w) sp.attach(w); return { sp, st, on: a[0] === 'F' }; });
    const kutu = new THREE.Box3(); for (const p of PARCALAR) { if (p.nokta && j.points[p.nokta]) { p.xyz = V(j.points[p.nokta].p); p.d = new THREE.Vector3(...j.points[p.nokta].d); } else if (p.yer) p.xyz = V(p.yer); else { kutu.makeEmpty(); (this.parca[p.id] || []).forEach((q) => kutu.expandByObject(q)); p.xyz = kutu.isEmpty() ? new THREE.Vector3() : kutu.getCenter(new THREE.Vector3()); } }
    this.isiklar(j.led); this.kur(); this.hazir = true; this.boyut(); this.guncel(this.o, this.ekBilgi || {});
  }
  /* Bütün kablolar tek ağ: her kodun köşe aralığı saklanır, açık katmanın kabloları parlar, ötekiler geri çekilir */
  kabloKur(L) {
    const kod = (q) => { for (let a = q; a; a = a.parent) { const m = /^(?:kb|fis)_(?:arka|hava|iskelet|kaput|kat|on|pil|sasi|yan_[LR])_(.+?)(?:__\w+)?$/.exec(a.name); if (m) { const k = a.name.startsWith('fis_') ? m[1].replace(/_[AB]$/, '') : m[1].replace(/_\d+$/, ''); return k; } } return ''; };
    let a = 0; this.kabloAra = L.map((q) => { const n = q.geometry.attributes.position.count, r = { kod: kod(q), a, n }; a += n; return r; });
    const g = birlestir(L, this.arac); g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(a * 3), 3)); this.kabloAcik = null; const m = this.mat('kablo', 0xffffff, 0.7, 0); m.vertexColors = true; return new THREE.Mesh(g, m);
  }
  kabloBoya() {
    const acik = new Set([...this.katmanlar].flatMap((k) => KABLO[k] || [])), im = [...acik].join(); if (im === this.kabloAcik) return; this.kabloAcik = im;
    const R = this.G.kablo.geometry.attributes.color, s = new THREE.Color(0x15181c), p = new THREE.Color(0xb4bcc7); for (const { kod, a, n } of this.kabloAra) { const c = acik.has(kod) ? p : s; for (let i = a; i < a + n; i++) R.setXYZ(i, c.r, c.g, c.b); } R.needsUpdate = true;
  }
  /* Kabloların modeldeki gerçek yolu, ardışık kablolar uç uca. Elle nokta verilmez */
  hat(L) { return L.flatMap((k) => { const P = (this.kabloYol[k.replace('-', '')]?.p || []).map((p) => V(p)); return k[0] === '-' ? P.reverse() : P; }); }
  mat(ad, renk, r, m) { return ((this.M ||= {})[ad] ||= new THREE.MeshStandardMaterial({ color: renk, roughness: r, metalness: m })); }
  isiklar(led) {
    const n = led.px.length, k = Object.fromEntries(led.cols.map((c, i) => [c, i])), m = this.G.led = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ toneMapped: false, side: THREE.DoubleSide }), n), d = new THREE.Object3D(), c = new THREE.Color(0x1b1e22);
    led.px.forEach((p, i) => { d.position.set(p[k.x], p[k.y], p[k.z]); d.quaternion.set(p[k.qx], p[k.qy], p[k.qz], p[k.qw]); d.translateZ(0.12); d.scale.set(p[k.sx], p[k.sy], 1); d.updateMatrix(); m.setMatrixAt(i, d.matrix); m.setColorAt(i, c); }); m.frustumCulled = false; this.arac.add(m);
  }

  /* ---------- Katmanların çizimleri ---------- */
  kur() {
    const G = this.G, ekle = (ad, ...L) => { const g = G[ad] = new THREE.Group(); if (L.length) g.add(...L); this.ek.add(g); return g; }, saydam = (c, o) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, depthWrite: false, side: THREE.DoubleSide, toneMapped: false }), cizgi = (c, o = 1) => new THREE.LineBasicMaterial({ color: c, transparent: true, opacity: o, toneMapped: false }), kesik = (c, o = 0.7) => new THREE.LineDashedMaterial({ color: c, transparent: true, opacity: o, dashSize: 0.012, gapSize: 0.009, toneMapped: false });
    /* Park: her sensörün konisi yatay dilim; engele kadar dolu, engelde kalın yay */
    this.koni = {}; const gp = ekle('park'); const N = 20;
    for (const p of PARCALAR.filter((q) => q.katman[0] === 'park')) {
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array((N + 2) * 3), 3)); g.setAttribute('color', new THREE.BufferAttribute(new Float32Array((N + 2) * 4), 4)); const ix = []; for (let i = 0; i < N; i++) ix.push(0, i + 1, i + 2); g.setIndex(ix);
      const dolu = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false })), yay = new THREE.Mesh(new THREE.BufferGeometry(), saydam(ACIK, 0.95)), y = new THREE.BufferGeometry(); y.setAttribute('position', new THREE.BufferAttribute(new Float32Array((N + 1) * 6), 3)); const iy = []; for (let i = 0; i < N; i++) iy.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); y.setIndex(iy); yay.geometry = y;
      const bek = new THREE.Line(cizgiGeo(N + 1), kesik(ACIK, 0.9)); for (const q of [dolu, yay, bek]) q.frustumCulled = false; gp.add(dolu, yay, bek); this.koni[p.id] = { dolu, yay, bek, yon: Math.atan2(p.d.x, p.d.z), p: p.xyz };
    }
    /* Zemin sensörleri: aşağı bakan iki ışın */
    ekle('zemin'); this.zemin = ['zemin.on', 'zemin.arka'].map((id) => { const a = PARCA[id].xyz, b = a.clone(); b.y = 0; b.z += Math.sign(a.z) * 0.035; const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]), kesik(SOLUK)); l.computeLineDistances(); const h = new THREE.Mesh(new THREE.RingGeometry(0.014, 0.018, 32), saydam(ACIK, 0.9)); h.rotation.x = -Math.PI / 2; h.position.copy(b).setY(0.002); G.zemin.add(l, h); return { id, l, h }; });
    /* Kameraların görüş alanı */
    ekle('kamera'); this.kam = ['kamera.on', 'kamera.arka'].map((id) => { const l = new THREE.LineSegments(cizgiGeo(16), kesik(ACIK)); l.frustumCulled = false; G.kamera.add(l); return { id, l }; });
    /* İvme: g vektörü (dolu ok), beklenen (ince), dönme yayı */
    const ok = (r, renk, o) => { const g = new THREE.Group(), s = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 1, 12), saydam(renk, o)), b = new THREE.Mesh(new THREE.ConeGeometry(r * 3, 1, 16), saydam(renk, o)); for (const q of [s, b]) { q.material.depthTest = false; q.renderOrder = 9; } g.add(s, b); g.yaz = (v) => { const u = v.length(); g.visible = u > 0.012; if (!g.visible) return; const uc = Math.min(0.03, u * 0.4); s.scale.y = u - uc; s.position.y = (u - uc) / 2; b.scale.y = uc; b.position.y = u - uc / 2; g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.clone().normalize()); }; return g; };
    this.gok = ok(0.0032, KIRMIZI, 1); this.gbek = ok(0.0016, ACIK, 0.9); const gc = new THREE.Group(); gc.position.copy(PARCA.ivme.xyz).add(new THREE.Vector3(0, 0.075, 0));
    const halka = new THREE.Group(); for (const [r, o] of [[0.0625, 0.35], [0.125, 0.5]]) { const h = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 64 }, (_, i) => new THREE.Vector3(Math.sin((i / 64) * 2 * Math.PI) * r, 0, Math.cos((i / 64) * 2 * Math.PI) * r))), cizgi(ACIK, o)); halka.add(h); }
    this.donYay = new THREE.Mesh(new THREE.BufferGeometry(), saydam(ACIK, 0.95)); gc.add(halka, this.gok, this.gbek, this.donYay); ekle('ivme', gc);
    /* Direksiyonun gösterdiği yol: iki iz */
    ekle('teker'); this.iz = [0.13, -0.13].map((x) => { const l = new THREE.Line(cizgiGeo(24), kesik(ACIK, 0.8)); l.userData.x = x; l.frustumCulled = false; G.teker.add(l); return l; });
    /* Akım yolu gerçek kabloları izler: pil → güç kartı → motor sürücüsü → motor. Kartın içinde çizgi yok, yalnız taneler geçer. Pi'nin ve kamera modülünün kolu ölçülmediği için kesik */
    const P = (id) => PARCA[id].xyz.clone(), egri = (L) => new THREE.CatmullRomCurve3(L, false, 'centripetal'), gucYol = this.hat(HAT.akim);
    ekle('guc'); const by = () => { const m = saydam(ACIK, 0.8); m.depthTest = false; return m; }; this.akimYol = egri(gucYol); for (const k of HAT.akim) { const b = boru(this.hat([k]), 0.0016, by()); b.renderOrder = 7; G.guc.add(b); } this.akis = this.taneler(14, G.guc, 0.0038);
    for (const L of HAT.olcusuz.map((k) => this.hat(k))) { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(egri(L).getPoints(60)), kesik(ACIK, 0.75)); l.computeLineDistances(); l.material.depthTest = false; l.renderOrder = 7; G.guc.add(l); }
    this.sarjYol = egri(this.hat(HAT.sarj));
    /* CAN: ana kart ↔ ön ve arka kart; taneler gerçek mesaj sıklığıyla gider */
    ekle('can'); this.can = ['F', 'R'].map((z) => { const L = this.hat(HAT['can' + z]), b = boru(L, 0.0014, by()); b.renderOrder = 7; G.can.add(b); return { z, b, c: egri(L), t: this.taneler(8, G.can, 0.0034) }; });
    /* Radyo: antenin çevresinde yayılan halkalar */
    ekle('ag'); this.dalga = [0, 1, 2].map(() => { const h = new THREE.Mesh(new THREE.RingGeometry(0.97, 1, 48), saydam(ACIK, 0.6)); h.rotation.x = -Math.PI / 2; h.position.copy(P('wifi')).add(new THREE.Vector3(0, 0.05, 0)); h.material.depthTest = false; G.ag.add(h); return h; });
    /* Seçili ve üstünde durulan parça: gövdenin arkasında kalsa da görünür */
    this.vurguG = new THREE.Group(); this.arac.add(this.vurguG); this.secM = new THREE.MeshBasicMaterial({ color: KIRMIZI, transparent: true, opacity: 0.82, depthTest: false, toneMapped: false }); this.ustM = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.5, depthTest: false, toneMapped: false });
  }
  taneler(n, yer, r) { const m = new THREE.InstancedMesh(new THREE.SphereGeometry(r, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false, depthTest: false }), n); m.frustumCulled = false; m.renderOrder = 8; yer.add(m); return m; }
  dizi(m, egri, faz, ara = 1, goster = true) { const d = new THREE.Object3D(); for (let i = 0; i < m.count; i++) { const u = (((faz + i / m.count) % 1) + 1) % 1; egri.getPointAt(u, d.position); d.scale.setScalar(goster ? Math.min(1, u * 8, (1 - u) * 8) * ara : 0); d.updateMatrix(); m.setMatrixAt(i, d.matrix); } m.instanceMatrix.needsUpdate = true; }

  /* ---------- Ölçüm → çizim ---------- */
  guncel(o, ek) {
    this.o = o; this.ekBilgi = ek; if (!this.hazir) return; const K = this.katmanlar, G = this.G, b = ek.beklenen, menzil = ek.selam?.menzil || 1.5, aci = (ek.selam?.koni || 35) * RAD;
    for (const a of ['park', 'zemin', 'kamera', 'teker', 'ivme', 'guc', 'can', 'ag']) G[a].visible = K.has(a);
    this.kabloBoya();
    if (K.has('park')) for (const id in this.koni) this.koniYaz(this.koni[id], o[id], o['park_st.' + id.slice(5)], menzil, aci * 0.42, b ? b[id] : undefined, id);
    if (K.has('zemin')) for (const z of this.zemin) { const st = o[z.id.replace('zemin.', 'zemin_st.')], var_ = st === 'zemin' || st === 'bosluk'; z.h.visible = var_; const c = st === 'bosluk' ? KIRMIZI : var_ ? 0xffffff : SOLUK; z.l.material.color.setHex(c); z.h.material.color.setHex(c); z.l.material.gapSize = var_ ? 0 : 0.009; }
    if (K.has('kamera')) for (const k of this.kam) { const p = PARCA[k.id], fov = o['fov.' + p.kamera]; k.l.visible = typeof fov === 'number'; if (k.l.visible) { this.gorus(k.l, p, fov); const v = o[k.id] === 'var'; k.l.material.gapSize = v ? 0 : 0.009; k.l.material.color.setHex(v ? 0xffffff : SOLUK); } }
    if (K.has('ivme')) {
      const say = (x) => (typeof x === 'number' ? x : 0); this.gok.yaz(new THREE.Vector3(say(o['imu.ay']), 0, say(o['imu.ax'])).multiplyScalar(0.125)); this.gbek.visible = false; if (b && typeof b['imu.ax'] === 'number') this.gbek.yaz(new THREE.Vector3(b['imu.ay'], 0, b['imu.ax']).multiplyScalar(0.125));
      const w = Math.max(-170, Math.min(170, say(o['imu.gz']))) * RAD; this.donYay.geometry.dispose(); this.donYay.visible = Math.abs(w) > 0.03; if (this.donYay.visible) { this.donYay.geometry = new THREE.RingGeometry(0.138, 0.146, 40, 1, w < 0 ? -Math.PI / 2 : -Math.PI / 2 - 0, w); this.donYay.rotation.set(Math.PI / 2, 0, Math.PI); this.donYay.scale.x = -1; }
    }
    const dir = typeof o.dir === 'number' ? o.dir : 0; this.teker.forEach((t) => { if (t.on) t.st.rotation.y = -dir * RAD; });
    if (K.has('teker')) this.iz.forEach((l) => { const k = Math.tan(dir * RAD) / 0.329, P = l.geometry.attributes.position; for (let i = 0; i < P.count; i++) { const s = 0.3 + i * 0.024, u = Math.abs(k) < 1e-3 ? [0, s] : [-(1 - Math.cos(s * k)) / k, Math.sin(s * k) / k], h = s * k; P.setXYZ(i, u[0] + l.userData.x * Math.cos(h), 0.003, u[1] - 0.1645 + l.userData.x * Math.sin(h)); } P.needsUpdate = true; l.computeLineDistances(); });
    /* Isı katmanı ölçülen sıcaklıkla boyar; ölçülmeyen parça kendi grisinde kalır */
    const isi = K.has('isi'); for (const id in this.parca) { const p = PARCA[id], m = isi && p.katman.includes('isi') ? p.olcum.find((x) => x.b === '°C') : null, c = m && o[m.k]; for (const q of this.parca[id]) { q.material.color.setHex(p.katman.some((k) => K.has(k)) ? 0x9aa2ad : q.userData.renk); q.material.emissive.setHex(0); if (typeof c === 'number') { q.material.color.copy(isiRenk(c)).multiplyScalar(0.22); q.material.emissive.copy(isiRenk(c)).multiplyScalar(0.8); } } }
    if (ek.led !== this.ledSon) { this.ledSon = ek.led; this.isikYaz(ek.led); }
    this.kirlet();
  }
  koniYaz(k, d, st, menzil, aci, bek, id) {
    const N = 20, var_ = typeof d === 'number' || st === 'near', olcuyor = var_ || st === 'clear', u = st === 'near' ? 0.04 : var_ ? d : menzil, y = k.p.y, nokta = (r, i) => { const a = k.yon + aci * (1 - (2 * i) / N); return [k.p.x + Math.sin(a) * r, y, k.p.z + Math.cos(a) * r]; };
    const yakin = var_ && u < 0.3, c = new THREE.Color(yakin ? KIRMIZI : var_ && u < 0.6 ? UYARI : ACIK), secili = id === this.secili || id === this.ust, P = k.dolu.geometry.attributes.position, R = k.dolu.geometry.attributes.color, guc = secili ? 2.2 : 1;
    k.dolu.visible = olcuyor; P.setXYZ(0, k.p.x, y, k.p.z); R.setXYZW(0, c.r, c.g, c.b, 0.26 * guc); for (let i = 0; i <= N; i++) { P.setXYZ(i + 1, ...nokta(u, i)); R.setXYZW(i + 1, c.r, c.g, c.b, (var_ ? 0.05 + 0.1 * (1 - Math.min(1, u / menzil)) : 0) * guc); } P.needsUpdate = R.needsUpdate = true;
    k.yay.visible = var_; if (var_) { const Y = k.yay.geometry.attributes.position, kal = yakin ? 0.011 : 0.006; for (let i = 0; i <= N; i++) { Y.setXYZ(i * 2, ...nokta(u, i)); Y.setXYZ(i * 2 + 1, ...nokta(u + kal, i)); } Y.needsUpdate = true; k.yay.material.color.copy(c); }
    k.bek.visible = typeof bek === 'number'; if (k.bek.visible) { const B = k.bek.geometry.attributes.position; for (let i = 0; i <= N; i++) { const [x, , z] = nokta(bek, i); B.setXYZ(i, x, y + 0.004, z); } B.needsUpdate = true; k.bek.computeLineDistances(); }
  }
  gorus(l, p, fov) { const f = p.d.clone().normalize(), yan = new THREE.Vector3(0, 1, 0).cross(f).normalize(), ust = f.clone().cross(yan), t = Math.tan((fov / 2) * RAD), u = 0.2, k = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([a, b]) => p.xyz.clone().addScaledVector(f, u).addScaledVector(yan, a * t * u).addScaledVector(ust, b * t * u * 0.5625)), P = l.geometry.attributes.position; let n = 0; const yaz = (a, b) => { P.setXYZ(n++, a.x, a.y, a.z); P.setXYZ(n++, b.x, b.y, b.z); }; k.forEach((q, i) => { yaz(p.xyz, q); yaz(q, k[(i + 1) % 4]); }); P.needsUpdate = true; l.computeLineDistances(); }
  isikYaz(b64) { const m = this.G.led, c = new THREE.Color(), d = b64 ? Uint8Array.from(atob(b64), (x) => x.charCodeAt(0)) : null; for (let i = 0; i < m.count; i++) { if (d) { const p = (j) => (d[i * 3 + j] / 255) ** 0.45; c.setRGB(p(0), p(1), p(2), THREE.SRGBColorSpace); if (c.r + c.g + c.b < 0.02) c.setHex(0x1b1e22); } else c.setHex(0x1b1e22); m.setColorAt(i, c); } m.instanceColor.needsUpdate = true; }

  katmanYaz(K) { this.katmanlar = K; this.guncel(this.o, this.ekBilgi || {}); }
  govde(dolu) { this.dolu = dolu; if (this.G.govde) { this.G.govde.material = dolu ? this.govdeD : this.govdeX; this.kirlet(); } }
  sectir(id) { this.secili = id; if (this.L) this.etiketle(this.L); this.vurgula(); }
  uste(id) { if (this.ust !== id) { this.ust = id; this.vurgula(); } }
  vurgula() {
    if (!this.hazir) return; this.vurguG.clear(); for (const [id, m, s] of [[this.ust !== this.secili && this.ust, this.ustM, 10], [this.secili, this.secM, 11]]) for (const q of (id && this.parca[id]) || []) { const y = new THREE.Mesh(q.geometry, m); q.updateWorldMatrix(true, false); y.matrixAutoUpdate = false; y.matrix.copy(this.arac.matrixWorld).invert().multiply(q.matrixWorld); y.renderOrder = s; this.vurguG.add(y); }
    for (const [id, e] of this.E) { e.el.classList.toggle('secili', id === this.secili); e.el.classList.toggle('ust', id === this.ust); } this.guncel(this.o, this.ekBilgi || {});
  }

  /* ---------- Etiketler: park sensörününki koninin üstünde, içerideki parçalarınki iki yanda, kılavuz çizgiyle.
     Etiketlerin dokunma alanları hiçbir açıda üst üste gelmez (tests/test_tani_etiket.py). Küçük ekranda on iki park sensörü dört yana toplanır, dokunulan yan açılır; sığmayan etiketin yerine listeye götüren "+N" durur ---------- */
  etiketle(L) {
    this.L = L; const { alt, ust } = this.sinirlar(), dar = (this.dar = this.w * (alt - ust) < 160000), P = L.filter((x) => x.id.startsWith('park.')), Y = L.filter((x) => !x.id.startsWith('park.')), G = [];
    for (const g of dar ? GRUP : []) {
      const U = P.filter((x) => g.uye.includes(x.id)), acik = g.id === this.grup || g.uye.includes(this.secili); if (!U.length) continue; if (acik) { G.push(...U); continue; }
      const S = U.filter((x) => /^[<\d]/.test(x.deger)).sort((p, q) => parseFloat(p.deger.replace('<', '')) - parseFloat(q.deger.replace('<', '')))[0], var_ = (d) => U.some((x) => x.deger === d);
      G.push({ id: g.id, kisa: g.kisa, ad: g.ad, deger: [var_('arıza') && 'arıza', S ? S.deger : var_('yok') ? 'yok' : var_('boş') ? 'boş' : null].filter(Boolean).join(' · '), durum: enKotu(U.map((x) => x.durum)), park: true });
    }
    /* Yanlara sığan kadarı: önce seçili, sonra sınırın dışındakiler, sonra en son açılan katman. Sayı yalnız ekranın boyuna bağlıdır, araç dönerken değişmez */
    const cok = 2 * Math.max(1, Math.floor((alt - ust) / B)), puan = (x) => (x.id === this.secili ? -200 : x.durum === 'kritik' ? -100 : x.durum === 'uyari' ? -50 : 0) + (x.oncelik || 0), tasan = Y.length > cok ? new Set([...Y].sort((p, q) => puan(p) - puan(q)).slice(cok - 1).map((x) => x.id)) : new Set();
    this.tasan = Y.filter((x) => tasan.has(x.id)).map((x) => x.id); this.goster([...(dar ? G : P), ...Y.filter((x) => !tasan.has(x.id)), { id: 'ozet', kisa: 'Listede', ad: 'Listede', deger: '', durum: 'iyi' }]);
  }
  goster(L) {
    const var_ = new Set(L.map((x) => x.id)); for (const [id, e] of this.E) if (!var_.has(id)) { e.el.remove(); e.l?.remove(); this.E.delete(id); }
    for (const x of L) {
      let e = this.E.get(x.id);
      if (!e) {
        const el = document.createElement('button'), grup = x.id.startsWith('grup.'), ozet = x.id === 'ozet', parca = !grup && !ozet; el.type = 'button'; el.className = 'etk'; el.style.visibility = 'hidden'; el.append(document.createElement('small'), document.createElement('b'));
        el.addEventListener('click', () => (grup ? this.grupAc(x.id, true) : ozet ? this.listeye?.(this.gizli?.[0]) : this.sec?.(x.id))); if (grup) el.setAttribute('aria-expanded', 'false');
        if (parca) { el.addEventListener('pointerenter', (a) => { if (a.pointerType === 'mouse') this.ustunde?.(x.id); }); el.addEventListener('pointerleave', () => this.ustunde?.(null)); el.addEventListener('focus', () => this.ustunde?.(x.id)); el.addEventListener('blur', () => this.ustunde?.(null)); }
        e = { el, park: grup || x.id.startsWith('park.'), ozet }; if (e.park) el.classList.add('park'); if (ozet) el.classList.add('sag'); else { e.l = document.createElementNS('http://www.w3.org/2000/svg', 'g'); e.l.append(document.createElementNS('http://www.w3.org/2000/svg', 'path'), document.createElementNS('http://www.w3.org/2000/svg', 'circle')); e.l.lastChild.setAttribute('r', e.park ? 2 : 3); e.l.style.visibility = 'hidden'; this.svg.append(e.l); }
        this.E.set(x.id, e); this.etk.append(el);
      }
      const im = x.kisa + '|' + x.deger + '|' + x.durum; if (!e.ozet && e.im !== im) { e.im = im; e.el.firstChild.textContent = x.kisa; e.el.lastChild.textContent = x.deger; e.el.dataset.d = x.durum; if (e.l) e.l.dataset.d = x.durum; e.el.setAttribute('aria-label', `${x.ad}: ${x.deger}${x.durumYazi ? ', ' + x.durumYazi : ''}`); e.olc = true; }
    }
    this.vurguSinif(); this.kirlet();
  }
  vurguSinif() { for (const [id, e] of this.E) { e.el.classList.toggle('secili', id === this.secili); e.l?.classList.toggle('secili', id === this.secili); } }
  /* Küçük ekranda bir yanın sensörleri: ön, sağ, arka, sol. null: hepsi toplu */
  grupAc(id, odak) { if (this.grup === id) return; this.grup = id; if (!this.L) return; this.etiketle(this.L); if (odak) this.E.get(GRUP.find((g) => g.id === id)?.uye[0])?.el.focus({ preventScroll: true }); }
  sinirlar() { return { ust: this.ustPay || 4, alt: (document.getElementById('isaret')?.offsetTop || document.getElementById('arac-dugme')?.offsetTop || this.h - 90) - 4 }; }
  yerlestir() {
    if (!this.w) return; const v = new THREE.Vector3(), yan = { sol: [], sag: [] }, { ust, alt } = this.sinirlar(), orta = v.set(0, 0.06, 0).project(this.cam).x * 0.5 * this.w + this.w / 2, ek = (p) => { v.copy(p).project(this.cam); return [(v.x * 0.5 + 0.5) * this.w, (0.5 - v.y * 0.5) * this.h]; }, PL = [], D = [];
    /* Yeri sıçrayan etiket kaymaz, yeni yerinde belirir: yolda ötekilerin üstünden geçmesin */
    const koy = (e, x, y) => { const u = [x - e.x, y - e.y]; if (e.uz && Math.hypot(u[0] - e.uz[0], u[1] - e.uz[1]) > 30 && !AZ.matches) for (const n of [e.el, e.l]) n?.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180, easing: 'ease-out' }); e.uz = u; e.el.style.transform = `translate(${Math.round(x)}px,${Math.round(y)}px)`; e.el.style.visibility = ''; D.push([x, y, e.en, e.boy]); }, sakla = (e) => { e.uz = null; e.el.style.visibility = 'hidden'; if (e.l) e.l.style.visibility = 'hidden'; };
    const hat = (e, d) => { e.l.style.visibility = d ? '' : 'hidden'; if (!d) return; e.l.firstChild.setAttribute('d', d); const [cx, cy] = e.uc || [e.x, e.y]; e.l.lastChild.setAttribute('cx', cx.toFixed(1)); e.l.lastChild.setAttribute('cy', cy.toFixed(1)); };
    /* Kutu büyür ama küçülmez: rakam değiştikçe yerler oynamasın */
    for (const e of this.E.values()) if (e.olc && !e.ozet) { e.en = Math.max(44, e.el.offsetWidth); e.boy = Math.max(44, e.el.offsetHeight); e.el.style.minWidth = e.en + 'px'; e.olc = false; }
    for (const [id, e] of this.E) {
      if (e.ozet) continue; const g = GRUP.find((q) => q.id === id), U = g ? g.uye : [id]; if (!PARCA[U[0]]?.xyz) continue;
      if (e.park) { const o = new THREE.Vector3(), t = new THREE.Vector3(); for (const u of U) { const p = PARCA[u]; t.add(p.xyz); o.add(p.xyz).add(new THREE.Vector3(p.d.x, 0, p.d.z).normalize().multiplyScalar(0.085)); } [e.x, e.y] = ek(o.divideScalar(U.length)); e.uc = ek(t.divideScalar(U.length)); PL.push([id, e]); continue; }
      [e.x, e.y] = ek(PARCA[id].xyz); const s = e.yan === 'sol' ? 24 : e.yan === 'sag' ? -24 : 0; e.yan = e.x < orta + s ? 'sol' : 'sag'; yan[e.yan].push(e);
    }
    const cok = Math.max(1, Math.floor((alt - ust) / B)), oz = this.E.get('ozet'), yanCok = { sol: cok, sag: cok - (this.tasan?.length ? 1 : 0) }; for (const [a, b] of [['sol', 'sag'], ['sag', 'sol']]) { yan[a].sort((p, q) => (a === 'sol' ? q.x - p.x : p.x - q.x)); while (yan[a].length > yanCok[a] && yan[b].length < yanCok[b]) yan[b].push(yan[a].shift()); }
    for (const a of ['sol', 'sag']) {
      /* Sıra yukarıdan aşağıya; iki parça neredeyse aynı yükseklikteyken eski sıra korunur */
      const L = yan[a].sort((p, q) => (p.no ?? 99) - (q.no ?? 99)), n = L.length, dip = alt - (cok - yanCok[a]) * B; for (let i = 1; i < n; i++) for (let j = i; j > 0 && L[j].y < L[j - 1].y - (L[j].no === undefined || L[j - 1].no === undefined ? 0 : 12); j--) [L[j], L[j - 1]] = [L[j - 1], L[j]];
      let y = ust; L.forEach((e, i) => { e.no = i; const Y = (y = Math.max(y, Math.min(e.y - 22, dip - (n - i) * B))), x = a === 'sol' ? 12 : this.w - 12 - e.en, u = a === 'sol' ? x + e.en + 6 : x - 6; y += B; e.el.classList.toggle('sag', a === 'sag'); koy(e, x, Y); hat(e, `M${u.toFixed(1)} ${(Y + 22).toFixed(1)}h${a === 'sol' ? 14 : -14}L${e.x.toFixed(1)} ${e.y.toFixed(1)}`); });
    }
    const gizli = [...(this.tasan || [])], ozetKoy = () => { const n = gizli.length; oz.el.hidden = !n; if (!n) return true; if (oz.im !== n) { oz.im = n; oz.el.firstChild.textContent = 'Listede'; oz.el.lastChild.textContent = '+' + n; oz.el.setAttribute('aria-label', `${n} ölçüm daha listede`); oz.en = Math.max(44, oz.el.offsetWidth); oz.boy = 44; } oz.x = this.w - 12 - oz.en / 2; oz.y = alt - 22; const k = yerBul(oz, D, [12, ust, this.w - 12, alt]); if (k) koy(oz, ...k); return !!k; };
    if (oz && gizli.length) ozetKoy();
    /* Yeri kalmayan etiket çıkarsa sıra ondan başlayarak baştan kurulur; yine olmazsa listeye bırakılır */
    let kondu = [], sira = PL; for (let n = 0; n < 4; n++) { const K = [...D], L = []; let kalan = null; for (const p of sira) { const k = yerBul(p[1], K, [2, ust, this.w - 2, alt]); if (k) { L.push([p, k]); K.push([...k, p[1].en, p[1].boy]); } else kalan ||= p; } if (L.length > kondu.length) kondu = L; if (!kalan) break; sira = [kalan, ...sira.filter((p) => p !== kalan)]; }
    for (const [id, e] of PL) if (!kondu.some(([p]) => p[1] === e)) { gizli.push(...(GRUP.find((g) => g.id === id)?.uye || [id])); sakla(e); }
    for (const [[, e], k] of kondu) { koy(e, ...k); const [x, y] = k, [ux, uy] = e.uc, qx = Math.max(x + 4, Math.min(x + e.en - 4, ux)), qy = Math.max(y + 5, Math.min(y + e.boy - 5, uy)), it = Math.hypot(...e.uz.map((q, i) => q + (i ? e.boy : e.en) / 2)); e.hat = it > (e.hat ? 16 : 24);
      hat(e, e.hat && Math.hypot(qx - ux, qy - uy) > 6 && `M${qx.toFixed(1)} ${qy.toFixed(1)}L${ux.toFixed(1)} ${uy.toFixed(1)}`); }      // yerinden itilen etiket sensörünü çizgiyle gösterir
    if (oz && gizli.length !== (this.tasan?.length || 0)) while (!ozetKoy() && kondu.length) { const [[id, e]] = kondu.pop(); D.splice(D.findIndex((d) => d[0] === e.x + e.uz[0] && d[1] === e.y + e.uz[1]), 1); sakla(e); gizli.push(...(GRUP.find((g) => g.id === id)?.uye || [id])); }
    if (oz && !gizli.length) { oz.el.hidden = true; oz.uz = null; } this.gizli = gizli;
  }

  /* ---------- Bakış ve dokunma ---------- */
  bak(ad) { this.grupAc({ on: 'grup.on', yan: 'grup.sol', arka: 'grup.arka' }[ad] || null); const [, y, e] = BAKIS[ad]; this.kat = ad === 'ust' && this.katmanlar.has('park') ? 1.9 : 1; const f = ((y - this.yon + 540) % 360) - 180; if (AZ.matches) { this.yon += f; this.egim = e; this.kirlet(); return; } this.hedef = [this.yon, this.egim, this.yon + f, e, performance.now()]; this.kirlet(); }
  yakinlas(k) { this.kat = Math.max(0.35, Math.min(3.2, this.kat * k)); this.kirlet(); }
  dondur(dx, dy) { this.hedef = null; this.yon -= dx; this.egim = Math.max(-4, Math.min(89, this.egim + dy)); this.kirlet(); this.donduruldu?.(); }
  bul(x, y) { const k = this.tuval.getBoundingClientRect(), r = new THREE.Raycaster(); r.setFromCamera(new THREE.Vector2(((x - k.left) / k.width) * 2 - 1, 1 - ((y - k.top) / k.height) * 2), this.cam); return r.intersectObjects(Object.values(this.parca).flat(), false)[0]?.object.userData.parca || null; }
  dokun() {
    const t = this.tuval, P = new Map(); let yol = 0, ara = 0;
    t.addEventListener('pointerdown', (e) => { P.set(e.pointerId, [e.clientX, e.clientY]); t.setPointerCapture(e.pointerId); if (P.size === 1) yol = 0; ara = 0; });
    t.addEventListener('pointermove', (e) => {
      const p = P.get(e.pointerId); if (!p) { if (e.pointerType === 'mouse' && this.hazir) this.ustunde?.(this.bul(e.clientX, e.clientY)); return; }
      const dx = e.clientX - p[0], dy = e.clientY - p[1]; P.set(e.pointerId, [e.clientX, e.clientY]); yol += Math.abs(dx) + Math.abs(dy);
      if (P.size === 1) { if (yol > 6) this.dondur(dx * 0.4, dy * 0.3); } else { const [a, b] = [...P.values()], u = Math.hypot(a[0] - b[0], a[1] - b[1]); if (ara) this.yakinlas(ara / u); ara = u; yol = 99; }
    });
    const bit = (e) => { const tek = P.size === 1; P.delete(e.pointerId); ara = 0; if (e.type === 'pointerup' && tek && yol <= 6 && this.hazir) { const id = this.bul(e.clientX, e.clientY); if (!id) this.grupAc(null); this.sec?.(id); } }; t.addEventListener('pointerup', bit); t.addEventListener('pointercancel', bit);
    t.addEventListener('wheel', (e) => { e.preventDefault(); this.yakinlas(Math.exp(e.deltaY * 0.0012)); }, { passive: false });
    t.addEventListener('keydown', (e) => { const k = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[e.key]; if (k) this.dondur(...k); else if (e.key === '+' || e.key === '=') this.yakinlas(0.88); else if (e.key === '-') this.yakinlas(1.14); else return; e.preventDefault(); });
  }
  kirlet() { this.kirli = true; if (!this.istek && !document.hidden) this.istek = requestAnimationFrame((t) => this.kareCiz(t)); }
  kareCiz(t) {
    this.istek = 0; if (document.hidden) return; const dt = Math.min(0.1, (t - (this.once ?? t)) / 1000), K = this.katmanlar, o = this.o, az = AZ.matches; let canli = false;
    if (this.hazir && !this.durgun) {
      const hiz = typeof o.hiz === 'number' ? o.hiz / 3.6 : 0; if (Math.abs(hiz) > 0.02 && !az) { this.teker.forEach((w) => { w.sp.rotation.x += (hiz * dt) / 0.05; }); canli = true; }
      if (K.has('guc')) { const a = o['pil.a']; this.akis.visible = typeof a === 'number' && Math.abs(a) > 0.05; if (this.akis.visible) { this.fazA = (this.fazA || 0) + (az ? 0 : dt * Math.min(1.1, 0.05 + Math.abs(a) * 0.04)); this.dizi(this.akis, a < 0 ? this.sarjYol : this.akimYol, this.fazA, Math.min(1.5, 0.7 + Math.abs(a) * 0.03)); canli = canli || !az; } }
      if (K.has('can')) for (const c of this.can) { const acik = o[`kart.${c.z}.acik`]; c.b.material.color.setHex(acik === false ? KIRMIZI : ACIK); c.t.visible = acik === true; if (acik) { this.fazC = (this.fazC || 0) + (az ? 0 : dt * 0.16); this.dizi(c.t, c.c, this.fazC); canli = canli || !az; } }
      if (K.has('ag')) { this.fazD = ((this.fazD || 0) + (az ? 0 : dt * 0.35)) % 1; const v = typeof o['ag.sinyal'] === 'number' || typeof o['ag.gecikme'] === 'number'; this.dalga.forEach((h, i) => { const u = (this.fazD + i / 3) % 1; h.scale.setScalar(0.02 + u * 0.14); h.material.opacity = v ? 0.7 * (1 - u) : 0.18 * (1 - u); }); canli = canli || (v && !az); }
    }
    if (this.hedef) { const [y0, e0, y1, e1, b] = this.hedef, u = Math.min(1, (t - b) / 280), k = 1 - (1 - u) ** 3; this.yon = y0 + (y1 - y0) * k; this.egim = e0 + (e1 - e0) * k; if (u >= 1) this.hedef = null; else canli = true; }
    this.once = t; this.kirli = false;
    const a = this.yon * RAD, b = this.egim * RAD, d = (this.cam.fov / 2) * RAD, yari = Math.min(d, Math.atan(Math.tan(d) * this.cam.aspect)), u = (0.3 / Math.sin(yari)) * this.kat, m = this.merkez || 0.05;
    this.cam.position.set(Math.sin(a) * Math.cos(b) * u, m + Math.sin(b) * u, Math.cos(a) * Math.cos(b) * u); this.cam.up.set(this.egim > 80 ? -Math.sin(a) : 0, this.egim > 80 ? 0 : 1, this.egim > 80 ? -Math.cos(a) : 0); this.cam.lookAt(0, m, 0); this.cam.updateMatrixWorld();
    this.r.render(this.s, this.cam); this.yerlestir();
    if (canli) { clearTimeout(this.zaman); this.zaman = setTimeout(() => this.kirlet(), 16); }      // hareketli katman: en çok ~30 kare/sn, tablet ısınmasın
  }
}
