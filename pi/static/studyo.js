/* Zifyr Stüdyo: sanal garaj, kaplama, (yalnız benzetimde) fotoğraf. Hesap araçtadır (pi/studyo.py); bu sayfa seçimi yollar, sonucu çizer. */
import { $, e, yap, tr } from './sayfa-ortak.js';

const PARCA = { sasi: 'Şasi', lastik: 'Lastik', motor: 'Motor', pinyon: 'Pinyon', pil: 'Pil' };
const AYAR = { x: ['Yandan yer', 'mm'], z: ['Boyuna yer', 'mm'], en: ['Kalınlık', 'mm'], ara: ['Aralık', 'mm'], ust: ['Yükseklik', 'mm'], boy: ['Harf boyu', 'mm'], no: ['Numara', ''] };
const OLCUT = [['hiz_kmh', 'En yüksek hız', ' km/sa'], ['donus_m', 'Dönüş çapı', ' m', 'Küçük olan daha dar yerde döner.'], ['isi_w', 'Motorun ısısı, sert sürüşte', ' W', 'Büyük olan motoru daha çabuk ısıtır.'], ['sert_a', 'Pil akımı, sert sürüşte', ' A'], ['sure_dk', 'Bir pille süre', ' dk']];
const FOTO = { yon: ['Yön', '°'], egim: ['Yükseklik', '°'], uzak: ['Uzaklık', ' m'], mercek: ['Mercek', ' mm'], bak_y: ['Bakılan yer', ' m'], poz: ['Pozlama', ''] };
const FAD = { ogle: 'Öğle', aksam: 'Akşam', gece: 'Gece', gundogumu: 'Gün doğumu', acik: 'Açık', bulutlu: 'Bulutlu', yagmur: 'Yağmur', sis: 'Sis', '4k': '4K yatay', '2k': '2K yatay', hd: 'HD yatay', dik: '4K dik', kare: 'Kare' };
const hatirla = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem('zifyr.studyo.' + k)); localStorage.setItem('zifyr.studyo.' + k, JSON.stringify(v)); } catch { /* özel pencere */ } return null; };
let D, no = 0;

async function iste(yol, govde) {
  let y; try { y = await fetch(yol, { cache: 'no-store', ...(govde && { method: 'POST', body: JSON.stringify(govde), headers: { 'Content-Type': 'application/json' } }) }); } catch { throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }
  const d = await y.json().catch(() => ({})); if (!y.ok) throw Object.assign(new Error(d.metin || 'İşlem yapılamadı. Yeniden dene.'), { kod: y.status }); return d;
}
const secKutu = (ad, L, v, f) => { const id = 'a' + ++no; return e('div.alan', {}, e('label', { htmlFor: id }, ad), e('span.sec', {}, e('select', { id, onchange: (o) => f(o.target.value) }, L.map(([k, a]) => e('option', { value: k, selected: k === v }, a))))); };
const surgu = (ad, birim, [lo, hi], v, f, adim = 1) => {
  const id = 'a' + ++no, yaz = (x) => tr(+x, 2) + birim, o = e('output', { htmlFor: id }, yaz(v));
  const i = e('input', { id, type: 'range', oninput: (q) => { o.textContent = yaz(q.target.value); i.setAttribute('aria-valuetext', yaz(q.target.value)); f(+q.target.value); } }); i.min = lo; i.max = hi; i.step = adim; i.value = v; i.setAttribute('aria-valuetext', yaz(v));
  return e('div.surgu', {}, e('label', { htmlFor: id }, ad), i, o);
};
const secim = (ad, L, v, f) => { const g = 'g' + ++no; return e('fieldset.secim', {}, e('legend', {}, ad), L.map(([k, a, hex]) => e('label', {}, e('input', { type: 'radio', name: g, checked: k === v, onchange: () => f(k) }), hex && renk(hex), a))); };
const renk = (hex) => { const n = e('i.renk', { 'aria-hidden': 'true' }); n.style.background = hex; return n; };

/* ---------- sanal garaj ---------- */
const garaj = {
  L: [], son: 0,
  kur() {
    const G = D.garaj, temiz = (s) => Object.keys(PARCA).every((p) => G.parca[p].some((q) => q.id === s?.[p]));
    this.L = (hatirla('garaj') || []).filter(temiz).slice(0, G.enCok); if (!this.L.length) this.L = [{ ...G.ilk, pinyon: '18' }];
    this.sonuc = e('div', { 'aria-live': 'polite' }, e('div.iskelet', {}, e('i'), e('i'), e('i'))); this.secenek = e('div');
    $('p-garaj').append(e('div.durum', {}, e('h2.bas', {}, 'Parçayı almadan farkını gör'), e('p', {}, 'Bütün sayılar tahmindir, hiçbir parça denenmedi. Buradaki seçim aracın ayarını değiştirmez.')), e('div.iki', {}, this.secenek, this.sonuc));
    this.ciz(); this.hesap();
  },
  ad(s) { const f = Object.keys(PARCA).filter((p) => s[p] !== D.garaj.ilk[p]).map((p) => D.garaj.parca[p].find((q) => q.id === s[p]).ad); return f; },
  ciz() {
    const G = D.garaj;
    this.secenek.replaceChildren(...this.L.map((s, i) => e('section.secenek', {}, e('header', {}, e('h3', {}, `Seçenek ${i + 1}`), this.L.length > 1 && e('button.metin', { type: 'button', 'aria-label': `Seçenek ${i + 1}: kaldır`, onclick: () => { this.L.splice(i, 1); this.ciz(); this.hesap(); this.secenek.querySelector('select').focus(); } }, 'Kaldır')),
      Object.entries(PARCA).map(([p, ad]) => secKutu(ad, G.parca[p].map((q) => [q.id, q.ad]), s[p], (v) => { s[p] = v; this.hesap(); })), e('ul.uyarilar', { id: 'u' + i }))),
    this.L.length < G.enCok ? e('button.ikincil', { type: 'button', onclick: () => { this.L.push({ ...G.ilk }); this.ciz(); this.hesap(); [...this.secenek.querySelectorAll('.secenek')].at(-1).querySelector('select').focus(); } }, 'Seçenek ekle') : e('p.soluk', {}, `En çok ${G.enCok} seçenek yan yana konur.`));
  },
  async hesap() {
    const n = ++this.son; hatirla('garaj', this.L);
    try {
      const { liste } = await iste('/api/studyo/garaj', { secim: this.L }); if (n !== this.son) return;
      liste.slice(1).forEach((h, i) => $('u' + i)?.replaceChildren(...h.engel.map((m) => e('li.uy', {}, m)), ...h.not.map((m) => e('li', {}, m))));
      this.sonuc.replaceChildren(...OLCUT.map(([k, ad, birim, alt]) => {
        const enb = Math.max(...liste.map((h) => h[k] || 0));
        return e('section.olcut', {}, e('h3', {}, ad), alt && e('p.soluk', {}, alt), liste.map((h, i) => {
          const c = e('i'); c.style.transform = `scaleX(${enb ? (h[k] || 0) / enb : 0})`;
          return e('div.cizgi' + (i ? '' : '.ilk'), {}, e('span', {}, i ? `Seçenek ${i}` : 'Şimdiki'), h[k] == null ? e('span') : e('span.cubuk', { 'aria-hidden': 'true' }, c), h[k] == null ? e('b.yok', {}, 'bilinmiyor') : e('b', {}, tr(h[k], 2) + birim));
        }));
      }));
    } catch (h) { if (n === this.son) this.sonuc.replaceChildren(e('p.hata', { role: 'alert' }, h.message), e('div.sira', {}, e('button.ikincil', { type: 'button', onclick: yap(() => this.hesap()) }, 'Yeniden dene'))); }
  },
};

/* ---------- kaplama ---------- */
const kaplama = {
  son: 0, T: null, sahne: null, bekle: 0,
  kur() {
    this.T = hatirla('kaplama') || structuredClone(D.kaplama.ornek);
    if (!D.kaplama.zemin.includes(this.T.zemin) || !Array.isArray(this.T.katman) || !this.T.katman.every((k) => D.kaplama.desen[k?.desen])) this.T = structuredClone(D.kaplama.ornek);
    this.yer = e('div.sahne', { 'aria-busy': 'true' }); this.hata = e('p.hata', { role: 'alert', hidden: true }); this.alan = e('p.soluk'); this.form = e('div'); this.indir = e('div.sira');
    $('p-kaplama').append(e('div.durum', {}, e('h2.bas', {}, 'Deseni araçta gör, kâğıtta kes'), e('p', {}, 'Sensör, kamera, ışık ve hava ağızları kendiliğinden açık kalır. Şablon A4 kâğıda gerçek boyunda basılır.'), !D.zifyr && e('p.uy', {}, 'Bu araç Zifyr değil: şablon yalnız Zifyr’in kendi gövdesine uyar.')),
      e('div.iki', {}, e('div.yapis', {}, this.yer, e('div.bakis', { role: 'group', 'aria-label': 'Bakış' }, [['sol', 'Sol'], ['sag', 'Sağ'], ['ust', 'Üst'], ['arka', 'Arka'], ['capraz', 'Çapraz']].map(([k, a]) => e('button.ikincil', { type: 'button', onclick: () => this.sahne?.bak(k) }, a))), this.alan),
        e('div', {}, this.form, this.hata, this.indir, e('p.soluk.not', {}, 'Önce tek sayfa bas ve iki çizgiyi ölç: 100 mm değilse kesme. Metalik folyo kullanma, anten gövdenin altında.'))));
    this.ciz(); this.uc();
  },
  async uc() {
    try { const { Sahne } = await import('./studyo-3b.js'); this.sahne = new Sahne(this.yer); this.hemen(); await this.sahne.yukle(); }
    catch { this.sahne = null; this.yer.replaceChildren(e('p', {}, '3B görünüm bu cihazda açılamadı. Desen seçimi ve şablon yine çalışır.')); }
    if (this.F) this.yer.removeAttribute('aria-busy');
  },
  ciz() {
    const K = D.kaplama, T = this.T, R = Object.entries(K.renk).map(([k, r]) => [k, r.ad, r.hex]), bosRenk = () => ['gri', 'acik', 'siyah'].find((r) => r !== T.zemin);
    const degis = (f) => (v) => { f(v); this.hesap(); };
    this.form.replaceChildren(secim('Zemin', K.zemin.map((z) => (z === 'yok' ? [z, 'Kaplama yok'] : [z, K.renk[z].ad, K.renk[z].hex])), T.zemin, degis((v) => { T.zemin = v; })),
      ...T.katman.map((k, i) => {
        const q = K.desen[k.desen];
        return e('section.secenek', {}, e('header', {}, e('h3', {}, q.ad), e('button.metin', { type: 'button', 'aria-label': `${q.ad}: kaldır`, onclick: () => { T.katman.splice(i, 1); this.ciz(); this.hesap(); this.form.querySelector('input:checked')?.focus(); } }, 'Kaldır')),
          secim('Renk', R, k.renk, degis((v) => { k.renk = v; })), q.yer.length > 0 && secKutu('Araçtaki yeri', q.yer.map((y) => [y, K.yer[y]]), k.yer ?? q.yer[0], degis((v) => { k.yer = v; })),
          Object.entries(q.ayar).map(([a, [lo, hi, ilk]]) => surgu(AYAR[a][0], AYAR[a][1] && ' ' + AYAR[a][1], [lo, hi], k[a] ?? ilk, degis((v) => { k[a] = v; }))));
      }),
      T.katman.length < K.enCok ? e('fieldset.secim', {}, e('legend', {}, 'Desen ekle'), Object.entries(K.desen).map(([d, q]) => e('button.ikincil', { type: 'button', onclick: () => { T.katman.push({ desen: d, renk: bosRenk() }); this.ciz(); this.hesap(); [...this.form.querySelectorAll('.secenek')].at(-1).scrollIntoView({ block: 'nearest' }); } }, q.ad))) : e('p.soluk', {}, `En çok ${K.enCok} desen konur.`));
    this.hesap();
  },
  renkler() { const K = D.kaplama, T = this.T; return [...(T.zemin === 'yok' ? [] : [['zemin', K.renk[T.zemin].hex]]), ...T.katman.map((k) => [k.desen, K.renk[k.renk].hex])]; },
  hemen() { if (this.F) this.sahne?.folyo(this.F, this.Fad); this.sahne?.hemen(this.renkler()); },
  hesap() {
    this.sahne?.hemen(this.renkler()); const ad = this.renkler().map(([k]) => k);
    clearTimeout(this.bekle); hatirla('kaplama', this.T); this.yer.setAttribute('aria-busy', 'true'); const n = ++this.son;
    this.bekle = setTimeout(async () => {
      try {
        const { folyo } = await iste('/api/studyo/kaplama', this.T); if (n !== this.son) return;
        this.F = folyo; this.Fad = ad; this.sahne?.folyo(folyo, ad); this.hata.hidden = true;
        this.alan.replaceChildren(...folyo.flatMap((f, i) => [i ? ' · ' : '', e('span', {}, f.ad), `: ${Math.round(f.cm2)} cm²`]));
        const bos = folyo.find((f) => f.bos); if (bos) { this.hata.textContent = `${bos.ad} araca değmiyor. Yerini ya da boyunu değiştir.`; this.hata.hidden = false; }
        const t = encodeURIComponent(JSON.stringify(this.T));
        this.indir.replaceChildren(e('a.ana', { href: '/api/studyo/sablon.pdf?t=' + t, download: 'zifyr-kaplama.pdf' }, 'Kesim şablonunu indir (PDF)'), e('a.ikincil', { href: '/api/studyo/sablon.zip?t=' + t, download: 'zifyr-kaplama.zip' }, 'SVG indir'));
      } catch (h) {
        if (n !== this.son) return; if (this.F) this.sahne?.folyo(this.F, this.Fad); this.hata.replaceChildren(h.message); this.hata.hidden = false;
        this.indir.replaceChildren(e('button.ikincil', { type: 'button', onclick: () => this.hesap() }, 'Yeniden dene'));
      }
      if (n === this.son) this.yer.removeAttribute('aria-busy');
    }, n > 1 ? 220 : 0);                                       // sürgü oynarken bekler; ilk açılışta beklenecek bir şey yok
  },
};

/* ---------- fotoğraf (yalnız benzetim) ---------- */
const foto = {
  kur(d) {
    const A = this.A = {}, yer = e('div.sahne', {}, e('p', {}, d.hazir ? 'Henüz kare yok. Açıyı ve ışığı seç, çek.' : 'Fotoğraf kipi Unity dünyasıyla çalışır. Benzetimi --unity ile aç.')), indir = e('div.sira'), eski = hatirla('foto') || {};
    for (const [k, [lo, hi, ilk]] of Object.entries(d.ayar)) A[k] = eski[k] >= lo && eski[k] <= hi ? eski[k] : ilk;
    for (const [k, L] of [['saat', d.saat], ['hava', d.hava], ['boyut', Object.keys(d.boyut)]]) A[k] = L.includes(eski[k]) ? eski[k] : L[0];
    const f = (k) => (v) => { A[k] = v; hatirla('foto', A); }, adim = { uzak: 0.05, bak_y: 0.01, poz: 0.25 };
    const cek = yap(async () => {
      yer.setAttribute('aria-busy', 'true');
      try {
        const y = await iste('/benzetim/foto', A), u = '/benzetim/foto/' + y.ad;
        yer.replaceChildren(e('img', { src: u, alt: `Çekilen kare, ${y.en} × ${y.boy}` })); indir.replaceChildren(e('a.ikincil', { href: u, download: y.ad }, 'Kareyi indir'));
      } finally { yer.removeAttribute('aria-busy'); }
    });
    $('p-foto').append(e('div.durum', {}, e('h2.bas', {}, 'İkizdeki aracı çek'), e('p', {}, 'Yalnız benzetimde çalışır. Araç o an nerede duruyorsa orada çekilir.')),
      e('div.iki', {}, e('div.yapis', {}, yer, indir), e('div', {}, Object.entries(FOTO).map(([k, [ad, b]]) => surgu(ad, b, d.ayar[k], A[k], f(k), adim[k])),
        secim('Günün saati', d.saat.map((x) => [x, FAD[x]]), A.saat, f('saat')), secim('Hava', d.hava.map((x) => [x, FAD[x]]), A.hava, f('hava')), secim('Boyut', Object.keys(d.boyut).map((x) => [x, FAD[x]]), A.boyut, f('boyut')),
        e('div.sira', {}, e('button.ana', { type: 'button', onclick: cek }, 'Fotoğraf çek')))));
  },
};

/* ---------- sayfa ---------- */
function sekmeler(L) {
  const kap = $('sekme'), kurulu = new Set();
  const ac = (k, odak) => {
    for (const [a] of L) { const s = $('s-' + a), v = a === k; s.setAttribute('aria-selected', String(v)); s.tabIndex = v ? 0 : -1; $('p-' + a).hidden = !v; if (v && odak) s.focus(); }
    history.replaceState(null, '', '#' + k); if (!kurulu.has(k)) { kurulu.add(k); L.find(([a]) => a === k)[2](); }
  };
  kap.replaceChildren(...L.map(([k, ad]) => e('button', { type: 'button', id: 's-' + k, role: 'tab', 'aria-controls': 'p-' + k, onclick: () => ac(k) }, ad)));
  kap.onkeydown = (o) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[o.key]; if (!y) return; const i = L.findIndex(([a]) => 's-' + a === document.activeElement.id); if (i >= 0) { o.preventDefault(); ac(L[(i + y + L.length) % L.length][0], true); } };
  kap.hidden = L.length < 2; ac(L.some(([a]) => '#' + a === location.hash) ? location.hash.slice(1) : L[0][0]);
}
async function basla() {
  $('kopuk').hidden = true; $('bekle').hidden = false;
  try {
    D = await iste('/api/studyo'); $('sim').hidden = !D.sim;
    const f = D.sim ? await iste('/benzetim/foto').catch(() => null) : null;
    const L = [D.garaj && ['garaj', 'Sanal garaj', () => garaj.kur()], D.kaplama && ['kaplama', 'Kaplama', () => kaplama.kur()], f && ['foto', 'Fotoğraf', () => foto.kur(f)]].filter(Boolean);
    $('bekle').hidden = true; if (L.length) sekmeler(L);
  } catch (h) { $('bekle').hidden = true; $('kopuk').firstElementChild.textContent = h.message; $('yeniden').hidden = h.kod === 403; $('kopuk').hidden = false; }
}
$('yeniden').onclick = basla;
basla();
