/* Zifyr sağlık geçmişi sayfası. Kurallar sunucudadır (pi/saglik_gecmisi.py ve modülleri); burası gösterir ve ister. */
const $ = (id) => document.getElementById(id);
const tr = (n, k = 1) => n.toLocaleString('tr-TR', { maximumFractionDigits: k });
const gun = (t) => (t ? new Date(t * 1000).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Tarih bilinmiyor');
const KENAR = 1280, EN_BUYUK = 1.4e6;

/* e('div.sinif', { oznitelik }, ...cocuk): metin her zaman textContent'tir, HTML yorumlanmaz */
function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.className = s.join(' ');
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n && k !== 'list') n[k] = v; else n.setAttribute(k, v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}
const dugme = (ad, tikla, sinif = 'ikincil', oz = {}) => e(`button.${sinif}`, { type: 'button', onclick: tikla, 'data-od': ad, ...oz }, ad);
const satir = (ad, alt, sag, uy) => e('div.satir', {}, e('span', {}, ad, alt && e('small', {}, alt)), typeof sag === 'string' ? e('b' + (uy ? '.uy' : ''), {}, sag) : sag);

let D = null, R = null, raporHata = null, sekme = 'egilim', son = false, bekle = null, imza = {}, istekNo = 0, sonNo = 0;
let kod = new URLSearchParams(location.search).get('pil'), adla = null, kodHata = false;
const acikPil = new Set(), eskiFoto = {}, yukleniyor = new Set();

/* ---------- Sunucu ---------- */
const HATA = 'Zifyr’e ulaşılamıyor. Araç açık mı, telefon aynı Wi-Fi’de mi? Yeniden deneniyor.';
async function getir(yol, secenek) {
  let y; try { y = await fetch('/api/saglik' + yol, { cache: 'no-store', ...secenek, headers: { 'X-Zifyr-Saat': String(Date.now() / 1000), ...secenek?.headers } }); }
  catch { kopuk(HATA); throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }
  const d = await y.json().catch(() => ({}));
  if (y.status === 401 || (y.status === 403 && d.hata === 'yetki')) { son = true; D = null; kopuk('Bu sayfa yalnız araç sahibine açık.'); $('bekle').hidden = true; for (const s of SEKME) $('p-' + s).hidden = true; throw new Error('Bu sayfa yalnız araç sahibine açık.'); }
  $('kopuk').hidden = true;
  if (!y.ok) throw new Error(d.metin || 'İşlem yapılamadı. Yeniden dene.');
  return d;
}
async function iste(yol, govde, secenek) {
  const no = ++istekNo, d = await getir(yol, secenek || (govde && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(govde) }));
  if (no > sonNo) { sonNo = no; D = d; ciz(); }                  // geç gelen eski yanıt yenisini ezmesin
  return d;
}
const yap = (f) => async (ev) => {
  const b = ev?.currentTarget; if (b?.dataset.surer) return; if (b) { b.dataset.surer = 1; b.setAttribute('aria-busy', 'true'); }
  try { await f(ev); } catch (h) { haber(h.message); } finally { if (b) { delete b.dataset.surer; b.removeAttribute('aria-busy'); } }
};
function kopuk(m) { $('kopuk').textContent = m; $('kopuk').hidden = false; }
let haberT;
function haber(m) { clearTimeout(haberT); $('haber').replaceChildren(e('div', {}, m)); haberT = setTimeout(() => $('haber').replaceChildren(), 5000); }
async function dongu() {
  if (!document.hidden && !son) { try { await iste(''); } catch { /* bildirildi */ } }
  if (!son) bekle = setTimeout(dongu, 4000);
}
function sor(baslik, yazi, ad, f) {
  $('onayBas').textContent = baslik; $('onayYazi').textContent = yazi; $('onayVar').textContent = ad;
  $('onayVar').onclick = yap(async () => { try { await f(); } finally { $('onay').close(); } }); $('onay').showModal();
}
$('onayYok').onclick = () => $('onay').close();

/* Yalnız içeriği değişen bölüm yeniden kurulur: odak ve yazılan metin korunur */
function bolum(ad, veri, kur) {
  const i = JSON.stringify(veri); if (imza[ad] === i) return; imza[ad] = i;
  const yer = $('p-' + ad), o = yer.contains(document.activeElement) ? document.activeElement : null, no = o?.dataset.od, yazi = o?.tagName === 'INPUT' && o.type === 'text' ? o.value : null;
  yer.replaceChildren(...[kur()].flat(9).filter(Boolean));
  const y = no && yer.querySelector(`[data-od="${CSS.escape(no)}"]`); if (y) { if (yazi !== null) y.value = yazi; y.focus(); }
}
const durum = (bas, ...alt) => e('div.durum', {}, e('h2.bas', {}, bas), ...alt.filter(Boolean).map((x) => (typeof x === 'string' ? e('p', {}, x) : x)));
const uyar = (m) => e('p.uy', {}, m);
const kayitSorunu = (x) => (x.yazHata || x.kayit === 'bozuk') && e('p.bildirim', { role: 'alert' }, x.yazHata ? 'Geçmiş hafıza kartına yazılamıyor. Bakım → Araç sağlığı → Hafıza sekmesine bak.' : 'Eski geçmiş okunamadı, yenisi başlatıldı.');
const kalan = (k) => (k?.durum === 'kosul' ? 'Benzer havada ve yükte yeterli sürüş yok' : `Karşılaştırma için ${k?.kalan ?? 6} sürüş daha gerekiyor`);
const bastan = (ne, parca, x) => x.surus > 0 && e('div.sira', {}, dugme(`${parca} değişti, baştan başla`, () => sor(`${parca} için baştan başlansın mı?`, `${x.surus} sürüşün ölçümü silinir, geri alınamaz. Yeni parça ilk sürüşleriyle karşılaştırılır.`, 'Baştan başla', () => iste('/bastan', { ne })), 'metin', { 'data-od': 'bas-' + ne }));

/* ---------- Eğilimler ---------- */
function sogutma() {
  const x = D.sogutma; if (!x) return satir('Soğutma', 'Kart fanları takılınca izlenir', 'Takılı değil');
  const sicak = x.kartlar.filter((k) => k.isi?.sonuc === 'sicak'), yavas = x.kartlar.filter((k) => k.fan.some((f) => f.sonuc === 'yavas'));
  const var_ = x.kartlar.some((k) => k.isi?.durum === 'var' || k.fan.some((f) => f.durum === 'var')), ilk = x.kartlar.flatMap((k) => [k.isi, ...k.fan]).filter(Boolean).sort((a, b) => (a.kalan ?? 9) - (b.kalan ?? 9))[0];
  return e('div.blok', {}, e('h2', {}, 'Soğutma'), kayitSorunu(x),
    x.uyari ? uyar(sicak.length ? 'Kartlar aynı yükte ve havada eskisinden sıcak' : 'Fan aynı güçte eskisinden yavaş dönüyor') : e('p.soluk', {}, var_ ? 'Belirgin bir değişim yok' : kalan(ilk)),
    x.uyari && e('p.not', {}, sicak.length ? 'Hava girişindeki filtreyi temizle, fanın önünün açık olduğuna bak.' : 'Fanı temizle, elinle çevir. Zor dönüyorsa ya da ses çıkarıyorsa değiştir.'),
    x.kartlar.map((k) => [k.isi?.durum === 'var' && satir(k.ad, `Havadan ${tr(k.isi.son, 0)} °C sıcak, ilk sürüşlerde ${tr(k.isi.ilk, 0)} °C`, `${k.isi.fark > 0 ? '+' : k.isi.fark < 0 ? '−' : ''}${tr(Math.abs(k.isi.fark), 0)} °C`, k.isi.sonuc === 'sicak'),
      k.fan.map((f, i) => f.durum === 'var' && satir(k.fan.length > 1 ? `${k.ad}, ${i + 1}. fan` : `${k.ad}, fan`, 'Aynı güçteki devir, ilk sürüşlere göre', `%${tr(100 * f.oran, 0)}`, f.sonuc === 'yavas'))]),
    x.hava === false && !x.kartlar.some((k) => k.isi?.durum === 'var') && e('p.soluk.not', {}, 'Hava sıcaklığı sensörü takılı değil: ısınma karşılaştırılamaz, yalnız fan devri izlenir.'),
    bastan('sogutma', 'Fan ya da filtre', x));
}
const SERVO = { sabit: ['Belirgin bir değişim yok'], artti: ['Direksiyon eskisinden zor dönüyor', 'Rotları ve mafsalları temizle, elinle sağa sola çevir. Sıkışan yeri yağla ya da değiştir.'], cok: ['Direksiyon çok zorlanıyor', 'Sürmeden önce rotlara, mafsallara ve servo dişlisine bak.'], takilma: ['Direksiyon dönerken takılıyor', 'Servo dişlisinde aşınmış ya da kırık diş olabilir. Dişliyi söküp bak.'] };
function servo() {
  const x = D.servo; if (!x) return null;
  if (!x.takili) return e('div.blok', {}, e('h2', {}, 'Direksiyon servosu'), satir('Akım sensörü', 'Servonun çektiği akım bu araçta ölçülmüyor. Sensör takılınca izleme burada başlar.', 'Takılı değil'));
  const s = x.sonuc && SERVO[x.sonuc], a = x.don;
  return e('div.blok', {}, e('h2', {}, 'Direksiyon servosu'), kayitSorunu(x), s ? (x.uyari ? uyar(s[0]) : e('p.soluk', {}, s[0])) : e('p.soluk', {}, kalan(a)), s?.[1] && e('p.not', {}, s[1]),
    a.durum === 'var' && [satir('Dönerken çektiği akım', `İlk sürüşlerde ${tr(a.ilk, 2)} A`, `${tr(a.son, 2)} A`, x.sonuc === 'artti' || x.sonuc === 'cok'), satir('En yüksek çekiş', 'Ortalamanın kaç katı', `${tr(x.tepe.son, 1)} kat`, x.sonuc === 'takilma')],
    !x.olculuyor && e('p.soluk.not', {}, 'Şu an ölçüm gelmiyor. Araç kapalı olabilir ya da sensörün kablosu çıkmıştır.'), bastan('servo', 'Servo', x));
}
function lastik() {
  const x = D.lastik; if (!x) return satir('Lastik çapı', 'GPS ve teker hızı sensörü takılınca izlenir', 'Takılı değil');
  const m = { sabit: 'Belirgin bir değişim yok', azaldi: 'Lastikler aşınıyor', degistir: 'Lastikler çok aşındı, değiştir' }[x.sonuc];
  return e('div.blok', {}, e('h2', {}, 'Lastik çapı'), kayitSorunu(x), x.uyari ? uyar(m) : e('p.soluk', {}, m || kalan(x.kiyas)),
    x.yuzde != null && satir('Çaptaki küçülme', 'İlk sürüşlere göre', x.yuzde > 0 ? `%${tr(x.yuzde)}` : 'Yok', x.uyari),
    x.cap != null && satir('Yuvarlanma çapı', `GPS’e göre. Araç ayarında ${tr(x.ayar)} mm yazıyor.`, `${tr(x.cap)} mm`),
    x.ayarKaymis && e('p.not', {}, `Hız ve yol ölçümü kaymış olabilir. Bakım → Ayarlar’da teker çevresini ${x.cevre} mm yap.`),
    satir('Bu sürüşte ölçülen yol', 'Açık havada, düz ve sabit hızla giderken ölçülür', `${x.simdi.m} / ${x.simdi.gerek} m`), bastan('lastik', 'Lastik', x));
}
function egilim() {
  const n = [D.sogutma, D.servo, D.lastik].filter((x) => x?.uyari).length;
  bolum('egilim', [D.sogutma, D.servo, D.lastik], () => [durum(n ? `${n} şeye bak` : 'Uyarı gerektiren değişim yok', 'Son üç sürüş, benzer koşuldaki ilk üç sürüşle karşılaştırılır. Parçanın sağlam olduğunu göstermez, yalnız değişimi yakalar.'), sogutma(), servo(), lastik()]);
}

/* ---------- Piller ---------- */
const pilAd = (p) => (p.ad ? `Pil ${p.no}, ${p.ad}` : `Pil ${p.no}`);
const PILDURUM = { cok: ['Değiştirme zamanı', true], artiyor: ['Yaşlanıyor', true], sabit: ['Değişmemiş', false] };
async function kodBul(ham) {
  const k = ham.toUpperCase().replace(/[^A-Z0-9]/g, ''), p = D.piller.liste.find((x) => x.kod === k);
  kodHata = !p; if (p) { kod = k; } ciz(); if (!p) $('p-pil').querySelector('[data-od=kod]')?.focus();
}
function kodSil() { kod = null; kodHata = false; history.replaceState(null, '', '/saglik#pil'); ciz(); }
/* Araç çoğu zaman http'dir; navigator.clipboard orada yoktur. Pencere açıkken kopyalanan alan onun içinde olmalı */
async function kopyala(m) {
  try { await navigator.clipboard.writeText(m); return true; } catch { /* eski yol */ }
  const a = e('textarea', { value: m, readOnly: true, style: 'position:fixed;opacity:0' }); $('etiket').append(a); a.select();
  try { return document.execCommand('copy'); } finally { a.remove(); $('etiketKopya').focus(); }
}
function etiket(p) {
  $('etiketAd').textContent = pilAd(p); $('etiketKare').src = `/api/saglik/etiket/${p.no}.svg`; $('etiketKare').alt = `Pil ${p.no} kare kodu`; $('etiketKod').textContent = p.kod.replace(/(.{4})/, '$1 ');
  const adres = `${location.origin}/saglik?pil=${p.kod}#pil`;
  $('etiketKopya').onclick = yap(async () => { if (await kopyala(adres)) haber('Adres kopyalandı'); else throw new Error(`Kopyalanamadı. Adresi elle yaz: ${adres}`); });
  $('etiket').showModal();
}
$('etiketYok').onclick = () => $('etiket').close(); $('etiketYaz').onclick = () => print();
function pil() {
  const P = D.piller;
  bolum('pil', [P, kod, adla, kodHata, [...acikPil]], () => {
    if (!P) return durum('Bu araçta pil ölçülmüyor', 'Pil ölçümü takılınca her pilin geçmişi burada tutulur.');
    const okunan = kod && P.liste.find((p) => p.kod === kod.toUpperCase()), takili = P.liste.find((p) => p.takili);
    const kart = (p) => {
      const d = PILDURUM[p.egilim.durum], taktim = !p.takili && dugme('Bu pili taktım', yap(async () => { await iste('/pil', { is: 'takildi', kod: p.kod }); haber(`${pilAd(p)} takılı`); }), 'ikincil', { 'data-od': 'tak-' + p.no });
      return e('details', { open: acikPil.has(p.no), ontoggle: (ev) => { if (ev.target.open) acikPil.add(p.no); else acikPil.delete(p.no); } },
        e('summary', { 'data-od': 'pil-' + p.no }, e('span', {}, e('span', {}, pilAd(p)), e('small', {}, p.takili ? 'Şu an takılı' : p.son ? `Son sürüş ${gun(p.son)}` : 'Henüz sürüş yok')), e('b' + (d?.[1] ? '.uy' : ''), {}, d ? d[0] : `${tr(p.dongu)} döngü`)),
        e('div.ic', {}, satir('Döngü', 'Pilden çekilenin kapasiteye oranı', tr(p.dongu)), satir('En düşük hücre gerilimi', '3,3 V altı pili yaşlandırır', p.dusuk == null ? 'Ölçülmedi' : `${tr(p.dusuk, 2)} V`, p.dusuk != null && p.dusuk < 3.3),
          satir('En yüksek sıcaklık', null, p.sicak == null ? 'Ölçülmüyor' : `${tr(p.sicak, 0)} °C`, p.sicak > 55), satir('İç direnç', 'Kablo ve fiş dahil', p.direnc == null ? 'Yeterli ölçüm yok' : `${tr(p.direnc, 0)} mΩ`), satir('Kapasite', 'Üstünde yazana göre', p.kapasite == null ? 'Yeterli ölçüm yok' : `%${p.kapasite}`),
          adla === p.no ? e('form.alan', { onsubmit: (ev) => { ev.preventDefault(); const ad = ev.target.querySelector('input').value; yap(async () => { await iste('/pil', { is: 'ad', no: p.no, ad }); adla = null; ciz(); })(); } },
            e('label', {}, 'Pilin adı', e('input', { type: 'text', value: p.ad, maxLength: 24, autocomplete: 'off', 'data-od': 'ad' })), dugme('Vazgeç', () => { adla = null; ciz(); }), e('button.ikincil', { type: 'submit', 'data-od': 'adyaz' }, 'Adı kaydet')) : null,
          e('div.sira', {}, taktim, dugme('Etiketi göster', () => etiket(p), 'ikincil', { 'data-od': 'etiket-' + p.no }), adla !== p.no && dugme(p.ad ? 'Adını değiştir' : 'Ad ver', () => { adla = p.no; ciz(); $('p-pil').querySelector('[data-od=ad]')?.focus(); }, 'metin', { 'data-od': 'adla-' + p.no }),
            P.liste.length > 1 && dugme('Pili sil', () => sor(`${pilAd(p)} silinsin mi?`, 'Bu pilin bütün geçmişi silinir, geri alınamaz. Etiketi de geçersiz olur.', 'Pili sil', () => iste('/pil', { is: 'sil', no: p.no })), 'metin', { 'data-od': 'sil-' + p.no }))));
    };
    return [P.yazHata && e('p.bildirim', { role: 'alert' }, 'Pil geçmişi hafıza kartına yazılamıyor. Bakım → Araç sağlığı → Hafıza sekmesine bak.'), P.bozuk && e('p.bildirim', { role: 'alert' }, 'Pil geçmişi okunamadı, yenisi başlatıldı.'),
      okunan ? (okunan.takili ? durum(`${pilAd(okunan)} takılı`, 'Okuttuğun etiket bu pilin. Kullanım bu pile yazılıyor.', e('div.sira', {}, dugme('Bütün pilleri göster', kodSil))) : durum(`${pilAd(okunan)} takıldı mı?`, `Araç şimdi ${pilAd(takili)} takılı sanıyor. Onaylayınca kullanım ${pilAd(okunan)} geçmişine yazılır.`,
        e('div.sira', {}, dugme('Evet, bu pili taktım', yap(async () => { const y = okunan; await iste('/pil', { is: 'takildi', kod: y.kod }); acikPil.add(y.no); kodSil(); haber(`${pilAd(y)} takılı`); }), 'ana', { 'data-od': 'evet' }), dugme('Hayır, yalnız bakıyorum', () => { acikPil.add(okunan.no); kodSil(); }))))
        : kod ? durum('Bu etiket tanınmıyor', 'Pil listeden silinmiş ya da etiket başka bir araca ait olabilir.', e('div.sira', {}, dugme('Bütün pilleri göster', kodSil)))
          : durum(`${pilAd(takili)} takılı`, P.liste.length > 1 && !P.onayli ? uyar('Araç açıldığından beri pil seçilmedi. Başka pil taktıysan aşağıdan seç, yoksa kullanım yanlış pile yazılır.') : 'Araç hangi pilin takılı olduğunu bilemez. Pil değiştirince etiketini okut ya da aşağıdan seç.'),
      e('div.blok', {}, P.liste.map(kart), e('div.sira', {}, P.liste.length < P.enCok && dugme('Yeni pil taktım', yap(async () => { const d = await iste('/pil', { is: 'yeni' }), p = d.piller.liste.find((x) => x.takili); acikPil.add(p.no); ciz(); haber(`${pilAd(p)} takılı`); })))),
      e('form.alan', { onsubmit: (ev) => { ev.preventDefault(); kodBul(ev.target.querySelector('input').value); } }, e('label', {}, 'Etiketteki kod', e('input', { type: 'text', autocomplete: 'off', autocapitalize: 'characters', spellcheck: false, maxLength: 12, 'aria-invalid': kodHata ? 'true' : null, 'aria-describedby': kodHata ? 'kodHata' : null, 'data-od': 'kod' })), e('button.ikincil', { type: 'submit', 'data-od': 'bul' }, 'Pili bul')),
      kodHata && e('p.uy.not', { id: 'kodHata', role: 'alert' }, 'Bu kodla pil bulunamadı. Etiketteki 8 harf ve rakamı yaz.'),
      e('p.soluk.not', {}, 'Kayıtlar şişmeyi ve darbeyi göremez. Şişmiş ya da ezilmiş pili kullanma.')];
  });
}

/* ---------- Fotoğraflar ---------- */
const ACI = { on_lastik: 'Tekerin tam karşısından, 20 cm uzaktan', arka_lastik: 'Tekerin tam karşısından, 20 cm uzaktan', disli: 'Dişli kapağını aç, dişlerin üstünden', amortisor: 'Yandan, yay baştan sona görünsün' };
/* Küçültme hem yükü azaltır hem konum ve cihaz bilgisini telefonda bırakır; araç ayrıca siler */
async function kucult(dosya) {
  let b; try { b = await createImageBitmap(dosya); } catch { throw new Error('Fotoğraf açılamadı. JPEG ya da PNG seç.'); }
  for (let k = Math.min(1, KENAR / Math.max(b.width, b.height)), q = 0.85; q > 0.3; q -= 0.2) {
    const t = document.createElement('canvas'); t.width = Math.max(1, Math.round(b.width * k)); t.height = Math.max(1, Math.round(b.height * k));
    t.getContext('2d').drawImage(b, 0, 0, t.width, t.height);
    const v = await new Promise((r) => t.toBlob(r, 'image/jpeg', q)); if (v && v.size <= EN_BUYUK) { b.close(); return v; }
  }
  throw new Error('Fotoğraf çok büyük. Yeniden çek.');
}
async function fotoSec(parca, girdi) {
  const f = girdi.files[0]; girdi.value = ''; if (!f || yukleniyor.has(parca)) return;
  yukleniyor.add(parca); ciz();
  try { await iste('/foto/' + parca, null, { method: 'POST', headers: { 'Content-Type': 'image/jpeg' }, body: await kucult(f) }); haber('Fotoğraf kaydedildi'); } catch (h) { haber(h.message); } finally { yukleniyor.delete(parca); ciz(); }
}
function foto() {
  bolum('foto', [D.foto, eskiFoto, [...yukleniyor]], () => {
    const gelen = D.foto.filter((p) => p.geldi || !p.fotolar.length), ilk = gelen[0]?.id;
    const resim = (p, f, ad) => e('figure', {}, e('a', { href: `/api/saglik/foto/${f.no}.jpg` }, e('img', { src: `/api/saglik/foto/${f.no}.jpg`, alt: `${p.ad}, ${gun(f.saat)}`, loading: 'lazy' })), e('figcaption', {}, e('b', {}, ad), gun(f.saat)));
    return [durum(gelen.length ? 'Ayda bir aynı açıdan çek' : 'Bu ayın fotoğrafları tamam', 'Eskisiyle yan yana koyunca diş derinliği, kırık diş ve yağ kaçağı daha kolay görünür. Karşılaştırmayı sen yaparsın, araç yorumlamaz. Fotoğraflar araçta kalır.'),
      D.foto.map((p) => {
        const n = p.fotolar.length, y = p.fotolar[n - 1], es = p.fotolar.find((f) => f.no === eskiFoto[p.id] && f !== y) || p.fotolar[0], suruyor = yukleniyor.has(p.id);
        return e('div.blok', {}, e('div.satir', {}, e('span', {}, e('b', {}, p.ad), e('small', {}, n && !p.geldi ? ACI[p.id] : n ? `Son fotoğraf ${gun(y.saat)}. ${ACI[p.id]}` : ACI[p.id])),
          e(`label.${p.id === ilk ? 'ana' : 'ikincil'}.cek`, { 'aria-busy': suruyor ? 'true' : null }, suruyor ? 'Fotoğraf kaydediliyor' : 'Fotoğraf çek', e('input', { type: 'file', accept: 'image/*', capture: 'environment', disabled: suruyor, 'aria-label': `${p.ad} fotoğrafı çek`, 'data-od': 'cek-' + p.id, onchange: (ev) => fotoSec(p.id, ev.target) }))),
        n === 1 && e('div.karsi.tek', {}, resim(p, y, 'İlk fotoğraf')), n > 1 && e('div.karsi', {}, resim(p, es, 'Eski'), resim(p, y, 'Son')),
        n > 2 && e('label.eski', {}, 'Eski fotoğraf', e('select', { 'data-od': 'eski-' + p.id, onchange: (ev) => { eskiFoto[p.id] = Number(ev.target.value); ciz(); } }, p.fotolar.slice(0, -1).map((f) => e('option', { value: f.no, selected: f === es }, gun(f.saat))))),
        n > 0 && e('div.sira', {}, dugme('Son fotoğrafı sil', () => sor(`${p.ad} fotoğrafı silinsin mi?`, `${gun(y.saat)} tarihli fotoğraf silinir, geri alınamaz.`, 'Fotoğrafı sil', () => iste('/foto-sil', { no: y.no })), 'metin', { 'data-od': 'fsil-' + p.id })));
      })];
  });
}

/* ---------- Arıza raporu ---------- */
async function raporOku() { raporHata = null; try { R = await getir('/rapor'); } catch (h) { raporHata = h.message; } ciz(); }
function rapor() {
  bolum('rapor', [R, raporHata], () => {
    if (raporHata) return durum('Rapor hazırlanamadı', raporHata, e('div.sira', {}, dugme('Yeniden dene', yap(raporOku), 'ana')));
    if (!R) return e('div.iskelet', { role: 'status', 'aria-label': 'Rapor hazırlanıyor' }, e('i'), e('i'), e('i'));
    const kodlar = (l) => l.map((k) => satir(k.ne, k.kart, k.kod)), o = R.olay;
    return [durum('Yardım isterken bu dosyayı gönder', 'Konum, görüntü, ağ adı, isimler ve tarih dosyaya girmez. Araç hiçbir yere göndermez; dosya telefonuna iner, kiminle paylaşacağını sen seçersin.',
        e('div.sira', {}, e('a.ana', { href: '/api/saglik/rapor.zip', download: 'zifyr-ariza-raporu.zip', 'data-od': 'indir' }, 'Raporu indir'), dugme('Yenile', yap(raporOku)))),
      e('div.blok', {}, e('h2', {}, 'Dosyanın içindekiler'), satir('Yazılım', null, R.yazilim || 'Bilinmiyor'), R.kartlar.map((k) => satir(k.kart, null, k.surum || 'Yanıt vermiyor', !k.surum)),
        satir('Son olay', o ? `Olaydan 30 saniye öncesi ve sonrası, ${o.sutun} sütun, ${o.satir} satır` : null, o ? o.tur : 'Kayıtlı olay yok'), R.egilim.map((x) => satir(x.ne, null, x.durum)),
        R.takiliDegil.length > 0 && satir('Takılı olmayan parçalar', null, String(R.takiliDegil.length))),
      e('div.blok', {}, e('h2', {}, 'Şu anki arıza kodları'), R.kodlar.length ? kodlar(R.kodlar) : e('p.soluk', {}, 'Etkin arıza kodu yok.')),
      R.gecmis.length > 0 && e('div.blok', {}, e('h2', {}, 'Geçmiş arıza kodları'), kodlar(R.gecmis))];
  });
}

const CIZ = { egilim, pil, foto, rapor }, SEKME = Object.keys(CIZ);
function ciz() {
  if (!D) return;
  $('bekle').hidden = true; $('sim').hidden = !D.sim;
  for (const s of SEKME) $('p-' + s).hidden = s !== sekme;
  CIZ[sekme]();
}
function sec(s, odak) {
  sekme = s; for (const b of document.querySelectorAll('[role=tab]')) { const on = b.id === 's-' + s; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; if (on) { b.scrollIntoView({ block: 'nearest', inline: 'nearest' }); if (odak) b.focus(); } }
  history.replaceState(null, '', location.search + '#' + s); if (s === 'rapor' && !R) raporOku(); ciz();
}
for (const s of SEKME) { $('s-' + s).onclick = () => sec(s); $('s-' + s).onkeydown = (ev) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (y) sec(SEKME[(SEKME.indexOf(s) + y + SEKME.length) % SEKME.length], true); }; }
sec(kod ? 'pil' : SEKME.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'egilim');
document.addEventListener('visibilitychange', () => { if (!document.hidden && !son) { clearTimeout(bekle); dongu(); } });
dongu();
