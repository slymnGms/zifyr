/* Zifyr sürüş uygulaması: aracın kendi hoparlörü. "Aracın sesi" sayfası, sürüş ekranındaki korna düğmesi, çalan alarmı susturma.
   Araç tarafı pi/arac_sesi.py: sınırlar ve engeller oradadır, burası ister ve gösterir. Telefonun konuşan uyarıları ayrıdır (surus-ses.js).
   Benzetimde araçtan çıkacak ses istenirse bu telefonda çalınır (/ses/akis). Belge: ../../arac-sesi.md */
import { el } from './surus-konfor.js';
import { MOTORLAR, motorSes } from './surus-motor-ses.js';
const uyg = window.__zifyr, AYAR = window.ZIFYR || {};
const gonder = (is, ek = {}) => uyg.arka.gonder({ type: 'ses', is, ...ek });
const oz = () => uyg.arka.g?.oz || {};
const bagli = () => !!uyg.arka.hello && !!uyg.state.on && uyg.arka.ws?.readyState === 1;

/* ---------- Korna: basılı tutuldukça yinelenir; araç yineleme kesilince kendisi susar ---------- */
const korna = {
  z: 0,
  bas() { if (this.z || !bagli() || !oz().korna) return; const v = () => uyg.arka.gonder({ type: 'korna', on: true }); v(); this.z = setInterval(v, 250); document.documentElement.classList.add('korna-basili'); },
  birak() { if (!this.z) return; clearInterval(this.z); this.z = 0; uyg.arka.gonder({ type: 'korna', on: false }); document.documentElement.classList.remove('korna-basili'); },
};
const kornaMi = (e) => e.target.closest?.('[data-korna]');
addEventListener('pointerdown', (e) => { if (kornaMi(e) && !e.button) korna.bas(); }, true);
for (const t of ['pointerup', 'pointercancel', 'blur']) addEventListener(t, () => korna.birak(), true);
document.addEventListener('visibilitychange', () => { if (document.hidden) korna.birak(); });
/* Klavyede H; düğme odaktayken Enter. Boşluk her zaman STOP'tur. */
const tus = (e) => !e.metaKey && !e.ctrlKey && !e.altKey && (e.code === 'KeyH' && !e.target.closest?.('input, textarea, select') || e.code === 'Enter' && kornaMi(e));
addEventListener('keydown', (e) => { if (!tus(e)) return; if (kornaMi(e)) e.preventDefault(); if (!e.repeat) korna.bas(); }, true);
addEventListener('keyup', (e) => { if (e.code === 'KeyH' || e.code === 'Enter') korna.birak(); }, true);
addEventListener('contextmenu', (e) => { if (kornaMi(e)) e.preventDefault(); });
uyg.kornaKisa = () => { if (!oz().korna) return; korna.bas(); setTimeout(() => korna.birak(), 400); };      // telefona bağlı kolun tuşu

/* ---------- Benzetim: aracın sesi bu telefonda ---------- */
const dinle = {
  acik: false,
  async ac() {
    if (this.acik) return; this.acik = true;
    const A = this.a = new (window.AudioContext || window.webkitAudioContext)(), kes = this.kes = new AbortController(); let t = 0, artan = new Uint8Array(0);
    try {
      await A.resume(); const r = await fetch('/ses/akis', { signal: kes.signal }); if (!r.ok) throw new Error();
      const hz = +r.headers.get('X-Hz'), oku = r.body.getReader();
      for (;;) {
        const { done, value } = await oku.read(); if (done) break;
        const b = new Uint8Array(artan.length + value.length); b.set(artan); b.set(value, artan.length); const n = b.length >> 1; artan = b.slice(n * 2); if (!n) continue;
        const x = new Int16Array(b.buffer, 0, n), P = A.createBuffer(1, n, hz), k = P.getChannelData(0); for (let i = 0; i < n; i++) k[i] = x[i] / 32768;
        if (t < A.currentTime + 0.02) t = A.currentTime + 0.12; else if (t > A.currentTime + 0.6) continue;      // geride kalan ses atlanır
        const s = A.createBufferSource(); s.buffer = P; s.connect(A.destination); s.start(t); t += P.duration;
      }
    } catch { if (!kes.signal.aborted) uyg.soyle('Aracın sesi dinlenemedi', 3200); }
    this.kapat();
  },
  kapat() { if (!this.acik) return; this.acik = false; this.kes.abort(); this.a.close().catch(() => {}); sayfa?.d.open && sayfa.ciz(); },
};

/* ---------- Sayfa ---------- */
const anahtar = (k, ad, alt, on, tap, ek = {}) => el('button', { type: 'button', class: 'kf-satir', role: 'switch', 'aria-checked': String(on), 'data-o': k, onclick: tap, ...ek }, el('span', {}, ad, alt && el('small', {}, alt)), el('b', {}, on ? 'Açık' : 'Kapalı'));
const kaydir = (k, ad, v, [min, max, step], ver) => { let z; const yaz = (x) => (x ? `%${x}` : 'Kapalı'); return el('label', { class: 'kf-kaydir' }, el('span', {}, ad, el('b', {}, yaz(v))), el('input', { type: 'range', min, max, step, value: v, 'data-o': k, oninput: (e) => { const x = +e.target.value; e.target.previousSibling.lastChild.textContent = yaz(x); clearTimeout(z); z = setTimeout(() => ver(x), 200); } })); };

/* Basılı tutulan "gaz ver" düğmesi: ver(true/false). Ekran okuyucuyla tek dokunuş kısa bir gaz verir */
const basili = { ver: null, birak() { const v = this.ver; this.ver = null; v?.(false); } };
for (const t of ['pointerup', 'pointercancel', 'blur']) addEventListener(t, () => basili.birak(), true);
document.addEventListener('visibilitychange', () => { if (document.hidden) basili.birak(); });
const gazDugme = (k, ver) => {
  const bas = () => { if (!basili.ver && ver(true) !== false) basili.ver = ver; };
  return el('button', { type: 'button', class: 'kf-ana', 'data-gaz': '', 'data-o': k, oncontextmenu: (e) => e.preventDefault(), onpointerdown: (e) => { if (!e.button) bas(); },
    onkeydown: (e) => { if (e.code !== 'Enter' && e.code !== 'Space') return; e.preventDefault(); if (!e.repeat) bas(); }, onkeyup: () => basili.birak(),
    onclick: (e) => { if (e.detail === 0 && !basili.ver) { bas(); setTimeout(() => basili.birak(), 900); } } }, 'Gaz ver, basılı tut');
};
const devirYaz = (kim) => el('p', { class: 'as-devir', 'data-devir': kim }, el('b', {}, '—'), ' dev/dk');
const secenekler = (ad, liste, secili, on, sec) => [el('h2', { id: `as-${on}` }, ad), el('ul', { class: 'kf-paketler', 'aria-labelledby': `as-${on}` }, liste.map(([id, a, alt]) => el('li', {}, el('button', { type: 'button', class: 'kf-paket', 'aria-pressed': String(id === secili), 'data-o': `${on}-${id}`, onclick: () => sec(id) }, el('span', { class: 'gizli' }), el('span', {}, a, el('small', {}, alt)), id === secili && el('b', {}, 'Seçili')))))];

/* Bu telefon: araca bir şey gitmez, hoparlörsüz araçta da çalışır */
function telefon(D, S) {
  const M = motorSes, v = M.v, yaz = (ek) => { M.yaz(ek); S.ciz(); };
  const cal = async () => { if (v.acik) { M.yaz({ acik: false }); M.kapat(); } else { dinle.kapat(); if (await M.ac()) M.yaz({ acik: true }); } S.soyle(M.hata); S.ciz(); };
  const gaz = (on) => {
    if (!on) return M.gazVer(false);
    if (!M.dinlenebilir()) { S.soyle('Önce dur, sonra dinle'); return false; }
    dinle.kapat();
    if (M.a) { M.ac(); return M.gazVer(true); }
    M.ac().then((t) => { S.soyle(M.hata); if (t && basili.ver) M.gazVer(true); }); return true;
  };
  return [
    anahtar('tmotor', 'Motor sesini bu telefonda çal', 'Sürerken gaza ve hıza göre değişir', v.acik, cal),
    gazDugme('tgaz', gaz), devirYaz('telefon'),
    secenekler('Hangi motor', MOTORLAR, v.motor, 'tp', (id) => yaz({ motor: id })),
    kaydir('tduzey', 'Motorun düzeyi', v.duzey, [0, 100, 5], (x) => M.yaz({ duzey: x })),
    kaydir('tyol', 'Lastik ve rüzgâr', v.yol, [0, 100, 5], (x) => M.yaz({ yol: x })),
    anahtar('tvites', 'Vites sesi', 'Hızlanırken devir vites geçer gibi iner çıkar. Araç aynı hızlanır.', v.vites, () => yaz({ vites: !v.vites })),
    anahtar('tkulak', 'Kulaklıkla dinliyorum', 'Kapalıyken bas, küçük hoparlörde duyulacak biçimde kurulur', v.kulaklik, () => yaz({ kulaklik: !v.kulaklik })),
  ];
}
function motor(D, S) {
  const P = D.paketler.find((p) => p.id === D.paket);
  return [
    oz().motor_sesi && [
      anahtar('motor', 'Motor sesi', 'Gaza ve hıza göre değişir', D.motor, () => S.iste('motor', { deger: !D.motor })),
      P.v8 && [gazDugme('gaz', (on) => { if (on && !bagli()) { S.soyle('Araca ulaşılamadı. Bağlantıyı kontrol et.'); return false; } S.gazVer(on); }), devirYaz('arac')],
      secenekler('Hangi motor', D.paketler.map((p) => [p.id, p.ad, p.alt]), D.paket, 'p', (id) => S.iste('paket', { deger: id })),
      P.vites && anahtar('vitesSes', 'Vites sesi', 'Hızlanırken devir vites geçer gibi iner çıkar. Araç aynı hızlanır.', D.vitesSes, () => S.iste('vitesSes', { deger: !D.vitesSes })),
      kaydir('yol', 'Lastik ve rüzgâr', D.yol, [0, 100, 5], (x) => S.iste('yol', { deger: x }))],
    oz().yapay_vites && (P.vites ? anahtar('vites', 'Yapay vites', 'Hızlanırken vites geçer gibi olur, gaz kısacık azalır. Araç bu yüzden biraz geç hızlanır.', D.vites, () => S.iste('vites', { deger: !D.vites }))
      : el('p', { class: 'kf-gri' }, 'Türbinde vites yoktur. Yapay vites için başka bir motor seç.')),
    oz().yavas_ses && anahtar('yavas', 'Yavaş gidiş sesi', 'Yavaş giderken ve geri viteste çevreye duyulur. Kimsenin duyacağı kesin değildir, çevreye yine sen bak.', D.yavas, () => S.iste('yavas', { deger: !D.yavas })),
  ];
}
function kornaBolumu(D, S) {
  return [
    el('button', { type: 'button', class: 'kf-ana', 'data-korna': '', 'data-o': 'korna' }, 'Korna, basılı tut'),
    el('p', { class: 'kf-gri' }, 'Bir basışta en çok 3 saniye çalar.'),
    el('h2', {}, 'Kısa sesler'),
    el('div', { class: 'kf-yerler' }, D.kisa.map((x) => el('button', { type: 'button', class: 'kf-ikinci', 'data-o': `k-${x.id}`, onclick: () => S.iste('cal', { ad: x.id }) }, x.ad))),
    anahtar('misafir', 'Misafir kornaya basabilsin', 'Her seferinde en çok 1 saniye, 5 saniye arayla', D.misafir, () => S.iste('misafir', { deger: !D.misafir })),
    oz().bas_konus && [el('h2', {}, 'Araçtan konuş'), el('p', { class: 'kf-gri' }, 'Telefona söylediğin araçtan duyulur. Yalnız iPhone uygulamasında çalışır, tarayıcı bu bağlantıda mikrofon vermez.')],
  ];
}
function alarm(D, S) {
  const A = D.alarm;
  return [
    anahtar('alarm', 'Nöbette alarm çal', 'Nöbet açıkken biri araca dokunursa araç bip sesiyle uyarır', A.acik, () => S.iste('alarm', { deger: { acik: !A.acik } })),
    el('h2', { id: 'as-sn' }, 'Ne kadar çalsın'),
    el('div', { class: 'kf-sec', role: 'group', 'aria-labelledby': 'as-sn' }, D.alarmSn.map((n) => el('button', { type: 'button', 'aria-pressed': String(n === A.sn), 'data-o': `sn-${n}`, onclick: () => S.iste('alarm', { deger: { sn: n } }) }, `${n} sn`))),
    kaydir('aduzey', 'Alarmın düzeyi', A.duzey, [30, 100, 5], (x) => S.iste('alarm', { deger: { duzey: x } })),
    el('button', { type: 'button', class: 'kf-ikinci', 'data-o': 'adene', onclick: () => S.iste('alarmDene') }, 'Alarmı dinle'),
  ];
}
const BOLUM = [['telefon', 'Bu telefon', () => true, telefon], ['motor', 'Motor', () => oz().motor_sesi || oz().yavas_ses, motor], ['korna', 'Korna', () => oz().korna, kornaBolumu], ['alarm', 'Alarm', () => oz().nobet_alarmi, alarm]];

class Sayfa {
  constructor() {
    this.D = null; this.sekme = oz().ses ? 'motor' : 'telefon'; this.hata = false; this.yazi = '';
    this.not = el('p', { class: 'kf-not', role: 'status' }); this.ust = el('div', { class: 'kf-sesust' });
    this.govde = el('div', { class: 'kf-govde' }); this.seritler = el('div', { class: 'kf-sekme', role: 'group', 'aria-label': 'Bölüm' });
    this.d = el('dialog', { class: 'kf', 'aria-labelledby': 'as-ad', onclose: () => { clearTimeout(this.z); clearInterval(this.dv); korna.birak(); basili.birak(); } },
      el('header', {}, el('h1', { id: 'as-ad' }, 'Aracın sesi'), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')), this.ust, this.seritler, this.not, this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, input, select')) return; e.stopPropagation(); });      // boşluk yine STOP
    document.body.append(this.d);
  }
  ac() { uyg.birak?.(); this.yazi = ''; if (!this.d.open) this.d.showModal(); clearInterval(this.dv); this.dv = setInterval(() => this.devirler(), 100); this.oku(); }
  devirler() { for (const p of this.govde.querySelectorAll('[data-devir]')) { const x = p.dataset.devir === 'telefon' ? motorSes.devir : uyg.arka.son?.arabaSesi?.devir, y = x == null ? '—' : x.toLocaleString(document.documentElement.lang || 'tr'); if (p.firstChild.textContent !== y) p.firstChild.textContent = y; } }
  /* Araçta: yinelendikçe sürer, kesilince araç kendisi bırakır (pi/arac_sesi.py) */
  gazVer(on) { clearInterval(this.gz); const v = () => gonder('gazVer', { on }); v(); if (on) this.gz = setInterval(v, 250); }
  oku() { this.hata = false; clearTimeout(this.z); this.z = setTimeout(() => { if (!this.D) { this.hata = true; this.ciz(); } }, 4000); if (!oz().ses) this.D = null; else if (bagli()) gonder('oku'); else { this.D = null; this.hata = true; } this.ciz(); }
  iste(is, ek) { if (!bagli()) { this.soyle('Araca ulaşılamadı. Bağlantıyı kontrol et.'); return; } this.soyle(''); gonder(is, ek); }
  soyle(m) { this.yazi = m || ''; this.not.textContent = this.yazi; this.not.hidden = !this.yazi; }
  mesaj(m) { if (m.type === 'sesDurum') { this.D = m; this.hata = false; if (this.d.open) this.ciz(); } else this.soyle(m.yazi || ''); }
  ciz() {
    const D = this.D, L = BOLUM.filter(([, , v]) => v()), odak = this.d.contains(document.activeElement) ? document.activeElement.dataset?.o : null, kay = this.govde.scrollTop;
    if (!L.some(([k]) => k === this.sekme)) this.sekme = L[0]?.[0];
    const surukle = this.d.contains(document.activeElement) && document.activeElement.matches('input[type=range]:active');
    if (surukle) return;                                     // parmak kaydıraçtayken sayfa altından çekilmez
    const tel = this.sekme === 'telefon';
    this.not.hidden = !this.yazi; this.seritler.hidden = L.length < 2;
    this.seritler.replaceChildren(...L.map(([k, ad]) => el('button', { type: 'button', 'data-o': `s-${k}`, 'aria-pressed': String(k === this.sekme), onclick: () => { this.sekme = k; this.soyle(''); this.ciz(); this.govde.scrollTop = 0; } }, ad)));
    this.ust.replaceChildren(...(D && !this.hata && !tel ? [
      D.neden && el('p', { class: 'kf-uyari', role: 'status' }, `${D.neden}. Ayarlar yine saklanır.`),
      kaydir('duzey', 'Ses düzeyi', D.duzey, [0, 100, 5], (x) => this.iste('duzey', { deger: x })), el('p', { class: 'kf-gri' }, 'Park bipi ve uyarılar kısılsa da duyulur.'),
      uyg.arka.hello?.sim && !D.neden && anahtar('dinle', 'Sesi bu telefonda çal', 'Benzetim: araçta hoparlör yok', dinle.acik, () => { if (dinle.acik) dinle.kapat(); else { motorSes.yaz({ acik: false }); motorSes.kapat(); dinle.ac(); this.ciz(); } }),
    ].filter(Boolean) : []));
    if (tel) this.govde.replaceChildren(...telefon(D, this).flat(4).filter(Boolean));
    else if (this.hata) this.govde.replaceChildren(el('div', { class: 'kf-bos', role: 'alert' }, el('p', {}, 'Ses ayarları okunamadı. Aracın açık ve bağlı olduğunu kontrol et.'), el('button', { type: 'button', class: 'kf-ana', onclick: () => this.oku() }, 'Yeniden dene')));
    else if (!D) this.govde.replaceChildren(...[0, 1, 2].map(() => el('span', { class: 'kf-iskelet', 'aria-hidden': 'true' })), el('p', { class: 'gizli', role: 'status' }, 'Ses ayarları okunuyor'));
    else this.govde.replaceChildren(...[L.find(([k]) => k === this.sekme)[3](D, this)].flat(4).filter(Boolean));
    this.devirler(); this.govde.scrollTop = kay;
    if (odak) this.d.querySelector(`[data-o="${CSS.escape(odak)}"]`)?.focus({ preventScroll: true });
  }
}

let sayfa = null, ws = null;
uyg.sesSayfa = () => (sayfa ||= new Sayfa()).ac();
/* Alarm çalarken her ekranda tek dokunuşla susar */
if (!document.querySelector('link[href$="konfor.css"]')) document.head.append(el('link', { rel: 'stylesheet', href: `${AYAR.taban}konfor.css` }));
const sustur = el('button', { type: 'button', class: 'ses-sus koyu alarm-sus', hidden: true, onclick: () => { gonder('alarmSus'); sustur.hidden = true; } }, 'Alarmı sustur');
document.body.append(sustur);
const mesaj = (e) => {
  let m; try { m = JSON.parse(e.data); } catch { return; }
  if (m.type === 'sesDurum' || m.type === 'sesYanit') sayfa?.mesaj(m);
  else if (m.type === 'telemetry' && sustur.hidden === !!m.arabaSesi?.alarm) sustur.hidden = !m.arabaSesi?.alarm;
};
setInterval(() => { if (uyg.arka.ws === ws) return; ws = uyg.arka.ws; dinle.kapat(); sustur.hidden = true; ws?.addEventListener('message', mesaj); }, 250);
