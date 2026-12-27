/* Zifyr araç sağlığı sayfası. Kurallar sunucudadır (pi/arac_sagligi.py ve modülleri); burası gösterir ve ister. */
const $ = (id) => document.getElementById(id);
const tr = (n, k = 1) => n.toLocaleString('tr-TR', { maximumFractionDigits: k });
const gun = (t) => (t ? new Date(t * 1000).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Tarih bilinmiyor');
const an = (t) => (t ? `${new Date(t * 1000).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' })}, ${new Date(t * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })}` : 'Tarih bilinmiyor');
const cm = (m) => `${m > 0 ? '+' : m < 0 ? '−' : ''}${tr(Math.abs(m) * 100)} cm`;
const PARK_AD = { F1: 'Ön sol dış', F2: 'Ön sol', F3: 'Ön sağ', F4: 'Ön sağ dış', SFL: 'Sol yan, ön', SRL: 'Sol yan, arka', SRR: 'Sağ yan, arka', SFR: 'Sağ yan, ön', R1: 'Arka sol dış', R2: 'Arka sol', R3: 'Arka sağ', R4: 'Arka sağ dış' };
const SENSOR = { iyi: ['Doğru ölçüyor'], sapiyor: ['Sapıyor'], oynak: ['Ölçümü oynak', 'Kirli ya da gevşek olabilir. Sil, yuvasına bastır ve yeniden dene.'], bos: ['Duvarı görmüyor', 'Üstü kapalı ya da kirli olabilir. Sil ve yeniden dene.'],
  yakin: ['Çok yakın görüyor', 'Üstünde çamur ya da bant olabilir. Sil ve yeniden dene.'], yok: ['Yanıt vermiyor', 'Kablosunu ve fişini kontrol et.'], kit: ['Kit paneli önünde', 'Bu kit takılıyken ölçemez.'] };
const OLAY = { eslesti: 'Yeni telefon eşleşti', yanlis_kod: 'Geçersiz eşleştirme denemesi', davet: 'Misafir daveti hazırlandı', yanlis_davet: 'Geçersiz davet denendi', misafir: 'Davetle bağlandı', misafir_bitti: 'Misafir sürüşü bitirildi', telefon_cikti: 'Telefon çıkarıldı', surdu: 'Sürüş', stop: 'STOP', start: 'START', ayar: 'Ayar değiştirildi', guncelleme: 'Yazılım güncellendi', yanlis_pin: 'Yanlış PIN denemesi', pin: 'Çocuk modu PIN’i değişti', cocuk: 'Çocuk modu açıldı', silindi: 'Günlük silindi' };
const KOTU = new Set(['yanlis_kod', 'yanlis_davet', 'yanlis_pin']);
const DENET = { wifi: 'Wi-Fi parolası', https: 'Şifreli bağlantı', ssh: 'Uzaktan giriş (SSH)', sistem: 'Sistem güncellemesi', kart: 'Kart yazılımı', dosya: 'Gizli dosyalar' };
const DUZEY = { kotu: 'Düzelt', bilinmiyor: 'Bilinmiyor', iyi: 'İyi' };

/* e('div.sinif', { oznitelik }, ...cocuk): metin her zaman textContent'tir, HTML yorumlanmaz */
function e(ad, oz = {}, ...cocuk) {
  const [t, ...s] = ad.split('.'), n = document.createElement(t); if (s.length) n.className = s.join(' ');
  for (const [k, v] of Object.entries(oz)) { if (v == null || v === false) continue; if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (k in n && k !== 'list') n[k] = v; else n.setAttribute(k, v); }
  n.append(...cocuk.flat(9).filter((x) => x != null && x !== false)); return n;
}
const dugme = (ad, tikla, sinif = 'ikincil', oz = {}) => e(`button.${sinif}`, { type: 'button', onclick: tikla, 'data-od': ad, ...oz }, ad);
const satir = (ad, alt, sag, uy) => e('div.satir', {}, e('span', {}, ad, alt && e('small', {}, alt)), typeof sag === 'string' ? e('b' + (uy ? '.uy' : ''), {}, sag) : sag);

let D = null, sekme = 'park', bekle = null, son = false, imza = {}, istekNo = 0, sonNo = 0, zemin = null, onayli = false;

/* ---------- Sunucu ---------- */
async function iste(yol, govde) {
  const no = ++istekNo;
  let y; try { y = await fetch('/api/teshis' + yol, { method: govde ? 'POST' : 'GET', cache: 'no-store', headers: { 'X-Zifyr-Saat': String(Date.now() / 1000), ...(govde ? { 'Content-Type': 'application/json' } : {}) }, body: govde ? JSON.stringify(govde) : undefined, signal: AbortSignal.timeout(yol === '/denetle' ? 30000 : 6000) }); }
  catch { kopuk('Zifyr’e ulaşılamıyor. Araç açık mı, telefon aynı Wi-Fi’de mi? Yeniden deneniyor.'); throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }
  const d = await y.json().catch(() => ({}));
  if (y.status === 401 || (y.status === 403 && d.hata === 'yetki')) { son = true; D = null; kopuk('Bu sayfa yalnız araç sahibine açık.'); $('bekle').hidden = true; for (const s of SEKME) $('p-' + s).hidden = true; throw new Error('Bu sayfa yalnız araç sahibine açık.'); }
  $('kopuk').hidden = true;
  if (!y.ok) throw new Error(d.metin || 'İşlem yapılamadı. Yeniden dene.');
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
  if (!son) bekle = setTimeout(dongu, D?.park?.durum === 'olcuyor' ? 400 : D?.yuvarlanma?.durum === 'hazir' ? 700 : 2500);
}
function sor(baslik, yazi, ad, f) {
  $('onayBas').textContent = baslik; $('onayYazi').textContent = yazi; $('onayVar').textContent = ad;
  $('onayVar').onclick = yap(async () => { try { await f(); } finally { $('onay').close(); } }); $('onay').showModal();
}
$('onayYok').onclick = () => $('onay').close();

/* Yalnız içeriği değişen bölüm yeniden kurulur: odak korunur */
function bolum(ad, veri, kur) {
  const i = JSON.stringify(veri); if (imza[ad] === i) return; imza[ad] = i;
  const yer = $('p-' + ad), no = yer.contains(document.activeElement) ? document.activeElement.dataset.od : null;
  yer.replaceChildren(...[kur()].flat(9).filter(Boolean));
  if (no) yer.querySelector(`[data-od="${CSS.escape(no)}"]`)?.focus();
}
const durum = (bas, ...alt) => e('div.durum', {}, e('h2.bas', {}, bas), ...alt.filter(Boolean).map((x) => (typeof x === 'string' ? e('p', {}, x) : x)));
const yazHata = (x) => x.hata && e('p.bildirim', { role: 'alert' }, 'Sonuç hafıza kartına yazılamadı. Hafıza sekmesine bak.');

/* ---------- Park sensörleri ---------- */
function park() {
  const p = D.park;
  bolum('park', [p, D.sim], () => {
    if (!p) return durum('Bu araçta park sensörü yok', 'Sensör takılıp araç kurulumunda işaretlenince sınama burada açılır.');
    const olcuyor = p.durum === 'olcuyor', yan = p.yonler.find((y) => y.id === p.yon), ilk = p.yonler.find((y) => !y.sonuc) || p.yonler[0];
    const sonuc = (y) => {
      const s = y.sonuc, kotu = s ? s.liste.filter((x) => x.durum !== 'iyi') : [];
      return e(s ? 'div.blok' : 'div', {}, satir(`${y.ad} sensörler`, s ? an(s.saat) : 'Henüz sınanmadı', dugme('Sına', yap(() => iste('/park', { yon: y.id })), y === ilk && !p.engel ? 'ana' : 'ikincil', { disabled: olcuyor || !!p.engel, 'data-od': 'sina-' + y.id, 'aria-label': `${y.ad} sensörleri sına` })),
        s && s.liste.map((x) => satir(PARK_AD[x.id] || x.id, x.durum === 'sapiyor' ? `Öbürlerinden ${tr(Math.abs(x.fark - s.ortak) * 100)} cm ${x.fark > s.ortak ? 'uzak' : 'yakın'} görüyor. ${x.duzelt == null ? 'Fark ayarla düzeltilecek gibi değil. Sil, yuvasına bastır; sürerse değiştir.' : `Silince düzelmezse Bakım, Ayarlar sayfasında düzeltmesini ${cm(x.duzelt)} yap.`}` : SENSOR[x.durum][1], SENSOR[x.durum][0], x.durum !== 'iyi')),
        s && Math.abs(s.ortak) >= 0.03 && !kotu.length && e('p.soluk.not', {}, `Hepsi birlikte ${cm(s.ortak)} kaymış. Araç duvara tam 50 cm durmamış olabilir.`));
    };
    return [durum(olcuyor ? `${yan.ad} sensörler ölçülüyor` : 'Sensörleri duvara karşı sına', olcuyor ? 'Araca ve duvara dokunma, üç saniye sürer.' : `Aracı düz bir duvara 50 cm kala, tam karşıya bakacak şekilde bırak. Mesafeyi sınayacağın yanın gövde ucundan ölç. Yan sensörler için aracı elinle çevir.`,
      olcuyor && e('div.ilerle', { role: 'progressbar', 'aria-label': 'Ölçüm', 'aria-valuemin': 0, 'aria-valuemax': 100, 'aria-valuenow': Math.round(p.ilerleme * 100) }, e('i', { style: `transform: scaleX(${p.ilerleme})` })),
      !olcuyor && p.engel && e('p.uy', { role: 'status' }, p.engel), !olcuyor && p.engel?.includes('STOP') && e('div.sira', {}, dugme('STOP', yap(async () => { await fetch('/api/dur', { method: 'POST' }).catch(() => { throw new Error('Zifyr’e ulaşılamadı. Bağlantı gelince yeniden dene.'); }); await iste(''); }), 'ana')), !olcuyor && p.durum === 'gecersiz' && p.neden !== p.engel && e('p.uy', { role: 'alert' }, p.neden), D.sim && 'Benzetimde duvar sanaldır, gerçek sensörü ölçmez.'), yazHata(p), p.yonler.map(sonuc)];
  });
}

/* ---------- Yuvarlanma ---------- */
const KIYAS = { sabit: 'Sürtünme değişmemiş', artti: 'Sürtünme artmış', cok: 'Sürtünme çok artmış', azaldi: 'Sürtünme azalmış', yok: 'İlk ölçüm kaydedildi', tarihsiz: 'Ölçüm kaydedildi, tarihi bilinmiyor', guvenilmez: 'Sonuç güvenilir değil' };
function kiyasYazi(s) {
  const k = s.kiyas;
  if (k.durum === 'guvenilmez') return s.tek_yon ? 'Sürüşlerin hepsi aynı yöndeydi. Her sürüşten sonra dönüp ters yöne sür.' : s.egim > 1.5 ? `Zemin yaklaşık ${tr(s.egim)}° eğimli. Daha düz bir yerde yeniden dene.` : 'Sürüşler birbirini tutmadı. Direksiyonu düz tutup yeniden dene.';
  if (k.durum === 'yok') return 'Bir ay sonra aynı yerde ve benzer pil doluluğunda yeniden ölçünce fark burada yazar.';
  if (k.durum === 'tarihsiz') return 'Araç saatini bilmediği için eski ölçümle karşılaştırılmadı.';
  const f = `${k.gun} gün önce ${tr(k.yol, 2)} m gidiyordu.`;
  return f + { sabit: '', azaldi: ' Zemin ya da lastik değişmiş olabilir.', artti: ' Tekerleri elinle çevir: zor dönen ya da ses çıkaranın rulmanını temizle.', cok: ' Araç sürmeden önce frenin sürtmediğine, rulmanlara ve dişli boşluğuna bak.' }[k.durum];
}
function yuv() {
  const y = D.yuvarlanma;
  bolum('yuv', [y, zemin, onayli], () => {
    if (!y) return durum('Bu araçta yuvarlanma ölçülemiyor', 'Teker hızı sensörü takılınca sınama burada açılır.');
    if (y.durum === 'hazir') return [durum(`${y.n} / ${y.gerek} sürüş ölçüldü`, y.n % 2 ? 'Dön ve ters yöne sür. 4 km/sa hızı geç, gazı bırak, araç kendiliğinden durana kadar bekle.' : '4 km/sa hızı geç, gazı bırak, araç kendiliğinden durana kadar bekle. Direksiyonu düz tut.',
      e('div.ilerle', { role: 'progressbar', 'aria-label': 'Sürüşler', 'aria-valuemin': 0, 'aria-valuemax': y.gerek, 'aria-valuenow': y.n }, e('i', { style: `transform: scaleX(${y.n / y.gerek})` }))),
      e('div.sira', {}, e('a.ana', { href: '/', 'data-od': 'sur' }, 'Sürüş ekranına geç'), dugme('Sınamayı iptal et', yap(() => iste('/yuvarlanma', { is: 'iptal' }))))];
    const s = y.sonuc, eksik = y.kosul.filter((k) => !k.tamam);
    return [s && durum(`${tr(s.yol, 2)} m yuvarlandı`, e('p' + (['artti', 'cok', 'guvenilmez'].includes(s.kiyas.durum) ? '.uy' : ''), {}, KIYAS[s.kiyas.durum] + (['artti', 'cok'].includes(s.kiyas.durum) ? ` (%${s.kiyas.fark})` : '')), kiyasYazi(s)),
      y.durum === 'gecersiz' && e('p.bildirim', { role: 'alert' }, `Sınama yarıda kaldı: ${y.neden}`), yazHata(y),
      e('div.blok', {}, e('h2', {}, s ? 'Yeniden ölç' : 'Araç gaz bırakılınca ne kadar gidiyor?'), e('p.soluk', {}, 'Aracı sen sürersin, araç yalnız ölçer. Düz ve boş yerde iki yöne ikişer kez hızlanıp gazı bırakırsın. Yol ay ay kısalıyorsa bir yer sürtüyordur.'),
        e('fieldset.secim', {}, e('legend', {}, 'Zemin'), Object.entries(y.zeminler).map(([k, ad]) => e('label', {}, e('input', { type: 'radio', name: 'zemin', checked: zemin === k, 'data-od': 'z-' + k, onchange: () => { zemin = k; yuv(); } }), ad))),
        e('label.onaykutu', {}, e('input', { type: 'checkbox', checked: onayli, 'data-od': 'onayli', onchange: (ev) => { onayli = ev.target.checked; yuv(); } }), 'Önümde en az 6 metre boş yer var'),
        eksik.map((k) => satir(k.ad, null, k.yazi, true)),
        e('div.sira', {}, dugme('Sınamayı başlat', yap(async () => { await iste('/yuvarlanma', { is: 'basla', zemin, onay: onayli }); onayli = false; }), 'ana', { disabled: !zemin || !onayli || !!eksik.length })),
        (!zemin || !onayli) && !eksik.length && e('p.soluk.not', {}, 'Başlamak için zemini seç ve boş alanı onayla.')),
      e('div.blok', {}, e('h2', {}, 'Önceki ölçümler'), y.gecmis.length ? [y.gecmis.map((g) => satir(`${tr(g.yol, 2)} m`, `${y.zeminler[g.zemin]}, ${gun(g.saat)}`, g.guvenilir ? '' : 'Güvenilmez')),
        dugme('Hepsini sil', () => sor('Yuvarlanma ölçümleri silinsin mi?', `${y.gecmis.length} ölçüm silinir, geri alınamaz.`, 'Ölçümleri sil', () => iste('/yuvarlanma', { is: 'sil' })), 'metin')] : e('p.soluk', {}, 'Henüz ölçüm yok.'))];
  });
}

/* ---------- Kayıt sağlığı ---------- */
const NEDEN = { salt: ['Kart yalnız okunuyor', 'Sistem kartı korumaya almış: yeni kayıt ve ayar saklanmaz.'], fs: ['Kartta dosya hatası var', 'Kart bozuluyor olabilir.'], yazma: ['Kayıt yazılamadı', 'Kart yazmayı reddetti.'],
  dolu: ['Kart dolu', 'Yeni sürüş kaydı tutulmuyor. Eski video ve sürüş kayıtlarını sil.'], az: ['Yer azalıyor', 'Eski video ve sürüş kayıtlarını sil.'], gerilim: ['Bilgisayarın beslemesi düşük', 'Kartı en çok bozan şey budur. Pil doluluğuna, 5 V kablosuna ve fişine bak.'] };
const gb = (mb) => `${tr(mb / 1000)} GB`;
function kayit() {
  const k = D.kayit;
  bolum('kayit', k, () => {
    if (!k.hazir) return durum('Hafıza kartına bakılıyor', 'Birkaç saniye sürer.');
    return [durum(k.duzey === 'yedek' ? 'Şimdi yedek al, kartı değiştir' : k.duzey === 'izle' ? 'Kart çalışıyor, bakman gereken bir şey var' : 'Hafıza kartı iyi görünüyor',
      k.duzey === 'yedek' ? 'Yedeği telefonuna indir. Yeni karta kurulum yapınca aynı dosyadan geri yüklersin.' : k.duzey === 'iyi' ? 'Kart kalan ömrünü bildirmez; burada yalnız bozulma belirtileri görünür.' : null,
      e('div.sira', {}, e(k.duzey === 'iyi' ? 'a.ikincil' : 'a.ana', { href: '/api/bakim/yedek.json', download: '', 'data-od': 'yedek' }, 'Ayar yedeğini indir'), dugme('Yedeği aldım', yap(async () => { await iste('/yedek', {}); haber('Yedek tarihi yazıldı, sayaçlar sıfırlandı'); })))),
      k.neden.map((n) => satir(NEDEN[n][0], NEDEN[n][1] + (n === 'yazma' && k.yazmaYer ? ` Son hata: ${k.yazmaYer}, ${an(k.yazmaSon)}.` : ''), 'Bak', true)),
      e('div.blok', {}, satir('Boş yer', null, k.bos == null ? 'Okunamadı' : `${gb(k.bos)} / ${gb(k.toplam)}`), satir('Yazma hatası', 'Son yedekten beri', String(k.yazma), k.yazma > 0), satir('Dosya sistemi hatası', 'Son yedekten beri', k.fs == null ? 'Okunamıyor' : String(k.fs), k.fs > 0),
        satir('Düşük gerilim', k.gerilimSon ? `Son: ${an(k.gerilimSon)}` : 'Son yedekten beri', k.gerilim == null ? 'Okunamıyor' : `${k.gerilim} kez`, k.gerilim > 0),
        satir('Son yedek', k.yedekEski && k.yedekGun != null ? 'İki aydan eski, yenisini al' : null, k.yedek ? gun(k.yedek) : 'Hiç alınmadı', k.yedekEski)),
      e('p.soluk.not', {}, 'Ayar yedeğinde videolar ve sürüş kayıtları yoktur. Onları sürüş ekranındaki Kayıtlar sayfasından ayrıca indir.')];
  });
}

/* ---------- Güvenlik günlüğü ---------- */
const sureYazi = (sn) => (sn < 60 ? `${sn} sn` : `${Math.round(sn / 60)} dk`);
function gunluk() {
  const g = D.gunluk;
  bolum('gunluk', g, () => [durum('Kim ne zaman ne yaptı', `Son ${g.gun} gün tutulur, sonra kendiliğinden silinir. Kod, PIN ve parola yazılmaz.`), yazHata(g),
    g.bozuk && e('p.bildirim', { role: 'alert' }, 'Eski günlük okunamadı, yenisi başlatıldı.'),
    g.olaylar.length ? e('div.blok', {}, g.olaylar.map((o) => satir(OLAY[o.ne] + (o.n > 1 ? `, ${o.n} kez` : ''), [`${o.kim}`, o.adres, o.sn != null && sureYazi(o.sn)].filter(Boolean).join(' · '), e('span.soluk', {}, an(o.saat)), false)).map((n, i) => { if (KOTU.has(g.olaylar[i].ne)) n.firstChild.firstChild.replaceWith(e('b.uy', {}, n.firstChild.firstChild.textContent)); return n; }),
      e('div.sira', {}, dugme('Günlüğü sil', () => sor('Güvenlik günlüğü silinsin mi?', `${g.olaylar.length} satır silinir, geri alınamaz. Silindiği günlüğe yazılır.`, 'Günlüğü sil', () => iste('/gunluk-sil', {})), 'metin'))) : e('p.soluk', {}, 'Henüz olay yok. Eşleşme, sürüş, STOP ve ayar değişikliği olunca burada görünür.'),
    g.olaylar.some((o) => !o.saat) && e('p.soluk.not', {}, 'Araç bazı olaylarda saatini bilmiyordu. Bu sayfayı telefondan açınca saat düzelir.')]);
}

/* ---------- Kurulum denetimi ---------- */
function kurulum() {
  const k = D.kurulum;
  bolum('kurulum', [k, D.sim], () => {
    const n = k ? k.liste.filter((x) => x.duzey === 'kotu').length : 0, b = k ? k.liste.filter((x) => x.duzey === 'bilinmiyor').length : 0;
    const bas = dugme(k ? 'Yeniden denetle' : 'Kurulumu denetle', yap(() => iste('/denetle', {})), k ? 'ikincil' : 'ana', { 'data-od': 'denetle' });
    if (!k) return durum('Kurulumda açık kapı var mı?', 'Wi-Fi parolası, şifreli bağlantı, uzaktan giriş ve yazılım yaşına bakılır. Yalnız okur, hiçbir ayarı değiştirmez.', e('div.sira', {}, bas));
    return [durum(n ? `${n} şeyi düzelt` : b ? 'Sorun görünmüyor, bakılamayan yer var' : 'Kurulum güvenli görünüyor', `Son denetim: ${an(k.saat)}. Yalnız okur, düzeltmeyi sen yaparsın.`, D.sim && 'Benzetimde bu bilgisayarın Wi-Fi ve SSH ayarına bakılmaz.', e('div.sira', {}, bas)),
      k.liste.map((x) => e('div', {}, satir(DENET[x.id], [x.bulgu, x.cozum].filter(Boolean).join('. ') + (x.cozum ? '' : '.'), DUZEY[x.duzey], x.duzey === 'kotu'),
        x.komut && x.duzey !== 'iyi' && e('div.komut', { translate: 'no' }, e('code', { tabIndex: 0 }, x.komut), dugme('Kopyala', yap(async () => { try { await navigator.clipboard.writeText(x.komut); } catch { throw new Error('Kopyalanamadı. Komutu elle seç.'); } haber('Komut kopyalandı'); }), 'metin', { 'aria-label': `${DENET[x.id]} komutunu kopyala`, 'data-od': 'kop-' + x.id }))))];
  });
}

const CIZ = { park, yuv, kayit, gunluk, kurulum }, SEKME = Object.keys(CIZ);
function ciz() {
  if (!D) return;
  $('bekle').hidden = true; $('sim').hidden = !D.sim;
  for (const s of SEKME) $('p-' + s).hidden = s !== sekme;
  CIZ[sekme]();
}
function sec(s, odak) {
  sekme = s; for (const b of document.querySelectorAll('[role=tab]')) { const on = b.id === 's-' + s; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; if (on) { b.scrollIntoView({ block: 'nearest', inline: 'nearest' }); if (odak) b.focus(); } }
  history.replaceState(null, '', '#' + s); ciz();
}
for (const s of SEKME) { $('s-' + s).onclick = () => sec(s); $('s-' + s).onkeydown = (ev) => { const y = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (y) sec(SEKME[(SEKME.indexOf(s) + y + SEKME.length) % SEKME.length], true); }; }
if (SEKME.includes(location.hash.slice(1))) sec(location.hash.slice(1));
document.addEventListener('visibilitychange', () => { if (!document.hidden && !son) { clearTimeout(bekle); dongu(); } });
dongu();
