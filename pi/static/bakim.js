/* Zifyr bakım ekranı. Kurallar sunucudadır (pi/bakim.py, pi/ayar.py); burası gösterir ve ister. */
const $ = (id) => document.getElementById(id);
const tr = (n, k = 1) => n.toLocaleString('tr-TR', { maximumFractionDigits: k });
const kutu = (n) => n.toLocaleString(ZDIL.dil === 'en' ? 'en-US' : 'tr-TR', { maximumFractionDigits: 1, useGrouping: false });   // giriş kutusunda binlik noktası yok
const gun = (t) => (t ? new Date(t * 1000).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Tarih bilinmiyor');
const sure = (sn) => (sn < 60 ? `${sn} sn` : sn < 3600 ? `${Math.round(sn / 60)} dk` : `${tr(sn / 3600)} saat`);
const PARK_AD = { F1: 'Ön sol dış', F2: 'Ön sol', F3: 'Ön sağ', F4: 'Ön sağ dış', SFL: 'Sol yan, ön', SRL: 'Sol yan, arka', SRR: 'Sağ yan, arka', SFR: 'Sağ yan, ön', R1: 'Arka sol dış', R2: 'Arka sol', R3: 'Arka sağ', R4: 'Arka sağ dış' };
const DURUM = { tamam: 'Tamam', bekliyor: 'Bekleniyor', bilgi: 'Bilgi', olculmez: 'Ölçülmez', uyari: 'Uyarı', engel: 'Sürüş kilitli' };
const YON = { sol: 'Sol uç', orta: 'Orta', sag: 'Sağ uç' };

/* e('div.sinif', { oznitelik }, ...cocuk): metin her zaman textContent'tir, HTML yorumlanmaz */
function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.className = s.join(' ');
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n && k !== 'list') n[k] = v; else n.setAttribute(k, v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}
const dugme = (ad, tikla, sinif = 'ikincil', oz = {}) => e(`button.${sinif}`, { type: 'button', onclick: tikla, ...oz }, ad);

let D = null, sekme = 'isler', taslak = {}, bekle = null, acikler = new Set(), imza = {}, istekNo = 0, sonNo = 0;

/* ---------- Sunucu ---------- */
async function iste(yol, govde) {
  const no = ++istekNo;
  let y; try { y = await fetch('/api/bakim' + yol, { method: govde ? 'POST' : 'GET', cache: 'no-store', headers: { 'X-Zifyr-Saat': String(Date.now() / 1000), ...(govde ? { 'Content-Type': 'application/json' } : {}) }, body: govde ? JSON.stringify(govde) : undefined, signal: AbortSignal.timeout(6000) }); }
  catch { kopuk('Zifyr’e ulaşılamıyor. Araç açık mı, telefon aynı Wi-Fi’de mi? Yeniden deneniyor.'); throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }
  const d = await y.json().catch(() => ({}));
  if (y.status === 401 || (y.status === 403 && d.hata === 'yetki')) { D = null; bitti(d.metin || 'Bakım ekranı yalnız araç sahibine açık.'); throw new Error(d.metin); }
  $('kopuk').hidden = true;
  if (!y.ok) throw new Error(d.metin || 'İşlem yapılamadı. Yeniden dene.');
  if (no > sonNo) { sonNo = no; D = d; ciz(); }                  // geç gelen eski yanıt yenisini ezmesin
  return d;
}
/* Düğmeye bağlı istek: basılıyken kapalı, hata olursa söyler */
const yap = (f) => async (ev) => {
  const b = ev?.currentTarget; if (b?.dataset.surer) return; if (b) { b.dataset.surer = 1; b.setAttribute('aria-busy', 'true'); }
  try { await f(ev); } catch (h) { haber(h.message); } finally { if (b) { delete b.dataset.surer; b.removeAttribute('aria-busy'); } }
};
function kopuk(m) { $('kopuk').textContent = m; $('kopuk').hidden = false; }
function bitti(m) { kopuk(m); $('bekle').hidden = true; for (const x of ['isler', 'ayar', 'sina']) $('p-' + x).hidden = true; $('taslak').hidden = $('serit').hidden = true; clearTimeout(bekle); bekle = 'son'; }
async function dongu() {
  if (bekle === 'son') return;
  if (!document.hidden) { try { await iste(''); } catch { /* bildirildi */ } }
  if (bekle !== 'son') bekle = setTimeout(dongu, D?.mod ? 700 : 2000);
}
let haberT;
function haber(m, geri) {
  clearTimeout(haberT);
  $('haber').replaceChildren(e('div', {}, m, geri && dugme('Geri al', () => { $('haber').replaceChildren(); geri(); }, 'metin')));
  haberT = setTimeout(() => $('haber').replaceChildren(), geri ? 8000 : 5000);
}

/* ---------- Önce göster, sonra uygula ---------- */
const deger = (f, v) => `${tr(v, 1)} ${f.birim}`;
const farkAd = (f) => ({ park: PARK_AD[f.ad] || f.ad, direksiyon: `Direksiyon, ${f.ad.toLocaleLowerCase('tr')}` }[f.grup] || f.ad);
function goster(g, baslik, yazi, dugmeAd = 'Uygula', sonra = 'Ayar uygulandı') {
  $('onayBas').textContent = baslik; $('onayYazi').textContent = yazi; $('onayHata').hidden = true; $('onayVar').textContent = dugmeAd;
  $('onayFark').replaceChildren(...g.fark.map((f) => e('li', {}, e('span', {}, farkAd(f)), e('span', {}, `${deger(f, f.eski)} yerine `, e('b', {}, deger(f, f.yeni))))));
  $('onayVar').onclick = yap(async () => {
    try { await iste('/ayar/uygula', { onay: g.onay }); } catch (h) { $('onayHata').textContent = h.message; $('onayHata').hidden = false; return; }
    taslak = {}; imza.ayar = null; $('onay').close(); ciz(); haber(sonra, geriAl);
  });
  $('onay').showModal();
}
const geriAl = yap(async () => { await iste('/ayar/geri-al', {}); taslak = {}; imza.ayar = null; ciz(); haber('Önceki ayara dönüldü'); });
$('onayYok').onclick = () => $('onay').close();
$('taslakSil').onclick = () => { taslak = {}; imza.ayar = null; ciz(); };
$('taslakGoster').onclick = yap(async () => {
  const kotu = document.querySelector('[aria-invalid=true]'); if (kotu) { kotu.closest('details').open = true; kotu.focus(); throw new Error('Kırmızı çerçeveli değeri düzelt.'); }
  goster((await iste('/ayar/goster', { degerler: taslak })).goster, 'Bu ayarlar değişecek', 'Uyguladıktan sonra geri alabilirsin.');
});
$('bitir').onclick = yap(async () => { await iste('/mod', { on: false }); taslak = {}; imza.ayar = null; ciz(); haber(D.oz?.surus === false ? 'Bakım modu kapandı' : 'Bakım modu kapandı, sürüş kilitleri eski hâlinde'); });

/* ---------- Parçalar ---------- */
/* Yalnız içeriği değişen bölüm yeniden kurulur: açık satırlar, odak ve yazılan değer korunur */
function bolum(ad, veri, kur) {
  const i = JSON.stringify(veri); if (imza[ad] === i) return; imza[ad] = i;
  const yer = $('b-' + ad), od = document.activeElement, no = yer.contains(od) ? od.dataset.od : null;
  yer.replaceChildren(...[kur()].flat(9).filter(Boolean));
  if (no) yer.querySelector(`[data-od="${CSS.escape(no)}"]`)?.focus();
}
function acilir(id, bas, alt, sag, icerik, ac = false) {
  if (ac && !acikler.has('-' + id)) acikler.add(id);
  const d = e('details', { open: acikler.has(id), ontoggle: () => { if (d.open) { acikler.add(id); acikler.delete('-' + id); } else { acikler.delete(id); acikler.add('-' + id); } } },
    e('summary', { 'data-od': 'ac-' + id }, e('span', {}, bas, alt), sag), e('div.ic', {}, icerik));
  return d;
}
const giris = () => e('div.giris', {}, e('div', {}, e('h2', {}, 'Bakım modu kapalı'), e('p', {}, D.oz?.surus === false ? 'Ayar değiştirmek için aç.' : 'Ayar değiştirmek ve parça denemek için aç. Açıkken gaz çalışmaz; çıkınca sürüş kilitleri aynen geri gelir.')),
  dugme('Bakım modunu aç', yap(async () => { await iste('/mod', { on: true }); haber(D.oz?.surus === false ? 'Bakım modu açık' : 'Bakım modu açık, gaz kapalı'); }), 'ana', { 'data-od': 'mod' }));

/* ---------- İşler ---------- */
function isler() {
  if (!$('b-isler')) $('p-isler').append(e('div.blok', { id: 'b-isler' }), e('div', {}, e('div.blok', { id: 'b-kul' }), e('div.blok', { id: 'b-gec' })));
  bolum('isler', D.isler, () => [e('h2', {}, 'Bakım işleri'), e('p.soluk', {}, 'Aralıklar başlangıç önerisi, ölçüme dayanmıyor. Ayarlar sekmesinden değişir.'),
    D.isler.length ? D.isler.map((i) => {
      const uy = i.durum === 'geldi' || i.durum === 'yakin';
      return acilir('is-' + i.id, i.ad, e('span.doluluk' + (uy ? '.uyar' : ''), { 'aria-hidden': 'true' }, e('i', { style: `transform: scaleX(${Math.min(1, i.oran || 0)})` })), e('b' + (uy ? '.uy' : ''), {}, i.yazi), [
        e('p', {}, i.nasil),
        e('p.soluk', {}, i.boyut.map((b) => (b.gecen == null ? `${b.birim} ölçülmüyor` : `${tr(b.gecen)} / ${tr(b.aralik)} ${b.birim}`)).join(' · ') + `. Son: ${i.son ? gun(i.son.zaman) + (i.son.km == null ? '' : `, ${tr(i.son.km)} km`) : 'kayıt yok'}.`),
        dugme('Yapıldı', yap(async () => { const d = await iste('/is/yapildi', { is: i.id }); haber(`${i.ad} geçmişe yazıldı`, yap(() => iste('/is/geri-al', { no: d.kayit }))); }), i.durum === 'geldi' ? 'ana' : 'ikincil', { 'data-od': 'yap-' + i.id, 'aria-label': `${i.ad}: yapıldı` })], i.durum === 'geldi');
    }) : e('p', {}, 'Tanımlı bakım işi yok. config.json içindeki bakim bölümüne ekle.')]);
  const k = D.kullanim, say = (ad, v, yok = 'Ölçülmüyor') => e('div', {}, e('dt', {}, ad), e('dd' + (v == null ? '.yok' : ''), {}, v ?? yok));
  bolum('kul', k, () => [e('h2', {}, 'Kullanım'), k.kmNot && D.oz?.hiz_olcumu !== false && e('p.soluk', {}, k.kmNot + '.'), e('dl.sayilar', {}, D.oz?.hiz_olcumu !== false && say('Toplam yol', k.km == null ? null : `${tr(k.km, 2)} km`), D.oz?.hiz_olcumu !== false && say('Bu yolculuk', k.yolKm == null ? null : `${tr(k.yolKm, 2)} km`),
    D.oz?.surus !== false && say('Sürüş süresi', sure(Math.round(k.saat * 3600))), D.oz?.pil !== false && say('Pil çevrimi', k.cevrim == null ? null : tr(k.cevrim)), say('Açılış', String(k.acilis)), k.onceki && D.oz?.surus !== false && say('Önceki yolculuk', `${k.onceki.km == null ? '' : `${tr(k.onceki.km, 2)} km, `}${sure(k.onceki.sn)}`))]);
  bolum('gec', D.gecmis, () => [e('h2', {}, 'Geçmiş'), D.gecmis.length ? [D.gecmis.map((g) => e('div.satir', {}, e('span', {}, g.ad, e('small', {}, `${gun(g.zaman)}${g.km == null ? ', km ölçülmedi' : `, ${tr(g.km)} km`}`)),
    g.geri ? e('span.soluk', {}, 'Geri alındı') : dugme('Geri al', yap(async () => { await iste('/is/geri-al', { no: g.no }); haber(`${g.ad} kaydı geri alındı`); }), 'metin', { 'data-od': 'geri-' + g.no, 'aria-label': `${g.ad} kaydını geri al` }))),
    e('div.sira', {}, e('a.ikincil', { href: '/api/bakim/kayit.csv', download: '' }, 'Kaydı indir (CSV)'))] : e('p.soluk', {}, D.oz?.hiz_olcumu === false ? 'Henüz kayıt yok. Bir işi bitirince “Yapıldı”ya bas, tarihiyle buraya yazılır.' : 'Henüz kayıt yok. Bir işi bitirince “Yapıldı”ya bas, tarih ve km ile buraya yazılır.')]);
}

/* ---------- Ayarlar ---------- */
const canli = [];
function adim(a) {
  const ad = a.grup === 'park' ? PARK_AD[a.ad] || a.ad : a.grup === 'aralik' ? a.birim : a.ad;
  const simdi = () => (a.k in taslak ? taslak[a.k] : a.deger);
  const g = e('input', { type: 'text', inputMode: 'decimal', value: kutu(simdi()), disabled: !D.mod, autocomplete: 'off', 'aria-label': `${a.grup === 'aralik' ? a.ad + ', ' : ''}${ad} (${a.birim})`, 'data-od': a.k });
  const not_ = e('small'), satir = e('div.satir', {}, e('span', {}, a.grup === 'aralik' ? `Her ${a.birim === 'saat' ? 'sürüş saati' : a.birim}` : ad, not_), null);
  const bilgi = (h) => {
    const degis = a.k in taslak; satir.classList.toggle('degisti', degis); not_.classList.toggle('uy', !!h); g.setAttribute('aria-invalid', h ? 'true' : 'false');
    not_.textContent = h || [degis ? `Şimdiki ${tr(a.deger)}` : null, a.deger !== a.taban ? `fabrika ${tr(a.taban)}` : null, `${tr(a.enaz)} ile ${tr(a.encok)} ${a.birim}`].filter(Boolean).join(' · ');
  };
  const koy = (v) => { if (v === a.deger) delete taslak[a.k]; else taslak[a.k] = v; bilgi(); taslakCiz(); };
  const oku = () => {
    const v = Number(g.value.replace(/\s/g, '').replace(/^(\d)[.,](\d{3})$/, '$1$2').replace('−', '-').replace(',', '.'));
    if (g.value.trim() === '' || !Number.isFinite(v)) return bilgi('Sayı gir');
    if (v < a.enaz || v > a.encok) return bilgi(`${tr(a.enaz)} ile ${tr(a.encok)} ${a.birim} arasında olmalı`);
    const y = Math.min(a.encok, Math.max(a.enaz, +(Math.round(v / a.adim) * a.adim).toFixed(3))); g.value = kutu(y); koy(y);
  };
  const oyna = (y) => { const v = Math.min(a.encok, Math.max(a.enaz, +(simdi() + y * a.adim).toFixed(3))); g.value = kutu(v); koy(v); };
  g.addEventListener('change', oku);
  satir.append(e('div.adim', {}, dugme('−', () => oyna(-1), 'adimd', { disabled: !D.mod, 'aria-label': `${ad} azalt`, 'data-od': a.k + '-' }), g, dugme('+', () => oyna(1), 'adimd', { disabled: !D.mod, 'aria-label': `${ad} artır`, 'data-od': a.k + '+' })));
  bilgi(); return satir;
}
function taslakCiz() { const n = Object.keys(taslak).length; $('taslak').hidden = !n || !D?.mod; $('taslakYazi').textContent = `${n} değişiklik`; }
const dene = (yon) => yap(async () => { await iste('/sina', { ne: 'aday', yon, degerler: Object.fromEntries(Object.entries(taslak).filter(([k]) => k.startsWith('direksiyon.'))) }); });
function ayarlar() {
  if (!$('b-ayar')) $('p-ayar').append(e('div', { id: 'b-agir' }), e('div.blok', { id: 'b-ayar' }), e('div.blok', { id: 'b-yedek' }));
  bolum('agir', D.mod, () => (D.mod ? null : giris()));
  bolum('ayar', [D.mod, D.surum, D.ayar.map((a) => a.deger)], () => {
    canli.length = 0; const G = (g) => D.ayar.filter((a) => a.grup === g), kap = !D.mod, ozet = (v) => e('b', {}, v), L = [e('h2', {}, 'Araca özel ayarlar')];
    if (G('direksiyon').length) {
      const o = G('direksiyon')[0]; L.push(acilir('direksiyon', 'Direksiyon', e('small', {}, 'Orta ve uçlar'), ozet(`${tr(o.deger)} µs`), [
        e('p.soluk', {}, 'Ön tekerleri yerden kaldır. Önce ortayı, sonra uçları ayarla. Rot kolu ya da servo zorlanmadan dursun.'), G('direksiyon').map(adim),
        e('div.sira', {}, Object.entries(YON).map(([k, ad]) => dugme(`${ad}: dene`, dene(k), 'ikincil', { disabled: kap, 'data-od': 'dene-' + k }))), e('p.soluk', { style: 'margin-top: 10px' }, 'Deneme kaydedilmemiş değeri 4 saniye tekerde gösterir.')]));
    }
    if (G('teker').length) L.push(acilir('teker', 'Teker çevresi', e('small', {}, 'Hız ve km bundan hesaplanır'), ozet(`${tr(G('teker')[0].deger)} mm`), [e('p.soluk', {}, 'Tekere işaret koy, aracı düz zeminde tam bir tur yuvarla ve aldığı yolu ölç.'), G('teker').map(adim)]));
    if (G('park').length && D.oz?.park_sensorleri !== false) {
      const n = G('park').filter((a) => a.deger).length;
      L.push(acilir('park', 'Park sensörü düzeltmesi', e('small', {}, 'Ölçüm ile gerçek mesafe farkı'), ozet(n ? `${n} sensör` : 'Yok'), [e('p.soluk', {}, 'Sensörün 50 cm önüne düz bir kutu koy. Ölçüm fazla çıkıyorsa azalt, az çıkıyorsa artır.'),
        G('park').map((a) => { const s = adim(a), o = e('small'); s.firstChild.append(o); canli.push(() => { const p = D.olcum.park?.[a.ad]; o.textContent = `Ölçülen: ${p?.st === 'ok' ? `${tr(p.d * 100)} cm` : p?.st === 'clear' ? 'önü boş' : p?.st === 'near' ? 'çok yakın' : 'veri yok'}`; }); return s; })]));
    }
    const eg = e('b'); canli.push(() => { eg.textContent = D.olcum.egim ? `${tr(D.olcum.egim[0])}° / ${tr(D.olcum.egim[1])}°` : 'Veri yok'; });
    L.push(acilir('egim', 'Eğim sıfırı', e('small', {}, 'Burun / yan yatma'), eg, [e('p.soluk', {}, 'Aracı düz zemine koy ve elini çek. Ölçüm bir saniye sürer, sonucu önce sana gösterir. Yalnız göstergedeki eğimi düzeltir.'),
      dugme('Düz zeminde sıfırla', yap(async () => goster((await iste('/egim/goster', {})).goster, 'Eğim sıfırı değişecek', 'Araç şu anki duruşunda 0° gösterecek.')), 'ikincil', { disabled: kap, 'data-od': 'egim' })]));
    const ar = G('aralik'), idler = [...new Set(ar.map((a) => a.k.split('.')[1]))];
    L.push(acilir('aralik', 'Bakım aralıkları', e('small', {}, 'Hangisi önce dolarsa'), ozet(ar.some((a) => a.deger !== a.taban) ? 'Değiştirilmiş' : 'Başlangıç önerisi'), idler.map((i) => { const x = ar.filter((a) => a.k.split('.')[1] === i); return [e('h3', { style: 'font-size: 1rem; font-weight: 600; padding: 14px 0 6px' }, x[0].ad), x.map(adim)]; })));
    L.push(e('div.satir', {}, e('span', {}, 'Araç kurulumu', e('small', {}, 'Başka bir model araca takmak için')), e('a.ikincil', { href: '/kurulum', 'data-od': 'kurulum' }, 'Aç')));
    return L;
  });
  bolum('yedek', [D.mod, D.geriVar], () => {
    const dosya = e('input', { type: 'file', accept: '.json,application/json', hidden: true, onchange: yap(async () => {
      const f = dosya.files[0]; dosya.value = ''; if (!f) return; let y; try { if (f.size > 20000) throw 0; y = JSON.parse(await f.text()); } catch { throw new Error('Bu dosya okunamadı. Buradan indirdiğin ayar yedeğini seç.'); }
      goster((await iste('/yedek/goster', { yedek: y })).goster, 'Yedekteki ayarlar yüklenecek', 'Yedekte olmayan ayarlar fabrika değerine döner.', 'Yükle', 'Yedek yüklendi'); }) });
    const sat = (ad, alt, d) => e('div.satir', {}, e('span', {}, ad, e('small', {}, alt)), d);
    return [e('h2', {}, 'Yedek'), sat('Ayar yedeği', 'Yalnız bu sayfadaki ayarlar', e('a.ikincil', { href: '/api/bakim/yedek.json', download: '' }, 'İndir')), sat('Yedekten yükle', 'Farkı önce gösterir', [dugme('Dosya seç', () => dosya.click(), 'ikincil', { disabled: !D.mod, 'data-od': 'yukle' }), dosya]),
      sat('Son değişikliği geri al', D.geriVar ? `${D.geriVar} adım geri dönülebilir` : 'Geri alınacak değişiklik yok', dugme('Geri al', geriAl, 'ikincil', { disabled: !D.mod || !D.geriVar, 'data-od': 'gerial' })),
      sat('Fabrika ayarı', 'Km ve bakım geçmişi silinmez', dugme('Fabrikaya dön', yap(async () => goster((await iste('/fabrika/goster', {})).goster, 'Fabrika ayarına dönülecek', 'Bu sayfadaki bütün ayarlar silinir. Km ve bakım geçmişi kalır.', 'Fabrikaya dön', 'Fabrika ayarına dönüldü')), 'ikincil', { disabled: !D.mod, 'data-od': 'fabrika' }))];
  });
  canli.forEach((f) => f()); taslakCiz();
}

/* ---------- Sınama ---------- */
function sinama() {
  if (!$('b-sina')) $('p-sina').append(e('div.genis', { id: 'b-sgir' }), e('div.blok', { id: 'b-sina' }), e('div.blok', { id: 'b-kontrol' }));
  bolum('sgir', D.mod, () => (D.mod || (D.oz?.surus === false && !D.isikVar && !D.servolar.length) ? null : giris()));
  const K = D.acilis;
  bolum('kontrol', K, () => [e('h2', {}, 'Açılış kontrolü'), e('p.soluk', {}, 'Her START’tan önce kendiliğinden yapılır, hiçbir parçayı oynatmaz.'),
    K.liste.map((x) => e('div.satir', {}, e('span', {}, x.ad, e('small', {}, x.de.charAt(0).toLocaleUpperCase('tr') + x.de.slice(1) + (x.ne ? `. ${x.ne}` : ''))), e('b' + (x.durum === 'uyari' || x.durum === 'engel' ? '.uy' : x.durum === 'tamam' ? '' : '.soluk'), {}, DURUM[x.durum]))),
    e('div.satir', {}, e('span', {}, 'Araç sağlığı', e('small', {}, 'Sensör sınaması, yuvarlanma, hafıza kartı, günlük, güvenlik')), e('a.ikincil', { href: '/teshis', 'data-od': 'teshis' }, 'Aç')),
    e('div.satir', {}, e('span', {}, 'Zifyr Tanı', e('small', {}, 'Bütün ölçümler 3B aracın üstünde, canlı ve kayıttan')), e('a.ikincil', { href: '/tani', 'data-od': 'tani' }, 'Aç')),
    e('div.satir', {}, e('span', {}, 'Sağlık geçmişi', e('small', {}, 'Eğilimler, pil etiketi, fotoğraflar, arıza raporu')), e('a.ikincil', { href: '/saglik', 'data-od': 'saglik' }, 'Aç')),
    e('div.satir', {}, e('span', {}, 'Eğitim', e('small', {}, 'Bloklar, komut kartları, dersler, arıza oyunu, sınıf')), e('a.ikincil', { href: '/egitim', 'data-od': 'egitim' }, 'Aç')),
    e('div.satir', {}, e('span', {}, 'Erişim', e('small', {}, 'Anahtarla sürüş, yavaş tepki desteği, komutlar, rutinler')), e('a.ikincil', { href: '/erisim', 'data-od': 'erisim' }, 'Aç')),
    e('div.satir', {}, e('span', {}, 'Stüdyo', e('small', {}, 'Parça karşılaştırma ve kaplama deseni')), e('a.ikincil', { href: '/studyo', 'data-od': 'studyo' }, 'Aç')),
    D.oz?.hayat_defteri !== false && e('div.satir', {}, e('span', {}, 'Hayat defteri', e('small', {}, 'Toplam yol, ilkler, en iyi tur, ay kartı')), e('a.ikincil', { href: '/defter', 'data-od': 'defter' }, 'Aç')),
    D.oz?.carpma_kontrol !== false && e('div.satir', {}, e('span', {}, 'Çarpma sonrası kontrol', e('small', {}, 'Bekleyen kontrol ve önceki sonuçlar')), e('a.ikincil', { href: '/carpma', 'data-od': 'carpma' }, 'Aç'))]);
  const s = D.sinama, sn = s ? Math.ceil(s.kalan) : 0;
  if (D.oz?.surus === false && !D.isikVar && !D.servolar.length) return;            // denenecek parça yok
  bolum('sina', [D.mod, s?.ad, sn, D.sonSinama, D.isik, D.servolar], () => {
    const k = !D.mod, basla = (g) => yap(() => iste('/sina', g)), sat = (ad, alt, ...d) => e('div.satir', { style: 'flex-wrap: wrap' }, e('span', { style: 'flex-basis: 170px' }, ad, e('small', {}, alt)), e('div', { style: 'display: flex; gap: 8px; flex-wrap: wrap' }, d));
    return [e('h2', {}, 'Parça sınaması'), e('p.soluk', { role: 'status' }, s ? `${s.ad} sınanıyor, ${sn} sn.` : D.sonSinama ? `${D.sonSinama} sınaması bitti. Sonuç ölçülmez, gözünle gördüğüne bak.` : 'Sonuç ölçülmez, gözünle bakarsın. Motor hiçbir sınamada dönmez.'),
      s && dugme('Sınamayı durdur', yap(() => iste('/sina/dur', {})), 'ikincil', { 'data-od': 'sdur', style: 'margin-bottom: 12px' }),
      D.oz?.surus !== false && sat('Direksiyon', 'Küçük açıyla sağa ve sola', dugme('Başlat', basla({ ne: 'direksiyon' }), 'ikincil', { disabled: k, 'data-od': 's-dir', 'aria-label': 'Direksiyon sınamasını başlat' })),
      D.isik === 'lamba' ? sat('Işıklar', 'Takılı lambalar sırayla yanar', dugme('Başlat', basla({ ne: 'isik', bolge: 'M' }), 'ikincil', { disabled: k, 'data-od': 's-M', 'aria-label': 'Işık sınamasını başlat' }))
        : D.isik === 'yok' ? sat('Işıklar', 'Bu araçta ışık takılı değil') : D.isikVar ? sat('Işıklar', 'Sırayla kırmızı, yeşil, mavi', [['F', 'Ön'], ['M', 'Orta'], ['R', 'Arka']].map(([b, ad]) => dugme(ad, basla({ ne: 'isik', bolge: b }), 'ikincil', { disabled: k, 'data-od': 's-' + b, 'aria-label': `${ad} ışıkları sına` }))) : D.oz?.surus !== false && sat('Işıklar', 'Bölge kartları kullanılmıyor, buradan sınanamaz'),
      D.servolar.length ? D.servolar.map((v) => sat(v.ad, 'Açılır ve kapanır', dugme('Başlat', basla({ ne: 'servo', servo: v.id }), 'ikincil', { disabled: k, 'data-od': 's-' + v.id, 'aria-label': `${v.ad} sınamasını başlat` }))) : D.oz?.surus !== false && sat('Eklenti servoları', 'Takılı servo yok')];
  });
}

/* ---------- Çizim ve sekmeler ---------- */
function ciz() {
  if (!D) return;
  $('bekle').hidden = true; $('sim').hidden = !D.sim; $('serit').hidden = !D.mod; $('sorun').hidden = !D.sorun.length; $('sorun').textContent = D.sorun.join(' ');
  if (!D.mod && Object.keys(taslak).length) { taslak = {}; imza.ayar = null; }
  for (const s of ['isler', 'ayar', 'sina']) $('p-' + s).hidden = s !== sekme;
  ({ isler, ayar: ayarlar, sina: sinama })[sekme](); taslakCiz();
}
function sec(s, odak) {
  sekme = s; for (const b of document.querySelectorAll('[role=tab]')) { const on = b.id === 's-' + s; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; if (on && odak) b.focus(); }
  history.replaceState(null, '', '#' + s); ciz();
}
const SEKME = ['isler', 'ayar', 'sina'];
for (const s of SEKME) { $('s-' + s).onclick = () => sec(s); $('s-' + s).onkeydown = (ev) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (y) sec(SEKME[(SEKME.indexOf(s) + y + 3) % 3], true); }; }
if (SEKME.includes(location.hash.slice(1))) sec(location.hash.slice(1));
document.addEventListener('visibilitychange', () => { if (!document.hidden && bekle !== 'son') { clearTimeout(bekle); dongu(); } });
dongu();
