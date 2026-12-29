/* Zifyr sürüş uygulaması, tanılama: telemetriden kart, cihaz ve arıza listesi çıkarır. Ekran çizmez, komut göndermez.
   Kural: ölçülmeyen şeye "Tamam" yazılmaz. Veri gelmiyorsa "Veri yok", geri bildirimi olmayan çıkışa "Ölçülmez" yazılır.
   Hangi cihaz hangi kartta: elektrik/kartlar.md. Kodlar: zifyr.py DTC_TABLE. */
import { korumaSatir } from './surus-koruma.js';
import { harita } from './surus-ozellik.js';
export const KARTLAR = ['Ana kart', 'Ön kart', 'Arka kart', 'Güç kartı', 'Batarya', 'Raspberry Pi 5'];
const [ANA, ON, ARKA, GUC, PIL, PI] = [0, 1, 2, 3, 4, 5];
const BOLGE = { M: ANA, F: ON, R: ARKA };
const KOD_YERI = { 'P-010': PIL, 'P-011': PIL, 'P-012': PIL, 'P-021': GUC, 'P-052': GUC, 'P-071': GUC, 'P-073': GUC, 'P-054': GUC, 'P-055': GUC, 'U-011': GUC, 'P-040': PI, 'P-041': PI, 'U-022': PI, 'U-031': ON, 'U-032': ANA, 'U-033': ARKA, 'C-081': ON, 'C-082': ARKA, 'C-055': PI, 'C-056': PI };
const ONEM = { K: 'Kritik', U: 'Uyarı', B: 'Bilgi' }, SAGLAM = ['ok', 'near', 'clear'];
export const PARK_AD = ['F1 Sol dış', 'F2 Sol', 'F3 Sağ', 'F4 Sağ dış', 'Sol ön', 'Sol arka', 'Sağ arka', 'Sağ ön', 'R1 Sol dış', 'R2 Sol', 'R3 Sağ', 'R4 Sağ dış'];
const PARK_ID = ['F1', 'F2', 'F3', 'F4', 'SFL', 'SRL', 'SRR', 'SFR', 'R1', 'R2', 'R3', 'R4'];
const YOK = 'Veri yok';

const sayi = (n, k = 1) => n.toFixed(k).replace('.', ',');
const buyuk = (s) => s.charAt(0).toLocaleUpperCase('tr') + s.slice(1);
// Araçta tek ad kullanılır: protokoldeki "orta bölge kartı" ekranda "ana kart"tır
const dil = (s) => s.replace(/bölge kartı/g, 'kart').replace(/Bölge kartı/g, 'Kart').replace('Orta fan', 'Ana kart fanı').replace(/Orta (?!panel)(kart )?/g, 'Ana kart ').replace(/orta (kart )?/g, 'ana kart ').replace(/\(orta\)/g, '(ana kart)');
const satir = (ad, de, alt = '', uy = false) => ({ ad, de, alt, uy });

/* Kod → açıklama; kayıt ekranı kapanmış kodları da yazabilsin diye görülenler saklanır */
export const gorulen = {};

/* d: telemetri (zifyr.py Pilot.telemetry), hello: bağlantı karşılaması */
export function taniOku(d, hello) {
  // Takılı olmayan parçanın satırı hiç çizilmez; takılı ama susan parça "Veri yok" ya da arızasıyla kalır (beyin.md)
  const arac = hello?.arac, oz = harita(arac?.ozellik), krt = (k) => !arac?.kartlar || arac.kartlar.includes(k), sensor = (i) => !arac || (hello.sonars || []).some((q) => PARK_ID.slice(i, i + 4).includes(q.id));
  const z = d.zones, b = d.battery || {}, nav = d.nav || {}, son = Object.fromEntries((d.sonars || []).map((x) => [x.id, x]));

  // Arıza kodları: kartların bildirdikleri + Pi'nin kendi ölçtükleri (liste onları içermiyorsa)
  const ham = [...(z?.dtc || [])], var_ = (k) => ham.some((x) => x.code === k);
  if (b.state === 'cutoff' && !var_('P-011')) ham.unshift({ code: 'P-011', text: 'Batarya kritik: motor kesilir', sev: 'K' });
  if (b.state === 'low' && !var_('P-010')) ham.push({ code: 'P-010', text: 'Batarya düşük', sev: 'U' });
  if (d.temp > 80 && !var_('P-041')) ham.push({ code: 'P-041', text: 'Pi sıcak (> 80 °C)', sev: 'U' });
  const kodu = (x, gecmis) => { const kart = KOD_YERI[x.code] ?? BOLGE[x.zone] ?? ANA; return { kod: x.code, yazi: dil(x.text), kart, onem: x.sev, gecmis, uy: !gecmis && x.sev !== 'B', alt: `${gecmis ? 'Geçmiş, şimdi yok' : ONEM[x.sev] || 'Uyarı'}, ${KARTLAR[kart].replace(/^[^R]/, (c) => c.toLocaleLowerCase('tr'))}` }; };
  for (const x of [...ham, ...(z?.dtc_past || [])]) gorulen[x.code] = dil(x.text);
  const kod = [...ham.map((x) => kodu(x, false)), ...(z?.dtc_past || []).map((x) => kodu(x, true))];

  // Park sensörleri
  const park = PARK_ID.map((id, i) => {
    const q = son[id], st = q?.st;
    return { st: st || '', uz: q?.d ?? null, ad: PARK_AD[i], de: st === 'ok' && q.d != null ? `${Math.round(q.d * 100)} cm` : st === 'near' ? 'Çok yakın' : st === 'clear' ? 'Boş' : st === 'fault' ? 'Arızalı' : st === 'absent' ? 'Takılı değil' : st === 'kit' ? 'Panel arkasında' : YOK, uy: st === 'fault', var: SAGLAM.includes(st), bos: st === 'clear' };
  });
  const parkSatir = (ad, i) => {
    const dort = park.slice(i, i + 4), n = dort.filter((q) => q.var).length, veri = dort.some((q) => q.de !== YOK);
    return satir(ad, veri ? `${n}/4` : YOK, veri ? (n === 4 ? 'Dördü de ölçüyor' : 'Ölçmeyen var, Sensörler sekmesine bak') : 'Ölçüm gelmiyor', dort.some((q) => q.uy));
  };

  // Tek tek cihazlar
  const krm = korumaSatir(d.koruma);
  const gps = !nav.ok ? satir('GPS', YOK) : nav.fix ? satir('GPS', nav.sats == null ? 'Tamam' : `${nav.sats} uydu`, 'Konum alındı') : satir('GPS', 'Aranıyor', nav.sats ? `${nav.sats} uydu görüyor` : 'Açık havada bir dakika sürebilir');
  const egim = nav.ok && nav.pitch != null ? satir('Eğim sensörü', `${sayi(nav.pitch)}°`, `Yana yatma ${sayi(nav.roll ?? 0)}°`) : satir('Eğim sensörü', YOK);
  const teker = nav.ok && nav.odo != null ? satir('Teker hızı', `${sayi(Math.abs(d.speed || 0) * 3.6)} km/sa`, `Toplam yol ${sayi(nav.odo)} m`) : satir('Teker hızı', YOK, 'Hız gazdan tahmin ediliyor');
  const kam = (ad, v) => satir(ad, !hello ? YOK : v ? 'Tamam' : 'Takılı değil');
  const KIR = { leke: 'Camında leke var, sil', bulanik: 'Bulanık görüyor, camını sil', kapali: 'Önü kapanmış görünüyor' }, kir = (ad, v, y) => (v && KIR[d.kameraTemiz?.[y]] ? satir(ad, 'Kirli', KIR[d.kameraTemiz[y]], true) : kam(ad, v));
  const onKam = kir('Ön kamera', hello?.camera, 'on'), arkaKam = kir('Park kamerası', hello?.rearCamera, 'arka');
  const yk = hello?.yanKamera, fpv = hello?.opsiyon?.fpv_kaput;
  const koltukKam = !fpv ? [] : [satir('Koltuk kamerası', hello.fpv ? 'Tamam' : 'Görüntü yok', hello.fpv ? 'FPV kaputunda' : 'Koltuk ön kamerada, kablosuna bak', !hello.fpv)];
  const yanKam = !yk ? [] : [satir('Yan kameralar', yk.sol && yk.sag ? 'Tamam' : yk.sol ? 'Sağ yok' : yk.sag ? 'Sol yok' : 'İkisi de yok', yk.sol && yk.sag ? '' : 'Kablosunun iki ucuna ve kilidine bak', !(yk.sol && yk.sag))];
  // Düşme sensörleri (pi/dusme.py): yalnız takılıysa satırı var
  const du = d.dusme, kor = du && ['on', 'arka'].filter((y) => !['zemin', 'bosluk'].includes(du[y].st)), bos = du && ['on', 'arka'].filter((y) => du[y].kesik);
  const dusme = du && satir('Düşme sensörleri', kor.length ? `${2 - kor.length}/2` : bos.length ? 'Kenar' : 'Zemin var', du.neden ? buyuk(du.neden) : du.tam ? 'Kenarda durur' : 'Bu hızda kenarda duramaz, yalnız en yavaş modda ve Park’ta korur', kor.length > 0 || bos.length > 0);

  // Kartlar
  const bolge = (k, cihaz) => {
    const c = z?.zones.find((x) => BOLGE[x.id] === k);
    if (!c) return { de: YOK, alt: 'CAN hattı ayarda kapalı', uy: false, satir: cihaz };
    if (c.takili === false) return { de: 'Takılı değil', alt: 'İlk deneme ayarında bu kart yok', uy: false, satir: cihaz };
    if (!c.online) return { de: 'Yanıt yok', alt: 'Kart yanıt vermiyor', uy: true, satir: [satir('Bağlantı', 'Yanıt yok', 'Fişini ve beslemesini kontrol et', true), ...cihaz] };
    const isi = c.temp == null ? null : `${Math.round(c.temp)} °C`, fan = c.fans > 0 && c.fan != null ? `fan %${c.fan}` : null, iyi = c.state === 'hazır';
    const s = [satir('Kart durumu', buyuk(c.state || 'bilinmiyor'), c.fw ? `Yazılım ${c.fw}` : ''), satir('Kart sıcaklığı', isi || YOK, '', c.temp >= 60)];
    if (c.fans > 0) s.push(satir('Fan', c.fan == null ? YOK : c.fan_fault ? 'Dönmüyor' : `%${c.fan}`, '', c.fan_fault));
    return { de: iyi ? 'Tamam' : buyuk(c.state || 'bilinmiyor'), alt: [isi, fan].filter(Boolean).join(', ') || 'Sıcaklık ölçülmüyor', uy: false, satir: [...s, ...cihaz] };
  };
  const cikis = (ad) => satir(ad, 'Ölçülmez', 'Komut gider, geri bildirimi yok');
  const huc = b.cells || [], fark = huc.length > 1 ? Math.round((Math.max(...huc) - Math.min(...huc)) * 1000) : null, sarj = d.charge;
  const zayif = b.state === 'low' || b.state === 'cutoff' || b.kademe === 'dur';
  const gost = [krt('M'), krt('F'), krt('R'), oz.pil, oz.pil, true], isilar = krm.isi.filter((q) => q.alt !== 'Sensör takılı değil' || !arac || arac.profil === 'zifyr');
  const kart = [
    bolge(ANA, [...(oz.konum ? [gps] : []), ...(oz.egim ? [egim] : []), ...(oz.hiz_olcumu ? [teker] : []), ...(sensor(4) ? [parkSatir('Yan park sensörleri', 4)] : []), ...(!oz.surus ? [] : (z?.esc ? [satir('Motor sürücüsü', buyuk(z.esc.text), z.esc.durum ? '' : 'Açık mı ölçülmüyor, düğmesine elle basılır', z.esc.yeniden), krm.dir] : [cikis('Direksiyon ve motor sürücüsü'), krm.dir])), ...(oz.far || oz.isik_efektleri ? [cikis('Kaput ve yan ışıklar')] : [])]),
    bolge(ON, [...(sensor(0) ? [parkSatir('Ön park sensörleri', 0)] : []), cikis('Ön ışıklar'), cikis('Burun ekranı ve IR tabancası')]),
    bolge(ARKA, [...(sensor(8) ? [parkSatir('Arka park sensörleri', 8)] : []), cikis('Arka ve yüzgeç ışıkları'), cikis('Şarj halkası')]),
    { de: b.a == null ? YOK : 'Tamam', alt: b.a == null ? 'Akım ölçülmüyor' : `${sayi(b.a)} A${b.w != null ? `, ${Math.round(b.w)} W` : ''}`, uy: false, satir: [
      satir('Akım', b.a == null ? YOK : `${sayi(b.a)} A`, b.a < 0 ? 'Pile giriyor' : ''), satir('Güç', b.w == null ? YOK : `${Math.round(b.w)} W`),
      satir('Hücre ölçümü', huc.length ? `${huc.length} hücre` : YOK), satir('Şarj fişi', sarj ? (sarj.plugged ? 'Takılı' : 'Takılı değil') : YOK, sarj?.plugged ? 'Takılıyken sürüş kilitli' : ''), ...isilar, satir('Ana sigorta', 'Ölçülmez')] },
    { de: b.pct == null ? YOK : `%${Math.round(b.pct)}`, alt: b.v == null ? 'Gerilim ölçülmüyor' : `${sayi(b.v, 2)} V${huc.length ? `, ${huc.length} hücre` : ''}`, uy: zayif, satir: [
      satir('Gerilim', b.v == null ? YOK : `${sayi(b.v, 2)} V`, '', zayif), ...huc.map((v, i) => satir(`Hücre ${i + 1}`, `${sayi(v, 2)} V`)),
      ...(fark == null ? [] : [satir('Hücre farkı', `${fark} mV`)]), satir('Pil sıcaklığı', b.temp == null ? YOK : `${Math.round(b.temp)} °C`, '', b.temp > 55), krm.pil,
      ...(b.minLeft == null ? [] : [satir('Kalan süre', `${b.minLeft} dk`, 'Son sürüşün tüketimiyle')])] },
    { de: d.temp == null ? YOK : `${Math.round(d.temp)} °C`, alt: d.temp == null ? 'Sıcaklık ölçülmüyor' : 'İşlemci sıcaklığı', uy: d.temp > 75, satir: [
      satir('İşlemci sıcaklığı', d.temp == null ? YOK : `${Math.round(d.temp)} °C`, '', d.temp > 75), ...(oz.on_kamera ? [onKam] : []), ...(oz.arka_kamera ? [arkaKam] : []), ...yanKam,
      krm.bag, ...(krt('M') ? [satir(z?.tur === 'beyin' ? 'Beyin kartı' : z?.tur === 'serit' ? 'Ana kart' : 'Ana kart (USB)', !z ? YOK : z.ok ? 'Bağlı' : 'Yanıt yok', '', !!z && !z.ok)] : [])] },
  ].map((k, i) => {
    const h = kod.filter((x) => x.kart === i && x.uy), hs = kod.filter((x) => x.kart === i && !x.gecmis).map((x) => satir(x.yazi, x.kod, ONEM[x.onem], x.uy));
    const o = { ad: KARTLAR[i], v: !!gost[i], ...k, satir: [...hs, ...k.satir] };
    if (h.length) { o.uy = true; o.alt = h[0].yazi; if (i !== PIL && i !== PI && k.de !== 'Yanıt yok') o.de = h.length > 1 ? `${h.length} uyarı` : ONEM[h[0].onem]; }
    return o;
  });

  const acik = z ? z.zones.filter((c) => c.online).length : 0, olmali = z ? z.zones.filter((c) => c.takili !== false).length : 0;
  const can = !z ? { de: 'Kapalı', alt: 'Ayarda kapalı, bölge kartları kullanılmıyor', uy: false }
    : !z.ok ? { de: 'Kesik', alt: z.hat === 'uart' ? z.error : z.kopru ? 'Ana kart USB’de görünmüyor' : 'CAN arayüzü açılmadı', uy: true }
      : { de: `%${z.load} dolu`, alt: `${acik}/${olmali} kart yanıt veriyor`, uy: acik < olmali };
  const olcen = [...(oz.konum ? [gps] : []), ...(oz.egim ? [egim] : []), ...(oz.hiz_olcumu ? [teker] : [])], grup = [0, 4, 8].map(sensor);
  return { kart, kod, can, canVar: !arac?.kartlar || arac.kartlar.length > 0, park, grup, sens: grup.some(Boolean) || olcen.length > 0, cihaz: [...olcen, ...(oz.on_kamera ? [onKam] : []), ...(oz.arka_kamera ? [arkaKam] : []), ...yanKam, ...koltukKam, ...(dusme ? [dusme] : [])], kilit: z?.lock?.length ? buyuk(dil(z.lock.join(', '))) : oz.surus && d.block && !['kilitli', 'araç kapalı'].includes(d.block) ? buyuk(d.block) : '', eksik: (d.missing || []).map((x) => `${dil(x)}.`).join(' '), esc: !!z?.esc?.yeniden, acil: !!z?.lock?.includes('acil durdurma'), gecmis: !!z?.dtc_past?.length, uyari: kod.filter((x) => x.uy).length };
}

/* Deneme aracının telemetrisi: gerçek araçla aynı biçim, aynı okuyucu */
export function denemeTelemetri(uz, hiz, sarjda) {
  const bolge = (id, name, temp, fans) => ({ id, name, online: true, state: 'hazır', temp, fan: fans ? 35 : 0, fans, fan_fault: false, fw: '0.1.0', lock: [], missing: [] });
  return { speed: hiz, temp: 48, nav: { ok: true, fix: true, sats: 9, pitch: 0.2, roll: 0.1, odo: 0 }, battery: { v: 12.33, pct: 93, state: 'ok', a: sarjda ? -5 : 0.9, w: sarjda ? -62 : 11, cells: [4.11, 4.11, 4.11], temp: 24 },
    charge: { plugged: !!sarjda }, sonars: PARK_ID.map((id, i) => ({ id, d: uz[i] == null ? null : uz[i] / 100, st: uz[i] == null ? 'clear' : 'ok' })),
    zones: { ok: true, kopru: true, load: 12, dtc: sarjda ? [{ code: 'P-071', text: 'Şarj kablosu takılı: sürüş kilitli', sev: 'B', zone: null }] : [], lock: sarjda ? ['şarj kablosu takılı'] : [], zones: [bolge('F', 'Ön', 36, 0), bolge('M', 'Orta', 44, 1), bolge('R', 'Arka', 39, 1)] } };
}
