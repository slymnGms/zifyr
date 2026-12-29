/* Zifyr sürüş uygulaması, oyun: operasyon görevleri, sonar görüşü ve mürettebat girişi (araç tarafı: pi/operasyon.py, pi/sonar_gorus.py, pi/murettebat.py).
   Giriş "Tur ve oyunlar" sayfasındadır. Kuralların hepsi araçtadır; burası ister ve gösterir. Sonar görüşünde görüntü akmaya devam eder,
   üstü örtülür: sensör susunca kamera beklemeden geri gelir. Telsizi, Ayarlar'da ses açıksa telefon okur. */
import { el } from './surus-konfor.js';
import { sonarCiz, sonarHazirla } from './surus-sonar.js';
const uyg = window.__zifyr, kok = document.getElementById('uyg');
const tr = (n, k = 1) => n.toFixed(k).replace('.', ',');
const T = () => uyg.arka.hello && uyg.arka.son, oz = () => uyg.arka.g.oz;
const KIT = { guc: 'Güç kiti', hiz: 'Hız kiti', gizlilik: 'Gizlilik kiti' };

document.head.append(Object.assign(document.createElement('style'), { textContent: `
.op-cip{position:absolute;min-height:52px;display:flex;align-items:center;gap:8px;padding:4px 4px 4px 16px;box-sizing:border-box;background:#14171b;box-shadow:0 0 0 1px rgb(255 255 255 / .1),0 8px 24px rgb(4 6 10 / .6);animation:op-gir .2s ease-out}
.op-cip[hidden],.op-cip [hidden]{display:none}
.op-cip>span{flex:1;min-width:0}
.op-cip b{display:block;font-size:18px;line-height:22px;font-weight:600;font-variant-numeric:tabular-nums}
.op-cip small{display:block;font-size:14px;line-height:18px;color:#b4bac3;font-variant-numeric:tabular-nums}
.op-cip button{flex:none;height:44px;padding:0 14px;background:#2a2f36;color:#eef1f5;font-size:16px;font-weight:600}
.op-cip i{position:absolute;left:0;right:0;bottom:0;height:3px;background:#ff3b2f;transform:scaleX(0);transform-origin:0 0;transition:transform .2s ease-out}
.op-sonar{position:absolute;inset:0;width:100%;height:100%;background:#060708}
[data-sonar] .is-gir{visibility:hidden}
@keyframes op-gir{from{opacity:0;transform:scale(.97)}}
@media (prefers-reduced-motion:reduce){.op-cip{animation:none}.op-cip i{transition:none}}` }));

/* ---------- Araçla konuşma: her isteğin yanıtı aynı türden gelir ---------- */
let ws = null, bekleyen = {};
function mesaj(m) { const d = JSON.parse(m.data), f = bekleyen[d.type]; if (f && 'hata' in d && ['sonar', 'operasyon'].includes(d.type)) { delete bekleyen[d.type]; f(d.hata); } }
function iste(type, is, ek) {
  return new Promise((tamam, red) => {
    const z = setTimeout(() => { delete bekleyen[type]; red(new Error('Araca ulaşılamadı. Bağlantıyı kontrol et.')); }, 3000);
    bekleyen[type] = (hata) => { clearTimeout(z); hata ? red(new Error(hata)) : tamam(); }; uyg.arka.gonder({ type, is, ...ek });
  });
}
async function yap(...x) { try { await iste(...x); } catch (e) { uyg.soyle(e.message, 3200); } }

/* ---------- Pencere ---------- */
const SAYFA = {
  gorev: ['operasyon_kipi', 'Görevler', 'Evdeki işaretler hedef olur', () => { const o = T()?.operasyon; return o?.durum === 'suruyor' ? o.ad : ''; }],
  sonar: ['sonar_gorusu', 'Sonar görüşü', 'Kamera kapanır, yalnız sensörler görür', () => (T()?.sonarGorus?.acik ? 'Açık' : '')],
};
class Pencere {
  constructor() {
    document.head.append(el('link', { rel: 'stylesheet', href: `${(window.ZIFYR || {}).taban ?? '/s/'}konfor.css` }));
    this.ad = el('h1', { id: 'op-ad', tabindex: '-1' }); this.geri = el('button', { type: 'button', class: 'dn-geri', 'aria-label': 'Listeye dön', onclick: () => this.git(null) }); this.geri.innerHTML = '<svg aria-hidden="true" width="12" height="20" viewBox="0 0 12 20" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 2L2 10L10 18"/></svg>';
    this.govde = el('div', { class: 'kf-govde' });
    this.d = el('dialog', { class: 'kf dn', 'aria-labelledby': 'op-ad', onclose: () => clearInterval(this.z) }, el('header', {}, el('div', { class: 'dn-bas' }, this.geri, this.ad), el('button', { type: 'button', class: 'kf-duz', onclick: () => this.d.close() }, 'Kapat')), this.govde);
    this.d.addEventListener('keydown', (e) => { if (e.code === 'Space' && !e.target.closest('button, a, input')) return; e.stopPropagation(); });      // boşluk yine STOP
    this.d.addEventListener('cancel', (e) => { if (this.sekme) { e.preventDefault(); this.git(null); } });
    document.body.append(this.d);
  }
  ac(sekme = null) { if (!this.d.open) this.d.showModal(); clearInterval(this.z); this.z = setInterval(() => this.ciz(), 300); this.git(sekme); }
  git(id) { const once = this.sekme; this.sekme = id; this.hata = null; this.imza = ''; this.geri.hidden = !id; this.ad.textContent = id ? SAYFA[id][1] : 'Operasyon'; this.ciz(); this.govde.scrollTop = 0; (id ? this.ad : this.govde.querySelector(`[data-o="${once}"]`) || this.ad).focus(); }
  async is(...x) { if (this.mesgul) return false; this.mesgul = true; this.hata = null; this.ciz(true); try { await iste(...x); return true; } catch (e) { this.hata = e.message; return false; } finally { this.mesgul = false; this.ciz(true); } }
  ciz(zorla) {
    const t = T(), d = !t ? null : this.sekme === 'gorev' ? { ...t.operasyon, gurultu: 0, iz: 0, uzak: 0, sure: 0, kalan: 0 } : this.sekme === 'sonar' ? { ...t.sonarGorus, nokta: 0 } : [t.operasyon?.durum, t.sonarGorus?.acik, t.murettebat?.bagli], imza = JSON.stringify([this.sekme, d, this.hata, this.mesgul]);
    if (!zorla && imza === this.imza) return; this.imza = imza;
    const o = this.govde.contains(document.activeElement) ? document.activeElement.dataset.o : null, y = this.govde.scrollTop;
    const ic = !t ? el('div', { class: 'kf-bos', role: 'status' }, el('span', { class: 'kf-iskelet' }), el('span', { class: 'kf-iskelet' }), el('p', {}, 'Araçtan okunuyor')) : [this.hata && el('p', { class: 'kf-not', role: 'alert' }, this.hata), this.sekme ? this[this.sekme](t) : this.liste(t)];
    this.govde.replaceChildren(...[ic].flat(4).filter(Boolean)); this.govde.scrollTop = y;
    if (o) (this.govde.querySelector(`[data-o="${o}"]:not(:disabled)`) || this.ad).focus({ preventScroll: true });
  }
  dugme(o, yazi, f, tur = 'ikinci', kapali = false) { return el('button', { type: 'button', class: `kf-${tur}`, 'data-o': o, disabled: kapali || !!this.mesgul, onclick: f }, yazi); }
  surus() { this.d.close(); if (uyg.state.ekran !== 'kamera') uyg.git('kamera'); }

  liste(t) {
    return [Object.entries(SAYFA).filter(([, [o]]) => oz()[o]).map(([id, [, ad, ne, deger]]) => el('button', { type: 'button', class: 'kf-satir', 'data-o': id, onclick: () => this.git(id) }, el('span', {}, ad, el('small', {}, ne)), el('b', {}, deger()))),
      oz().murettebat_kipi && el('a', { class: 'kf-satir', href: '/murettebat', 'data-o': 'murettebat', style: 'text-decoration:none;color:inherit' }, el('span', {}, 'Mürettebat', el('small', {}, 'İkinci telefon enerjiyi, ışığı ve hedefi yönetir')), el('b', {}, t.murettebat?.bagli ? 'Bağlı' : ''))];
  }
  gorev(t) {
    const o = t.operasyon; if (!o) return el('p', { role: 'status' }, 'Araçtan görev verisi gelmiyor.');
    // Birkaç görevin ortak engeli (ör. kamera yok) bir kez, başta yazılır; satırda yalnız o göreve özel olan kalır
    const E = o.gorevler.map((g) => g.engel), engel = o.durum === 'kapali' ? E.find((x, i) => x && E.indexOf(x) !== i) || null : null;
    if (o.durum === 'kapali') return [o.neden && o.neden !== engel && el('p', { class: 'kf-not', role: 'status' }, o.neden), engel && el('p', { class: 'kf-not', role: 'status' }, engel), el('p', {}, 'İşaret avındaki 21–30 numaralı işaretleri eve koy, sonra bir görev seç.'),
      o.gorevler.map((g) => el('button', { type: 'button', class: 'kf-satir', 'data-o': g.id, disabled: !!g.engel || !!this.mesgul, onclick: async () => { if (await this.is('operasyon', 'basla', { gorev: g.id })) this.surus(); } },
        el('span', {}, g.ad, el('small', {}, (g.engel !== engel && g.engel) || `${g.hedef} hedef`), g.kit && !g.engel && el('small', {}, KIT[g.kit])), g.rekor != null && el('b', {}, `En iyi ${g.rekor}`))),
      el('p', { class: 'kf-gri' }, 'Gürültü mikrofonla değil, hızdan ve motorun çektiği akımdan hesaplanır.')];
    if (o.durum === 'suruyor') return [el('h2', { style: 'margin-top:0' }, o.ad), el('p', {}, o.sebep || 'Sebep satırı boş.'), this.dugme('sur', 'Kameraya dön', () => this.surus(), 'ana'),
      !o.sirali && [el('h2', {}, 'Sıradaki hedef'), el('div', { class: 'kf-sec', role: 'group', 'aria-label': 'Sıradaki hedef' }, o.hedefler.map((h) => el('button', { type: 'button', 'data-o': `h${h.no}`, 'aria-pressed': h.no === o.hedef, 'aria-label': h.tamam ? `Hedef ${h.no} tamam` : `Hedef ${h.no}`, disabled: h.tamam || !!this.mesgul, onclick: () => this.is('operasyon', 'sec', { no: h.no }) }, h.tamam ? 'Tamam' : `${h.no}`)))],
      this.dugme('birak', 'Görevi bırak', () => this.is('operasyon', 'birak'))];
    const iyi = o.durum === 'basarili', son = o.telsiz[o.telsiz.length - 1];
    return [el('h2', { style: 'margin-top:0' }, iyi ? 'Görev tamam' : 'Görev bitti'), iyi && el('p', { class: 'kf-deger' }, el('b', {}, `${o.puan}`), el('small', {}, o.yeniRekor ? 'Yeni en iyi puanın' : '100 üzerinden puan')), el('p', { role: 'status' }, o.neden || son?.metin || ''),
      this.dugme('yeniden', 'Yeniden oyna', async () => { if (await this.is('operasyon', 'basla', { gorev: o.gorev })) this.surus(); }, 'ana'), this.dugme('kapat', 'Görevlere dön', () => this.is('operasyon', 'kapat'))];
  }
  sonar(t) {
    const s = t.sonarGorus; if (!s) return el('p', { role: 'status' }, 'Araçtan sonar verisi gelmiyor.');
    return [s.acik ? [this.dugme('sur', 'Sürüşe dön', () => this.surus(), 'ana'), this.dugme('kapat', 'Kamerayı geri getir', () => this.is('sonar', 'kapat'))]
      : [s.engel && el('p', { class: 'kf-not', role: 'status' }, s.engel), this.dugme('ac', 'Sonar görüşünü aç', async () => { if (await this.is('sonar', 'ac')) this.surus(); }, 'ana', !!s.engel)],
      el('p', {}, 'Çevreyi yalnız mesafe sensörlerinin noktalarından görürsün. Araç Sakin modun sınırında kalır, asistan kapatılamaz.'), el('p', {}, 'Bir sensör susarsa kamera geri gelir ve araç durur. Yeniden gitmek için gazı bırakıp yeniden bas.'),
      el('p', { class: 'kf-gri' }, 'Sensörler ince, alçak ve yumuşak şeyleri kaçırabilir. Boş bir alanda dene.')];
  }
}
let pencere = null;
uyg.operasyon = { ac: (s) => (pencere ||= new Pencere()).ac(s), var_: () => { const o = oz(); return o.operasyon_kipi || o.sonar_gorusu || o.murettebat_kipi; } };

/* ---------- Telsiz ---------- */
let sozNo = null, kuyruk = [], soz = null, sozT = 0, sozDurum = null;
function telsiz(o, now) {
  const L = o?.telsiz || [], son = L.length ? L[L.length - 1].no : sozNo;
  if (sozNo == null) sozNo = son ?? 0;                                    // sayfa görev sürerken açıldı: eski sözler okunmaz
  const yeni = L.filter((s) => s.no > sozNo);
  if (o && o.durum !== sozDurum) { sozDurum = o.durum; kuyruk = []; soz = null; }      // görev bitti ya da başladı: bekleyen eski söz geçersiz
  if (yeni.length) { sozNo = son; kuyruk.push(...yeni); const ses = uyg.arka.ses; if (ses?.acik()) ses.konus({ sinif: 1, parca: yeni.map((s) => s.metin) }); }
  if (!o || o.durum === 'kapali') { kuyruk = []; soz = null; }
  if (soz && now - sozT > 2600) soz = null;
  if (!soz && kuyruk.length) { soz = kuyruk.shift(); sozT = now; }
}

/* ---------- Sürüş ekranındaki şeritler ---------- */
const kat = el('div', { class: 'is' }); kok.append(kat);
class Serit {
  constructor() {
    this.b = el('b', { role: 'status' }); this.kim = el('span'); this.s = el('span'); this.d = [0, 1].map((i) => el('button', { type: 'button', onclick: () => this.is[i]?.() })); this.iz = el('i', { 'aria-hidden': 'true' }); this.is = [];
    this.e = el('div', { class: 'op-cip koyu' }, el('span', {}, this.b, el('small', {}, this.kim, this.s)), ...this.d, this.iz); this.e.hidden = true; kat.append(this.e);
  }
  yaz(x) {
    this.e.hidden = !x; if (!x) return;
    const y = (e, m) => { if (e.textContent !== m) e.textContent = m; };
    y(this.b, x.ad); y(this.kim, x.kim ? `${x.kim}: ` : ''); y(this.s, x.alt); this.iz.style.transform = `scaleX(${(x.iz || 0) / 100})`;
    this.d.forEach((d, i) => { const q = x.dugme[i]; d.hidden = !q; if (q) { y(d, q[0]); this.is[i] = q[1]; } });
  }
}
const sG = new Serit(), sS = new Serit();
function gorevSerit(o) {
  if (!o || o.durum === 'kapali') return null;
  const ac = ['Görev', () => uyg.operasyon.ac('gorev')];
  if (o.durum !== 'suruyor') return { ad: o.durum === 'basarili' ? `Görev tamam, ${o.puan} puan` : 'Görev bitti', ...(soz ? { kim: soz.kim, alt: soz.metin } : { alt: o.neden || o.ad }), dugme: [['Sonuç', ac[1]]] };
  const hazir = o.okundu && o.isaretle, alt = soz ? { kim: soz.kim, alt: soz.metin } : { alt: hazir ? 'Hedef görünüyor. Dur ve karar ver' : o.kalan != null ? `${o.kalan} sn kaldı` : o.sesli ? `Gürültü ${o.gurultu}, iz ${o.iz}` : `Gürültü ${o.gurultu}` };
  return { ad: o.uzak == null ? `Hedef ${o.hedef}` : `Hedef ${o.hedef}, ${tr(o.uzak)} m`, ...alt, iz: o.sesli ? o.iz : 0, dugme: hazir ? [['İşaretle', () => yap('operasyon', 'isaretle')], !o.sebep && ['Hayır', () => yap('operasyon', 'hayir')]] : [ac] };
}
let sonarSira = null, geriT = -1e9;
function sonarSerit(s, now) {
  if (!s) return null;
  if (sonarSira != null && s.sira !== sonarSira && s.neden && s.neden !== 'Telefondan kapatıldı') geriT = now; sonarSira = s.sira;
  if (s.acik) return { ad: 'Sonar görüşü', alt: 'Sakin, asistan açık', dugme: [['Kapat', () => yap('sonar', 'kapat')]] };
  return now - geriT < 8000 ? { ad: 'Kamera geri geldi', alt: s.neden, dugme: [] } : null;
}

/* ---------- Sonar görüşü: çizim surus-sonar.js'te; burası yerini, veriyi ve kare döngüsünü tutar ---------- */
const tuval = el('canvas', { class: 'op-sonar', role: 'img', 'aria-label': 'Sonar görüşü: kamera kapalı, çevre sensörlerle çiziliyor' }), azH = matchMedia('(prefers-reduced-motion:reduce)');
let sonVeri = null, veriT = 0, H3 = null, hizi = 0, dongu = 0;
function sonar(t, now) {
  const s = t?.sonarGorus, iris = kok.querySelector('.iris');
  if (t !== sonVeri) {
    sonVeri = t; veriT = now;
    if (s?.acik) { const g = uyg.arka.hello.geometry; hizi = t.speed || 0; H3 = sonarHazirla(s, g, Math.tan((t.steerDeg || 0) * Math.PI / 180) / g.wheelbase_m, hizi < -0.03 ? -1 : 1); }
  }
  if (!s?.acik || !H3 || !iris || uyg.state.ekran !== 'kamera' || now - veriT > 1000) { if (tuval.parentNode) { tuval.remove(); delete kok.dataset.sonar; } cancelAnimationFrame(dongu); dongu = 0; return; }      // veri akmıyorsa da kamera geri gelir
  if (tuval.parentNode !== iris || iris.lastElementChild !== tuval) iris.append(tuval);
  kok.dataset.sonar = '';                                                   // kamerayla çalışan düğmeler de gizlenir
  if (!dongu) dongu = requestAnimationFrame(kare);
}
function kare(now) {
  dongu = 0; if (!tuval.isConnected) return;
  dongu = requestAnimationFrame(kare);
  const k = Math.min(2, devicePixelRatio || 1), W = tuval.clientWidth, H = tuval.clientHeight, c = tuval.getContext('2d');
  if (tuval.width !== Math.round(W * k) || tuval.height !== Math.round(H * k)) { tuval.width = Math.round(W * k); tuval.height = Math.round(H * k); }
  const gir = kok.querySelector('.is-gir'), r = tuval.getBoundingClientRect(), dik = W <= H * 1.08 && gir?.offsetParent;
  const y = (e) => ((e.getBoundingClientRect().bottom - r.top) / r.height) * H, ust = dik ? Math.max(112, sS.e.hidden ? 0 : y(sS.e) + 6) : 0;      // en alttaki şeridin altından başlar: yoksa önündeki engeli örter
  const alt = dik ? y(gir) : W > H ? H * 0.74 : H;                          // dikken altta gösterge, yatayda hız yazısı var
  c.setTransform(k, 0, 0, k, 0, 0); c.clearRect(0, 0, W, H); c.save(); c.translate(0, ust); sonarCiz(c, W, alt - ust, H3, { t: now / 1000, yol: hizi * Math.min(0.3, Math.max(0, now - veriT) / 1000), az: azH.matches }); c.restore();
}

let surusPuan = null;
setInterval(() => {
  if (uyg.arka.ws !== ws) { ws = uyg.arka.ws; ws?.addEventListener('message', mesaj); }
  const t = T(), now = performance.now(), V = uyg.V, E = uyg.state.ekran;
  sonar(t, now); telsiz(t?.operasyon, now);
  const p = t?.murettebat?.enerji?.surus ?? null; if (p !== surusPuan) { if (p != null && (surusPuan ?? 3) !== p) uyg.soyle(p === 3 ? 'Mürettebat gazı tam açtı' : `Mürettebat gazı %${p === 1 ? 70 : 85} ile sınırladı`, 3200); surusPuan = p; }
  const bak = t && uyg.state.on && ['kamera', 'surus'].includes(E) && V.ekT && !document.querySelector('.is-perde:not([hidden]),.ot-sayfa:not([hidden])');
  const L = [[sG, bak ? gorevSerit(t.operasyon) : null], [sS, bak ? sonarSerit(t.sonarGorus, now) : null]]; for (const [s, x] of L) s.yaz(x);
  if (!L.some(([, x]) => x)) return;
  kat.style.cssText = V.ekT; const W = parseFloat(kat.style.width), H = parseFloat(kat.style.height), yatay = W > H * 1.08, dolu = !!document.querySelector('.is-cubuk:not([hidden]),.ot-cip:not([hidden]),.yg-cip:not([hidden])');
  const yer = yatay ? (E === 'kamera' ? 'left:56px;width:270px' : `left:${W / 2 - 170}px;width:340px`) : `left:${parseFloat(V.yan) + 12}px;width:366px`; let ust = dolu || (yatay && E === 'kamera') ? 116 : 54;
  for (const [s, x] of L) if (x) { s.e.style.cssText = `top:${ust}px;${yer}`; ust += 60; }
}, 100);
