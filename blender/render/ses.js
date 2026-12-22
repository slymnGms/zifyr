// Filmin sesini sayfadaki aynı kodla (müzik + mekanik sesler + final kaydı) gerçek zamandan bağımsız çizer; ses.bin (48 kHz, stereo, 16 bit) olarak al.py'ye yollar.
window.__ses = async () => {
  const F = window.__film, SR = 48000, DUR = F.DUR, c = new OfflineAudioContext(2, DUR * SR, SR);
  const html = await (await fetch('/zifyr/3d.html')).text();
  const a = html.indexOf('const hold = (n, t0, t1)'), b = html.indexOf('// Durdurma, sarma, sekme');
  if (a < 0 || b < a) throw new Error('ses kodu bulunamadı');
  const out = c.createGain(), fx = c.createGain(), mus = c.createGain(), comp = c.createDynamicsCompressor(), room = c.createConvolver(), wet = c.createGain(), kis = c.createGain();
  out.gain.value = 0.75; comp.threshold.value = -16; comp.ratio.value = 4; fx.gain.value = 0.6; wet.gain.value = 0.28;
  fx.connect(comp); mus.connect(comp); comp.connect(out).connect(c.destination); room.connect(wet).connect(comp); kis.connect(mus);
  const noise = c.createBuffer(1, SR * 2, SR), nd = noise.getChannelData(0); for (let i = 0; i < nd.length; i++) nd[i] = Math.random() * 2 - 1;
  const ir = c.createBuffer(2, SR * 0.9, SR); for (let ch = 0; ch < 2; ch++) { const q = ir.getChannelData(ch); for (let i = 0; i < q.length; i++) q[i] = (Math.random() * 2 - 1) * (1 - i / q.length) ** 4 * 0.5; }
  room.buffer = ir;
  const snd = { c, fx, room, noise }, live = new Set(), cl = (x) => Math.min(1, Math.max(0, x)), clamp = (x, l, h) => Math.min(h, Math.max(l, x));
  const PLAY = new Function('snd', 'live', 'cl', 'clamp', html.slice(a, b) + '\nreturn PLAY;')(snd, live, cl, clamp);
  const al = async (u) => c.decodeAudioData(await (await fetch('/assets/ses/' + u)).arrayBuffer());
  const [mz, fin] = await Promise.all([al('film.m4a'), al('final.m4a')]);
  const kay = (b, d, t) => { const n = c.createBufferSource(); n.buffer = b; n.connect(d); n.start(t); };
  kay(mz, kis, 0); kay(fin, out, F.RITIM.uyanis);
  kis.gain.setValueAtTime(1, 0); kis.gain.setTargetAtTime(0.56, 68.06, 0.05); kis.gain.setTargetAtTime(1, 70.16, 0.05);
  const n = {}; let say = 0;
  for (const e of F.SFX) {
    const y = e.k + Math.floor(e.t * 60); if ((n[y] = (n[y] || 0) + 1) > 2) continue;      // sayfadaki sınır: aynı karede aynı sesten en çok iki
    let g = 0.8 + 0.12 * e.r, pan = e.pan || 0;
    if (e.p) {                                                                             // parçanın ekrandaki yeri: sağ / sol ve uzaklık
      F.seek(e.t); const k = F.cam, f = k.t.clone().sub(k.p).normalize(), s = f.clone().cross(k.up).normalize(), v = e.p.clone().set(e.p.z, e.p.y, -e.p.x).sub(k.p), z = v.dot(f);
      g *= clamp(40 / v.length(), 0.6, 1.2); pan = z > 0.01 ? clamp(v.dot(s) / (z * Math.tan(k.fov * Math.PI / 360) * 2.39) * 0.6, -0.7, 0.7) : 0;
    }
    const v = c.createGain(), p = c.createStereoPanner(); v.gain.value = g; p.pan.value = pan || 0; v.connect(p); p.connect(fx); p.connect(room);
    PLAY[e.k](e, e.t + 0.005, v); say++;
    if (e.w > 0.65 && e.k !== 'hava') { const q = (e.k === 'inis' || e.k === 'kilit' ? 0.5 : 0.28) * 0.5; mus.gain.cancelScheduledValues(e.t); mus.gain.setTargetAtTime(1 - q, e.t, 0.015); mus.gain.setTargetAtTime(1, e.t + 0.14, 0.22); }
  }
  const r = await c.startRendering(), L = r.getChannelData(0), R = r.getChannelData(1), o = new Int16Array(r.length * 2); let tepe = 0;
  for (let i = 0; i < r.length; i++) { tepe = Math.max(tepe, Math.abs(L[i]), Math.abs(R[i])); o[2 * i] = clamp(L[i], -1, 1) * 32767; o[2 * i + 1] = clamp(R[i], -1, 1) * 32767; }
  const y = await fetch('http://127.0.0.1:3199/ses.bin', { method: 'POST', body: new Blob([o.buffer]) });
  return { ses: say, toplam: F.SFX.length, tepe: +tepe.toFixed(3), sn: r.duration, yanit: await y.text() };
};
