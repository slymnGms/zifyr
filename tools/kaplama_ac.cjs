// Web modelindeki (assets/model/zifyr_v3.glb) sıkıştırılmış ağları çözer; çözücü depodadır, indirme yok.
// tools/kaplama_panel.py çağırır:  node tools/kaplama_ac.cjs model.glb cikti.json "adRegex"
const fs = require('fs'), path = require('path');
const [, , glb, cikti, desen] = process.argv, re = new RegExp(desen);
const uc = path.join(__dirname, '..', 'pi', 'static', 'uc', 'draco');
(async () => {
  const dr = await require(path.join(uc, 'draco_wasm_wrapper.js'))({ wasmBinary: fs.readFileSync(path.join(uc, 'draco_decoder.wasm')) });
  const b = fs.readFileSync(glb), n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(20 + n + 8), out = {};
  for (const nd of j.nodes) {
    if (nd.mesh == null || !re.test(nd.name)) continue;
    const L = [];
    for (const p of j.meshes[nd.mesh].primitives) {
      const x = p.extensions.KHR_draco_mesh_compression, bv = j.bufferViews[x.bufferView], a = bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
      const c = new dr.Decoder(), t = new dr.DecoderBuffer(), m = new dr.Mesh(); t.Init(new Int8Array(a), a.length);
      const s = c.DecodeBufferToMesh(t, m); if (!s.ok()) throw new Error(`${nd.name}: ${s.error_msg()}`);
      const f = new dr.DracoFloat32Array(), i3 = new dr.DracoInt32Array(), v = [], u = [];
      c.GetAttributeFloatForAllPoints(m, c.GetAttributeByUniqueId(m, x.attributes.POSITION), f);
      for (let i = 0; i < f.size(); i++) v.push(+f.GetValue(i).toFixed(5));
      for (let i = 0; i < m.num_faces(); i++) { c.GetFaceFromMesh(m, i, i3); u.push(i3.GetValue(0), i3.GetValue(1), i3.GetValue(2)); }
      L.push({ mat: j.materials[p.material]?.name, v, t: u });
    }
    out[nd.name] = { t: nd.translation || [0, 0, 0], r: nd.rotation || [0, 0, 0, 1], p: L };
  }
  fs.writeFileSync(cikti, JSON.stringify(out));
})();
