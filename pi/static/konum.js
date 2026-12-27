/* Zifyr konum ve hareket sayfası. Yalnız araçtaki sunucuyla konuşur (surucu_yardim.py); dışarıya istek yapmaz. Sürüş komutu göndermez. */
import { dortlu } from './dortlu.js';
const $ = (id) => document.getElementById(id);
const tr = (n, k = 0) => n.toFixed(k).replace('.', ',').replace(/^-/, '−');
const renk = (ad) => getComputedStyle(document.documentElement).getPropertyValue(`--${ad}`).trim();          // tuval, sayfanın temasındaki renkle çizilir
const yaz = (el, s) => { if (el.textContent !== s) el.textContent = s; };
const iz = { no: 0, p: [] };
let son = null, sekme = 'harita', sonOlay = null, harita = null, kopuk = 0, ses = null, acik = null;

async function al(yol, secenek) { const r = await fetch(yol, { cache: 'no-store', signal: AbortSignal.timeout(4000), ...secenek }); const d = await r.json(); if (!r.ok) throw Object.assign(new Error(d.hata || 'Araç yanıt vermedi'), { arac: true }); return d; }
async function komut(d) {
  try { await al('konum/komut', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) }); return true; }
  catch (h) { bilgi(h.arac ? h.message : 'Araca ulaşılamadı, tekrar dene'); return false; }
}
let bilgiT;
function bilgi(s, dugme, is) {
  const b = $('bilgi'); b.replaceChildren(s); clearTimeout(bilgiT);
  if (dugme) { const d = document.createElement('button'); d.textContent = dugme; d.onclick = () => { b.hidden = true; is(); }; b.append(d); }
  b.hidden = false; bilgiT = setTimeout(() => { b.hidden = true; }, dugme ? 8000 : 4000);
}

/* ---------- Harita: kuzey yukarıda, bütün iz sığar. Arka plan olmadan da çalışır ---------- */
function ciz(tuval, { p, ev, arac, r, yon, kesin, sinir, zemin, sonNokta }) {
  const W = tuval.clientWidth, H = tuval.clientHeight, z = devicePixelRatio || 1; if (!W || !H) return;
  if (tuval.width !== Math.round(W * z) || tuval.height !== Math.round(H * z)) { tuval.width = Math.round(W * z); tuval.height = Math.round(H * z); }
  const c = tuval.getContext('2d'); c.setTransform(z, 0, 0, z, 0, 0); c.clearRect(0, 0, W, H);
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  const kat = (x, y, q = 0) => { x0 = Math.min(x0, x - q); x1 = Math.max(x1, x + q); y0 = Math.min(y0, y - q); y1 = Math.max(y1, y + q); };
  for (const n of p) kat(n[0], n[1]); if (ev) kat(ev[0], ev[1], sinir || 3); if (arac) kat(arac[0], arac[1], r);
  if (x0 > x1) return;
  const o = Math.min((W - 48) / Math.max(x1 - x0, 20), (H - 64) / Math.max(y1 - y0, 20)), mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
  const X = (x) => W / 2 + (x - mx) * o, Y = (y) => H / 2 - 8 - (y - my) * o;
  const R = Object.fromEntries(['gri', 'metin', 'kirmizi', 'kirmizi-metin', 'harita', 'yol', 'bina', 'su', 'alan', 'iz'].map((a) => [a, renk(a)]));
  const daire = (n, q, dolu, cizgi, kes = []) => { c.beginPath(); c.arc(X(n[0]), Y(n[1]), q, 0, 7); if (dolu) { c.fillStyle = dolu; c.fill(); } if (cizgi) { c.strokeStyle = cizgi; c.lineWidth = 1.5; c.setLineDash(kes); c.stroke(); c.setLineDash([]); } };
  for (const k of zemin || []) {
    c.beginPath(); k.p.forEach((n, i) => (i ? c.lineTo(X(n[0]), Y(n[1])) : c.moveTo(X(n[0]), Y(n[1]))));
    if (k.t === 'yol') { c.strokeStyle = R.yol; c.lineWidth = 3; c.stroke(); } else { c.fillStyle = R[k.t] || R.alan; c.fill(); }
  }
  if (sinir && ev) daire(ev, sinir * o, null, R.gri, [6, 6]);
  // İz: kesin yer düz çizgi, zayıf uydu kesikli
  c.lineWidth = 2.5; c.lineJoin = c.lineCap = 'round'; c.strokeStyle = R.iz;
  for (let i = 1; i < p.length; i++) {
    if (Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]) > 25) continue;
    const iyi = p[i][2] && p[i - 1][2]; c.beginPath(); c.setLineDash(iyi ? [] : [2, 7]); c.moveTo(X(p[i - 1][0]), Y(p[i - 1][1]));
    while (i + 1 < p.length && !!(p[i + 1][2] && p[i][2]) === !!iyi && Math.hypot(p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1]) <= 25) { c.lineTo(X(p[i][0]), Y(p[i][1])); i++; }
    c.lineTo(X(p[i][0]), Y(p[i][1])); c.stroke();
  }
  c.setLineDash([]); c.font = '14px ' + getComputedStyle(document.body).fontFamily; c.textAlign = 'center';
  if (ev) { const x = X(ev[0]), y = Y(ev[1]); c.fillStyle = R.metin; c.fillRect(x - 5, y - 5, 10, 10); const q = Math.max(36, Math.min(W - 36, x)); c.strokeStyle = R.harita; c.lineWidth = 4; c.strokeText('Başlangıç', q, y + 22); c.fillText('Başlangıç', q, y + 22); }
  if (sonNokta && p.length) daire(p[p.length - 1], 6, R.kirmizi);
  if (arac) {
    daire(arac, Math.max(r * o, 8), `color-mix(in srgb, ${R.kirmizi} 14%, transparent)`, R['kirmizi-metin'], kesin ? [] : [4, 5]);
    if (kesin) {                                   // zayıf uyduda nokta çizilmez, yalnız daire
      c.save(); c.translate(X(arac[0]), Y(arac[1])); c.fillStyle = R.kirmizi; c.beginPath();
      if (yon == null) c.arc(0, 0, 6, 0, 7); else { c.rotate(-yon * Math.PI / 180); c.moveTo(12, 0); c.lineTo(-8, 7); c.lineTo(-4, 0); c.lineTo(-8, -7); }
      c.fill(); c.restore();
    }
  }
  const adim = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000].find((q) => q * o >= 48) || 5000;
  c.strokeStyle = c.fillStyle = R.gri; c.lineWidth = 1.5; c.beginPath(); c.moveTo(12, H - 18); c.lineTo(12, H - 12); c.lineTo(12 + adim * o, H - 12); c.lineTo(12 + adim * o, H - 18); c.stroke();
  c.textAlign = 'left'; c.fillText(adim >= 1000 ? `${adim / 1000} km` : `${adim} m`, 18, H - 18); c.fillText('Kuzey ↑', 12, 22);
}

/* ---------- Canlı durum ---------- */
const OLAY_EK = {
  carpma: (e) => `${{ on: 'Önden', arka: 'Arkadan', sag: 'Sağdan', sol: 'Soldan' }[e.yon]}, hız değişimi ${tr(e.hiz_degisimi_mps * 3.6)} km/sa`,
  devrilme: (e) => `${e.egim_derece}°`, savrulma: (e) => `${e.yon === 'sol' ? 'Sola' : 'Sağa'}`, dik_yokus: (e) => `${Math.abs(e.derece)}° ${e.derece > 0 ? 'çıkış' : 'iniş'}`,
  yan_egim: (e) => `${Math.abs(e.derece)}° ${e.derece > 0 ? 'sağa' : 'sola'}`, sinir_uyari: (e) => `Başlangıca ${e.uzaklik_m} m`, sinir_asildi: (e) => `Başlangıca ${e.uzaklik_m} m`,
  patinaj: () => '', yokusta_kayma: (e) => `${Math.abs(e.derece)}° ${e.derece > 0 ? 'çıkış' : 'iniş'}`, kurcalama: (e) => (e.teker ? 'Teker döndü' : 'Yerinden oynatıldı'),
};
const once = (s) => (s < 5 ? 'şimdi' : s < 60 ? `${s} sn önce` : s < 3600 ? `${Math.floor(s / 60)} dk önce` : `${Math.floor(s / 3600)} sa önce`);
const olaylar = [];
const siddet = (s) => (s < 0.35 ? 'hafif' : s < 0.7 ? 'orta' : 'sert');

function canli(d) {
  if (!son) yerlestir(d.oz); son = d; const K = d.konum, h = d.hareket; dortlu(d.dortlu, $('dortlu'));
  if (d.oz?.konum !== false) yaz($('uydu'), K.durum === 'yok' ? 'Uydu aranıyor' : K.durum === 'kayip' ? 'Konum kayıp' : `${d.uydu ?? 0} uydu, ±${tr(K.r)} m`);
  const devrik = h.kesik?.includes('devrilme'), carpti = h.kesik?.includes('carpma');
  uyar(devrik ? 'Araç devrildi, motor kesildi. Düzelt ve gazı bırak.' : carpti ? 'Çarpma algılandı, motor kesildi. Gazı bırakınca açılır.' : d.bozuk ? 'Hareket algılama durdu. Sürüş çalışıyor, devrilme koruması yok.' : !h.ok && d.oz?.egim !== false ? 'Eğim sensörü yanıt vermiyor. Devrilme koruması yok.'
    : d.oz?.konum === false ? '' : K.durum === 'zayif' ? 'Uydu zayıf. Araç dairenin içinde bir yerde.' : d.sinir.hal === 'disari' ? 'Sınırın dışındasın, hız düşürüldü.' : '', !(devrik || carpti || d.sinir.hal === 'disari'));
  if (d.iz.no !== iz.no) { iz.no = d.iz.no; iz.p = []; }
  iz.p.length = d.iz.bas; iz.p.push(...d.iz.p);
  if (sekme === 'harita') haritaYaz(d); if (sekme === 'hareket') hareketYaz(d);
  olayIsle(d.olaylar);
}
function haritaYaz(d) {
  const K = d.konum, e = d.ev, bos = $('bos');
  bos.hidden = K.durum !== 'yok'; if (!bos.hidden) yaz(bos, 'Uydu aranıyor. Açık havada bir iki dakika sürebilir.');
  if (K.durum !== 'yok' && !harita) haritaAl();
  ciz($('tuval'), { p: iz.p, ev: d.evXY, arac: K.x == null ? null : [K.x, K.y], r: K.r, yon: K.yon, kesin: K.durum === 'iyi', sinir: d.sinir.acik ? d.sinir.r : 0, zemin: harita?.cizgi });
  $('ok').classList.toggle('yonsuz', e?.ok == null); if (e?.ok != null) $('ok').querySelector('path').style.transform = `rotate(${e.ok}deg)`;
  yaz($('uzak'), !e ? '–' : e.yakin ? 'Yakınında' : `${e.m} m`);
  const taraf = e?.ok == null ? '' : Math.abs(e.ok) < 20 ? 'düz ileride' : Math.abs(e.ok) > 160 ? 'tam arkada' : e.ok > 0 ? 'sağda' : 'solda';
  yaz($('uzakAlt'), !e ? (K.durum === 'kayip' ? 'Konum kayıp, yön gösterilemiyor' : 'Başlangıç bekleniyor') : e.yakin ? `Başlangıç ${e.hata} m içinde, gözle bak` : e.ok != null ? `Başlangıç ${taraf}, ±${e.hata} m` : `Başlangıç ${e.pusula} yönünde. Ok için biraz ileri git`);
  $('tuval').setAttribute('aria-label', `Aracın izi. ${$('uzak').textContent}, ${$('uzakAlt').textContent}`);
  $('baslangic').disabled = K.durum !== 'iyi'; yaz($('baslangic'), K.durum === 'iyi' ? 'Burayı başlangıç yap' : 'Kesin konum bekleniyor');
  $('sinir').setAttribute('aria-checked', d.sinir.acik); $('yaricap').hidden = !d.sinir.acik;
  yaz($('sinirAlt'), d.sinir.hal === 'bilinmiyor' ? 'Kesin konum yok, sınır şu an çalışmıyor.' : 'Dışına çıkınca hız düşer. Birkaç metre şaşabilir.');
  if (!$('yaricap').children.length) for (const r of d.secenek) { const b = document.createElement('button'); b.textContent = `${r} m`; b.dataset.r = r; b.onclick = () => komut({ ne: 'sinir', acik: true, yaricap: r }).then(oku); $('yaricap').append(b); }
  for (const b of $('yaricap').children) b.setAttribute('aria-pressed', +b.dataset.r === d.sinir.r);
}
function hareketYaz(d) {
  const h = d.hareket, a = d.anahtar, k = (x) => Math.max(-105, Math.min(105, x * 100));
  // Nokta sürücünün hissettiği yöne gider: sola dönüşte sağa, frende öne
  $('gn').style.transform = h.ok ? `translate(${k(h.gYan)}px, ${k(h.gBoy)}px)` : ''; $('gn').style.opacity = h.ok ? 1 : 0;
  $('g').setAttribute('aria-label', h.ok ? `g kuvveti: yana ${tr(Math.abs(h.gYan), 1)}, boyuna ${tr(Math.abs(h.gBoy), 1)}` : 'g kuvveti ölçülemiyor');
  yaz($('tYan'), h.ok ? `${tr(h.tepeYan, 1)} g` : 'Veri yok'); yaz($('tBoy'), h.ok ? `${tr(h.tepeBoy, 1)} g` : 'Veri yok');
  const aci = (x, art, eksi, cok) => (!h.ok ? 'Veri yok' : Math.abs(x) < 2 ? 'Düz' : `${Math.abs(x)}° ${x > 0 ? art : eksi}${cok ? ', dik' : ''}`);
  yaz($('yokus'), aci(h.yokus, 'çıkış', 'iniş', h.dikYokus)); yaz($('yatma'), aci(h.yan, 'sağa', 'sola', h.yanEgim));
  for (const b of document.querySelectorAll('[data-ne]')) b.setAttribute('aria-checked', a[b.dataset.ne]);
  const o = d.orta, yer = Math.abs(o.derece) < 0.1 ? '' : `${tr(Math.abs(o.derece), 1)}° ${o.derece > 0 ? 'sağa' : 'sola'} düzeltiyor`; $('ooSatir').hidden = !a.araba || d.oz?.duz_gitme === false; $('ooSifir').hidden = !a.araba || !yer;
  yaz($('ooAlt'), !o.acik ? `Düz yolda tekerin ortasını yavaşça bulur, en çok ${tr(o.enCok, 1)}° düzeltir.` : o.sinirda ? `${yer}. Sınıra geldi: bakımdan orta ayarını yap.` : `${yer || 'Düzeltme yok'}. ${o.ogreniyor ? 'Şu an öğreniyor.' : 'Düz yolda sürerken öğrenir.'}`);
  $('dgSatir').hidden = !a.araba || d.oz?.duz_gitme === false; yaz($('dgAlt'), `Araç kendiliğinden dönerse direksiyonu en çok %${a.guc} düzeltir.`); $('dene').hidden = !d.sim;
  yaz($('paAlt'), !a.park_alarmi ? 'Araç kapalı ya da kilitliyken oynatılırsa bu ekran öter.' : a.kuruldu ? 'Kuruldu. Bu ekranı açık tut.' : 'Aracı kilitle, 5 sn kıpırdamazsa kurulur.');
}
function olayIsle(yeni) {
  for (const o of yeni) { olaylar.unshift({ ...o, an: Date.now() - o.once * 1000 }); if (sonOlay !== null && o.ad === 'kurcalama') ot(); sonOlay = o.sira; }
  sonOlay ??= 0; olaylar.length = Math.min(olaylar.length, 30);
  if (sekme !== 'hareket') return;
  const g = olaylar.filter((o) => o.evre !== 'bitti').slice(0, 6), ul = $('olaylar');
  if (!g.length) { if (!ul.querySelector('.yok')) ul.innerHTML = '<li class="yok">Devrilme, çarpma ya da kayma olursa burada görünür.</li>'; return; }
  ul.replaceChildren(...g.map((o) => { const li = document.createElement('li'), a = document.createElement('span'), s = document.createElement('small'), z = document.createElement('span'); a.textContent = o.yazi; s.textContent = [OLAY_EK[o.ad]?.(o.ek), o.ad === 'carpma' ? siddet(o.siddet) : ''].filter(Boolean).join(', '); a.append(s); z.textContent = once(Math.round((Date.now() - o.an) / 1000)); li.append(a, z); return li; }));
}
/* Araçta olmayan parçanın bölümü hiç çıkmaz (beyin.md). Eski sunucuda oz yoktur: hepsi açık sayılır. */
function yerlestir(oz = {}) {
  const kapali = { harita: oz.konum === false, hareket: oz.egim === false, surusler: oz.konum === false || oz.surus === false };
  for (const b of document.querySelectorAll('nav button')) b.hidden = !!kapali[b.dataset.sekme];
  const kalan = Object.keys(kapali).filter((k) => !kapali[k]); document.querySelector('nav').hidden = kalan.length < 2;
  $('sinir').closest('.satir').hidden = oz.sinir === false; $('paAd').closest('.satir').hidden = oz.park_alarmi === false;
  if (!kalan.length) {
    for (const s of Object.keys(kapali)) $(s).hidden = true;
    const p = document.createElement('p'); p.style.cssText = 'margin:0;padding:16px 24px'; p.textContent = 'Bu araçta GPS ve hareket sensörü yok. Takılınca konum ve eğim burada görünür.'; $('uyari').after(p);
  } else if (kapali[sekme]) gec(kalan[0]);
}
function uyar(s, sakin) { const u = $('uyari'); u.hidden = !s; u.classList.toggle('sakin', !!sakin); yaz(u, s); }
function ot() {
  navigator.vibrate?.([300, 150, 300]); if (!ses) return;
  const o = ses.createOscillator(), g = ses.createGain(), t = ses.currentTime; o.type = 'square'; o.connect(g).connect(ses.destination);
  for (let i = 0; i < 6; i++) { o.frequency.setValueAtTime(i % 2 ? 1320 : 990, t + i * 0.25); } g.gain.setValueAtTime(0.2, t); g.gain.linearRampToValueAtTime(0, t + 1.6); o.start(t); o.stop(t + 1.6);
}

/* ---------- Sürüşler ---------- */
const tarih = (s) => new Date(s * 1000).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
const yol = (m) => (m >= 1000 ? `${tr(m / 1000, 1)} km` : `${m} m`), sure = (s) => (s < 60 ? `${s} sn` : `${Math.round(s / 60)} dk`);
const kesen = (o) => [['devrilme', 'devrilme'], ['carpma', 'çarpma']].filter(([k]) => o[k]).map(([k, a]) => `${o[k]} ${a}`).join(', ');
function durumKutu(b, s, dugme, is) { const d = document.createElement('div'); d.className = 'durum'; const e = document.createElement('b'); e.textContent = b; d.append(e, s); if (dugme) { const t = document.createElement('button'); t.textContent = dugme; t.onclick = is; d.append(document.createElement('br'), t); } $('liste').replaceChildren(d); }
async function listele() {
  $('detay').hidden = true; $('liste').hidden = false; acik = null;
  if (!$('liste').querySelector('.kayit')) $('liste').innerHTML = '<div class="iskelet"></div>'.repeat(4);
  let l; try { l = await al('konum/surusler'); } catch { return durumKutu('Sürüşler alınamadı', 'Aracın açık ve telefonun aynı ağda olduğuna bak.', 'Tekrar dene', listele); }
  if (!l.length) return durumKutu('Henüz sürüş yok', '10 metreden uzun her sürüş bitince burada görünür. Kayıtlar yalnız araçta durur.');
  $('liste').replaceChildren(...l.map((s) => {
    const b = document.createElement('button'); b.className = 'kayit'; b.innerHTML = '<span></span><b></b><small></small><span class="olay"></span>';
    b.children[0].textContent = tarih(s.basla); b.children[1].textContent = yol(s.yol); b.children[2].textContent = `${sure(s.sure)}, en çok ${tr(s.hiz * 3.6)} km/sa`; b.children[3].textContent = kesen(s.olay); b.onclick = () => ac(s); return b;
  }));
}
async function ac(s) {
  let d, z = null; try { d = await al(`konum/surusler/${s.kimlik}`); if (d.iz.length) z = await al(`konum/harita?surus=${s.kimlik}`); } catch (h) { return bilgi(h.arac ? h.message : 'Sürüş açılamadı, tekrar dene'); }
  acik = { s, d, z }; $('liste').hidden = true; $('detay').hidden = false; $('dAd').textContent = tarih(s.basla); $('dBos').hidden = d.iz.length > 1; $('dAtif').hidden = !z?.cizgi.length;
  $('dOlcu').replaceChildren(...[['Yol', yol(d.yol)], ['Süre', sure(d.sure)], ['En yüksek hız', `${tr(d.hiz * 3.6)} km/sa`], ['En yüksek ivme', `${tr(d.g, 1)} g`], ...(kesen(d.olay) ? [['Olay', kesen(d.olay)]] : [])].map(([a, b]) => { const k = document.createElement('div'); k.innerHTML = '<dt></dt><dd></dd>'; k.children[0].textContent = a; k.children[1].textContent = b; return k; }));
  detayCiz(); $('listeye').focus({ preventScroll: true });
}
function detayCiz() { if (!acik) return; const p = acik.d.iz.map((n) => [n[0], n[1], n[3] <= 8]); ciz($('dTuval'), { p, ev: p[0], zemin: acik.z?.cizgi, sonNokta: true }); }
$('listeye').onclick = listele;
$('sil').onclick = () => { $('onayAd').textContent = `${tarih(acik.s.basla)} sürüşü silinsin mi?`; $('onay').showModal(); };
$('vazgec').onclick = () => $('onay').close();
$('silTamam').onclick = async () => { $('onay').close(); if (await komut({ ne: 'sil', kimlik: acik.s.kimlik })) { $('liste').replaceChildren(); await listele(); bilgi('Sürüş silindi'); } };

/* ---------- Bağlantılar ---------- */
async function haritaAl() { harita = { cizgi: [] }; try { const h = await al('konum/harita'); if (h.bekle) harita = null; else { harita = h; $('atif').hidden = !h.cizgi.length; if (h.hata) bilgi(h.hata); } } catch { harita = null; } }
function gec(k) { sekme = k; for (const b of document.querySelectorAll('nav button')) b.setAttribute('aria-pressed', b.dataset.sekme === k); for (const s of ['harita', 'hareket', 'surusler']) $(s).hidden = s !== k; if (k === 'surusler') listele(); else if (son) canli({ ...son, olaylar: [], iz: { no: iz.no, bas: iz.p.length, p: [] } }); history.replaceState(null, '', k === 'harita' ? 'konum' : `#${k}`); }
for (const b of document.querySelectorAll('nav button')) b.onclick = () => gec(b.dataset.sekme);
$('baslangic').onclick = async () => { if (await komut({ ne: 'baslangic' })) bilgi('Başlangıç buraya alındı', 'Geri al', () => komut({ ne: 'baslangic_geri' }).then(oku)); oku(); };
$('sinir').onclick = () => komut({ ne: 'sinir', acik: !son?.sinir.acik, yaricap: son?.sinir.r }).then(oku);
for (const b of document.querySelectorAll('[data-ne]')) b.onclick = () => { if (b.dataset.ne === 'park_alarmi') { ses ??= new AudioContext(); ses.resume(); } komut({ ne: b.dataset.ne, acik: b.getAttribute('aria-checked') !== 'true' }).then(oku); };
$('ooSifir').onclick = async () => { if (await komut({ ne: 'orta_sifirla' })) bilgi('Öğrenilen sıfırlandı', 'Geri al', () => komut({ ne: 'orta_geri' }).then(oku)); oku(); };
for (const b of document.querySelectorAll('[data-dene]')) b.onclick = () => komut({ ne: 'dene', olay: b.dataset.dene });
addEventListener('resize', () => { if (acik) detayCiz(); });

let suruyor = false;
async function oku() {
  if (suruyor) return; suruyor = true;
  try { canli(await al(`konum/durum?no=${iz.no}&iz=${iz.p.length}&olay=${sonOlay ?? 0}`)); kopuk = 0; document.body.classList.remove('kopuk'); }
  catch (h) { if (!h.arac && !(h instanceof DOMException) && !(h instanceof TypeError)) console.error(h); if (++kopuk > 3) { document.body.classList.add('kopuk'); uyar('Araçla bağlantı yok, yeniden deneniyor.', true); yaz($('uydu'), 'Bağlı değil'); } }
  suruyor = false;
}
(async function dongu() { if (!document.hidden) await oku(); setTimeout(dongu, kopuk > 3 ? 1500 : 250); })();
if (['#hareket', '#surusler'].includes(location.hash)) gec(location.hash.slice(1));
