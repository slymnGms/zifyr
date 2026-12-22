/* Filmin bütün karelerini Blender için dışa aktarır. 3D sayfanın Film sekmesinde çalıştırılır, al.py açık olmalı.
   Plan başına p_<sıra>.json: parça listesi, değişmeyen matrisler ve kare kare değişenler. Geometri tek dosyadadır. */
window.__aktar = async (bas = 0, son = 999, FPS = 24) => {
  const F = window.__film, post = (n, b) => fetch('http://127.0.0.1:3199/' + n, { method: 'POST', body: b }).then((r) => { if (!r.ok) throw Error(n); });
  const G = (window.__G ??= { m: new Map(), c: [], off: 0, mt: {} }), r5 = (v) => Math.round(v * 1e5) / 1e5, arr = (a) => Array.from(a, r5);
  let kok = F.WH[0].x.node; while (kok.parent) kok = kok.parent;
  const put = (t) => { const u = new Uint8Array(t.buffer.slice(t.byteOffset, t.byteOffset + t.byteLength)), o = G.off; G.c.push(u); G.off += u.length; const p = (4 - (G.off % 4)) % 4; if (p) { G.c.push(new Uint8Array(p)); G.off += p; } return o; };
  const flat = (a) => { const f = new Float32Array(a.count * 3); for (let i = 0; i < a.count; i++) { f[i * 3] = a.getX(i); f[i * 3 + 1] = a.getY(i); f[i * 3 + 2] = a.getZ(i); } return f; };
  const gk = (g) => g.uuid + ':' + g.attributes.position.version;   // bükülen kablonun her hali ayrı geometridir
  const geo = (g) => { if (!G.m.has(gk(g))) { const P = g.attributes.position, ix = g.index ? Uint32Array.from(g.index.array) : Uint32Array.from({ length: P.count }, (_, i) => i), n = g.attributes.normal; G.m.set(gk(g), { v: P.count, i: ix.length, po: put(flat(P)), io: put(ix), no: n ? put(flat(n)) : -1 }); } return gk(g); };
  const mat = (m) => { G.mt[m.uuid] ??= { name: m.name, type: m.type, r: m.roughness, m: m.metalness, c: m.color?.toArray() }; return m.uuid; };
  const T = F.SHOTS, rap = [];
  for (let k = bas; k < Math.min(son, T.length); k++) {
    const s = T[k], k0 = Math.ceil(s.t * FPS - 1e-6), k1 = Math.ceil((T[k + 1]?.t ?? F.DUR) * FPS - 1e-6), M = new Map(), kare = [];
    for (let i = k0; i < k1; i++) {
      F.seek(i / FPS); F.leds(); kok.updateMatrixWorld(true);
      const gor = new Set(), li = [], fr = { i };
      (function w(n) {
        if (!n.visible) return;
        if (n.isLight && n.intensity > 0) li.push({ t: n.type, i: r5(n.intensity), c: arr(n.color.toArray()), p: arr(n.matrixWorld.elements.slice(12, 15)) });
        if (n.isMesh && !Array.isArray(n.material) && n.geometry.attributes.position && n.geometry.attributes.position.count > 2) {
          const ky = n.uuid + gk(n.geometry); let e = M.get(ky); if (!e) M.set(ky, (e = { n: n.name, p: n.parent?.name, g: geo(n.geometry), mt: mat(n.material), k: [], im: n.isInstancedMesh ? arr(n.instanceMatrix.array.slice(0, n.count * 16)) : undefined, col: [], op: [], son: '' }));
          gor.add(ky); const a = arr(n.matrixWorld.elements), q = a.join(); if (q !== e.son) { e.k.push([i, a]); e.son = q; }
          if (n.isInstancedMesh && n.instanceColor) { const c = Array.from(n.instanceColor.array.slice(0, n.count * 3), (v) => Math.round(v * 100) / 100), z = c.join(); if (z !== e.cs) { e.col.push([i, c]); e.cs = z; } }
          if (n.material.type === 'MeshBasicMaterial') { const o = [r5(n.material.opacity), ...arr(n.material.color.toArray())], z = o.join(); if (z !== e.os) { e.op.push([i, o]); e.os = z; } }
        }
        n.children.forEach(w);
      })(kok);
      for (const [n, e] of M) if (!gor.has(n) && e.son !== 'yok') { e.k.push([i, null]); e.son = 'yok'; }
      const c = F.cam; Object.assign(fr, { p: arr(c.p.toArray()), t: arr(c.t.toArray()), up: arr(c.up.toArray()), fov: r5(c.fov), fd: r5(c.fd || 50), li }); kare.push(fr);
      if (i % 8 === 0) await new Promise((r) => setTimeout(r));
    }
    const L = Object.fromEntries(Object.entries(s.L || {}).filter(([, v]) => typeof v !== 'function'));
    await post(`p_${String(k).padStart(2, '0')}.json`, JSON.stringify({ id: s.id, ad: s.ad, t: s.t, d: s.d, ar: s.ar || '', dof: s.dof || 0, L, kiv: s.kiv ? { p: s.kiv.p, n: s.kiv.n, t: 0.05 + 0.6 * s.kiv.hit } : null, kare, m: [...M.values()].map(({ son, cs, os, ...e }) => e) }));
    rap.push([k, s.id, k1 - k0, M.size]);
  }
  await post('geo_film.json', JSON.stringify({ g: Object.fromEntries(G.m), mt: G.mt })); await post('geo_film.bin', new Blob(G.c));
  return { rap, mb: G.off / 1e6 };
};
