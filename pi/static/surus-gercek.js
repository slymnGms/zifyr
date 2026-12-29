/* Zifyr sürüş uygulaması: Gerçek sürüş kipi (gercek-surus.md). Sinyal düğmeleri, Q ve E tuşları, sinyalin sesi, kipin ayarları.
   Kural araçtadır (pi/isik_ek.py ElleSinyal): burası yalnız basıldığını ve bırakıldığını söyler, aracın dediğini çizer ve duyurur. */
import { el } from './surus-konfor.js';
export const HIZ = 1.4, YANIK = 0.57;                         // çakış / sn ve yanık payı: çizimdeki "sinyal" canlandırmasıyla aynı
export const MADDE = [['sinyal', 'Elle sinyal', 'Kısa dokununca üç kez yanar. Basılı tutar ya da dönersen dönüş bitene dek yanar.', ['elle_sinyal']],
  ['ses', 'Sinyal sesi', 'Bu telefonda tık tık eder, oyun kolunda hafifçe vurur.', ['elle_sinyal']], ['ayna', 'Sinyalle açılan ayna', 'Sinyal verdiğin yanın aynası dönmeden önce açılır.', ['yan_ayna', 'dikiz_ayna']],
  ['kor', 'Kör nokta uyarısı', 'Sinyal verdiğin yanda bir şey varsa yazar ve titretir. Uyarı çıkmazsa yan boştur sanma.', ['elle_sinyal']]];

/* Araçtan gelen kip: yalnız sahibin sürdüğü araçta etkindir. Dönüş: { v: düğmeler görünür, yon, ses, ayna, kor: sinyal verilen yanda ne var } */
export function kip(k, oz) { const g = k?.gercek, v = !!(g?.etkin && g.sinyal && oz.elle_sinyal); return { v, yon: k?.sinyal || 0, ses: v && !!g.ses, ayna: v && !!g.ayna, kor: (v && g.kor && k.kor) || null }; }

/* Tık tık: yanınca tiz, sönünce pes. Ses ekrandaki okla aynı saatten çalar; araçtaki ışık ağ gecikmesi kadar önde gider. */
export class SinyalSesi {
  constructor() { this.t = null; this.z = 0; this.a = null; }
  /* Tarayıcı sesi yalnız dokunuşla açar */
  izin() { try { this.a ||= new (window.AudioContext || window.webkitAudioContext)(); if (this.a.state === 'suspended') this.a.resume(); } catch { this.a = null; } }
  vur(tiz) {
    if (tiz) this.titret?.(); const a = this.a; if (!a || a.state !== 'running') return;
    const t = a.currentTime, o = a.createOscillator(), g = a.createGain(); o.type = 'triangle'; o.frequency.setValueAtTime(tiz ? 2100 : 1500, t); o.frequency.exponentialRampToValueAtTime(tiz ? 900 : 650, t + 0.012);
    g.gain.setValueAtTime(0.22, t); g.gain.exponentialRampToValueAtTime(0.0008, t + 0.03); o.connect(g).connect(a.destination); o.start(t); o.stop(t + 0.035);
  }
  /* bas: sinyalin ekranda başladığı an (performance.now); null: sus */
  kur(bas) {
    if (bas === this.t) return; this.t = bas; clearTimeout(this.z); if (bas === null) return;
    const T = 1000 / HIZ; let n = 0;                          // çift: yanış, tek: sönüş
    const ani = () => bas + (Math.floor(n / 2) + (n % 2 ? YANIK : 0)) * T;
    while (ani() < performance.now() - 60) n++;
    const git = () => { if (!document.hidden) this.vur(n % 2 === 0); do n++; while (ani() < performance.now() - 60); this.z = setTimeout(git, Math.max(0, ani() - performance.now())); };
    this.z = setTimeout(git, Math.max(0, ani() - performance.now()));
  }
}

const SES = new SinyalSesi(), basili = new Set(), parmak = new Map();      // iki yan birden basılabilir: araç onu dörtlü sayar
const gonder = (yon, on) => window.__zifyr?.konfor.gonder({ ne: 'sinyal', yon, on });
const iz = () => { const s = document.documentElement.dataset; if (basili.size) s.sinyal = basili.size > 1 ? 'iki' : basili.has(-1) ? 'sol' : 'sag'; else delete s.sinyal; };
export function bas(yon) { const u = window.__zifyr; if (basili.has(yon) || !u || !kip(u.konfor.k, u.arka.g.oz).v) return; basili.add(yon); SES.izin(); gonder(yon, true); iz(); }
export function birak(yon) { if (yon == null) { parmak.clear(); [...basili].forEach(birak); return; } if (basili.delete(yon)) { gonder(yon, false); iz(); } }

/* Selektör: Far düğmesi ya da kolun Far tuşu BASILI ms'den uzun basılıysa ön ışık o sürece tam yanar; kısa basış farı açıp kapatır */
export const BASILI = 350;
export class FarTusu {
  constructor(yolla, kisa) { this.yolla = yolla; this.kisa = kisa; this.z = 0; this.uzun = false; this.basili = false; }
  bas() { if (this.basili) return; this.basili = true; this.uzun = false; this.z = setTimeout(() => { this.uzun = true; this.yolla(true); }, BASILI); }
  /* vazgec: parmak kaydı ya da ekran gitti, kısa basış sayılmaz. Dönüş: selektördü */
  birak(vazgec) { if (!this.basili) return false; this.basili = false; clearTimeout(this.z); if (this.uzun) this.yolla(false); else if (!vazgec) this.kisa?.(); return this.uzun; }
}
const FAR = new FarTusu((on) => window.__zifyr?.konfor.gonder({ ne: 'selektor', on })); let yut = 0;      // kısa dokunuş düğmenin kendi işidir
export const sesKur = (bas, titret) => { SES.titret = titret; SES.kur(bas); };

const dugme = (e) => +e.target.closest?.('[data-sinyal-yon]')?.dataset.sinyalYon || 0, YON = { KeyQ: -1, KeyE: 1 };
const tus = (e) => (e.metaKey || e.ctrlKey || e.altKey || document.querySelector('dialog[open]') || e.target.closest?.('input, textarea, select') ? 0 : YON[e.code] || (e.code === 'Enter' ? dugme(e) : 0));
if (typeof addEventListener === 'function') {
  const far = (e) => e.target.closest?.('[data-far]');
  addEventListener('pointerdown', (e) => { if (e.button) return; const y = dugme(e); if (y) { parmak.set(e.pointerId, y); bas(y); } else if (far(e)) FAR.bas(); }, true);
  for (const t of ['pointerup', 'pointercancel']) addEventListener(t, (e) => { const y = parmak.get(e.pointerId); if (y) { parmak.delete(e.pointerId); birak(y); } if (FAR.birak()) yut = performance.now(); }, true);
  addEventListener('blur', (e) => { if (e.target === window) { birak(); FAR.birak(true); } }, true);
  addEventListener('click', (e) => { if (far(e) && performance.now() - yut < 400) { yut = 0; e.preventDefault(); e.stopPropagation(); } }, true);      // selektörden sonra far değişmez
  addEventListener('keydown', (e) => { const y = tus(e); if (!y) return; if (e.code === 'Enter') e.preventDefault(); if (!e.repeat) bas(y); }, true);
  addEventListener('keyup', (e) => { if (YON[e.code]) birak(YON[e.code]); else if (e.code === 'Enter' && dugme(e)) birak(dugme(e)); }, true);
  addEventListener('contextmenu', (e) => { if (dugme(e) || far(e)) e.preventDefault(); });
}

/* "Daha fazla → Ayarlar" bölümü. K: Konfor, ciz: sayfayı yeniden çiz */
export function gercekBolumu(K, ciz) {
  const g = K.k?.gercek, { oz } = K.u.arka.g; if (!g || !oz.elle_sinyal) return [];
  const sec = (ne) => () => { g[ne] = !g[ne]; K.gonder({ ne: 'gercek', is: ne, on: g[ne] }); ciz(); };
  const satir = (ne, ad, alt, kapali) => el('button', { type: 'button', role: 'switch', class: 'kf-satir', 'data-o': `gs-${ne}`, 'aria-checked': !!g[ne], disabled: kapali, onclick: sec(ne) }, el('span', {}, ad, el('small', {}, alt)), el('b', {}, g[ne] ? 'Açık' : 'Kapalı'));
  return [satir('acik', 'Gerçek sürüş', g.acik ? 'Sinyali sen verirsin. Vermeden dönersen yanmaz, sürüş özetine yazılır.' : 'Dönmeden önce sinyali sen verirsin. Kapalıyken araç kendi yakar.'),
    ...(g.acik ? MADDE.filter(([, , , o]) => o.some((x) => oz[x])).map(([ne, ad, alt]) => satir(ne, ad, alt, ne !== 'sinyal' && !g.sinyal)) : []),
    g.acik && el('p', { class: 'kf-gri' }, 'Bilgisayarda Q sol, E sağ sinyaldir. Oyun kolunda iki tuşa sen atarsın. İkisine birden basmak dörtlüyü yakar. Misafir sürerken ve araç kendi giderken sinyali araç verir.')];
}
