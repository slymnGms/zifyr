/* Zifyr: bu araçta hangi özellik var? Karşılama mesajındaki arac.ozellik'i okur (pi/ozellik.py). Ekrana ve ağa dokunmaz
   (tests/test_panel_ozellik.py node ile sınar). arac yoksa (eski sunucu, tanıtım sayfası) her şey açık sayılır.
   Yeni özellik: ozellik.py GEREK'e satır, buradaki tabloya adı. Ekrandaki parçası oz.<anahtar> ile kendiliğinden kapanır. */
export const TABLO = [
  ['Sürüş', { surus: 'Sürüş', hiz_kipleri: 'Hız modları', turbo: 'Turbo', karakter: 'Sürüş karakteri', misafir: 'Misafir sürüşü', hiz_sabitleme: 'Hız sabitleme', park_modu: 'Park görünümü', geri_iz: 'Geldiği yoldan geri çıkma', cizgi_takibi: 'Çizgi takibi', gaz_birakma: 'Gazı bırakınca yavaşlama', kendi_karakteri: 'Kendi karakterin', kit_davranisi: 'Kite göre davranış', kalkis_kipi: 'Kalkış denemesi', enerji_butcesi: 'Enerji bütçesi', surucu_dengesi: 'Sürücüye göre denge', takip: 'Beni takip et', surucu_tanima: 'Sürücü tanıma', cekim_hareketi: 'Çekim hareketi', hayvan_turu: 'Evcil hayvan bakış turu', isaret_park: 'İşarete park', mesafe_koruma: 'Mesafe koruma', konvoy: 'Konvoy', gezinti: 'Engelden kaçan gezinti', engelden_gecme: 'Engelin yanından geçme', rota: 'Rota tekrarı', yer_park: 'Yer bulup park etme', garaj_yanas: 'Garaja geri geri girme', duz_gitme: 'Düz gitme desteği', gel: 'Yanıma gel', sallan: 'Sallanarak kurtulma' }],
  ['Güvenlik', { otomatik_fren: 'Engelde kendi yavaşlama', geri_asistani: 'Geri giderken yavaşlama', yan_uyari: 'Yan engel uyarısı', park_sensorleri: 'Park sensörleri', dusme: 'Kenarda durma', viraj_siniri: 'Virajda hız sınırı', savrulma_duzeltme: 'Savrulma düzeltmesi', kayma_kontrolu: 'Kayma kontrolü', devrilme: 'Devrilme koruması', carpma_kontrol: 'Çarpma sonrası kontrol', sinir: 'Sürüş sınırı', akim_koruma: 'Aşırı akım koruması', park_alarmi: 'Park alarmı', nobet: 'Nöbet', surus_pini: 'Sürüş PIN’i', levha: 'Pist levhaları', cikis_oku: 'Çıkış oku', yasak_bolge: 'Yasak bölge', hareketli_engel: 'Hareketli engel uyarısı', pit_duragi: 'Pit durağı', gecit: 'Buradan sığar mıyım', yokus_uyari: 'Yokuşta bırakma uyarısı', kablosuz_stop: 'Cepteki STOP düğmesi', arac_haberi: 'Öndeki araçtan fren uyarısı', trafik_isigi: 'Trafik ışığı' }],
  ['Ölçüm', { hiz_olcumu: 'Hız ölçümü', kilometre: 'Kilometre', performans: 'Performans ölçümü', tur_sayaci: 'Tur sayacı', tur_rakibi: 'Rakip tur', sanal_pist: 'Kamerada sanal pist', slalom: 'Madalyalı slalom', g_cemberi: 'g çemberi', kayma_puani: 'Kayma puanı', sarsinti_haritasi: 'Yol sarsıntı haritası', metre_enerji: 'Metre başına enerji', kalkis_isigi: 'Kalkış ışığı', isaret_avi: 'İşaret avı', konum: 'Konum', egim: 'Eğim', olcum_kaydi: 'Sürüş kaydı', zemin_olcumu: 'Zemin tutuşu', titresim_izi: 'Titreşim izi', oda_konumu: 'Odada konum', oda_izi: 'Oda taslağı', pist_mimari: 'Pist mimarı', ruya_kipi: 'Rüya kipi', zemin_tani: 'Zemini tanıma', canli_ikiz: 'Canlı ikiz', kaydi_surdur: 'Kaydı benzetimde sürdürme' }],
  ['Sağlık', { yuvarlanma: 'Yuvarlanma sınaması', park_sinama: 'Park sensörü sınaması', kayit_sagligi: 'Kayıt sağlığı', guvenlik_gunlugu: 'Güvenlik günlüğü', kurulum_denetimi: 'Kurulum denetimi', sogutma_egilimi: 'Soğutma eğilimi', servo_sagligi: 'Direksiyon servosu sağlığı', lastik_asinmasi: 'Lastik aşınması', ariza_raporu: 'Arıza raporu', parca_foto: 'Parça fotoğrafları', hayat_defteri: 'Hayat defteri' }],
  ['Kamera', { on_kamera: 'Ön kamera', arka_kamera: 'Arka kamera', dikiz_ayna: 'Dikiz aynası', yan_ayna: 'Yan aynalar', koltuk_kamerasi: 'FPV kaputundaki koltuk kamerası', nesne_tanima: 'Öndekini tanıma', canli_tavan: 'Canlı görünce yavaşlama', foto: 'Fotoğraf', an_sakla: 'Az önceki anı saklama', park_atlama: 'Zaman atlama', yol_video: 'Yol videosu', akici_video: 'Akıcı sürüş videosu', video_sabitleme: 'Bilgisayarda video sabitleme', takip_cekimi: 'Takip ederken çekim', an_yakala: 'Güzel anları yakalama', gizlilik: 'Kameraları kapatma düğmesi', isik_yazi: 'Işıkla yazı', bahce: 'Bahçe günlüğü', alt_bakis: 'Araç ve kanepe altı bakış', kara_kutu: 'Kayıt', isaret_tanima: 'İşaret tanıma', arac_gorusu: 'Aracın gördüğü', kamera_ayari: 'Kamera ayarı' }],
  ['Işıklar', { far: 'Far', muzik_isigi: 'Çalan müziğe göre ışık', otomatik_far: 'Otomatik far', fren_isigi: 'Fren ışığı', sinyal: 'Sinyal', elle_sinyal: 'Elle sinyal', dortlu: 'Dörtlü', geri_isigi: 'Geri lambası', isik_efektleri: 'Işık efektleri', karsilama_isigi: 'Karşılama ve uğurlama ışığı', viraj_fari: 'Viraj farı', kendi_isigi: 'Kendi gidiyor ışığı', pil_isigi: 'Pil düzeyi stop bandında', arac_adi: 'Araç adı', ruh_hali: 'Işıkla ruh hâli', isik_paketi: 'Işık paketleri', kamp: 'Kamp lambası', gosteri: 'Müzikli ışık gösterisi', yaris_bayragi: 'Yarış bayrağı ışığı' }],
  ['Pil', { pil: 'Pil ölçümü', kalan_sure: 'Kalan süre', sarj: 'Şarj takibi', pil_sagligi: 'Pil karnesi' }],
  ['Telefon', { gosterge_gorunumleri: 'Gösterge görünümleri', gercek_boy: 'Artırılmış gerçeklik', sesli_uyari: 'Sesli uyarılar', yaris_muhendisi: 'Yarış mühendisi', viraj_kocu: 'Viraj koçu', belge_arama: 'Belgede arama', agda_bulma: 'Ağda kendini tanıtma', kisayol: 'Siri ve kestirmeler', pit_ekrani: 'Pit ekranı', kilit_ekrani: 'Kilit ekranında durum', saat: 'Saat uygulaması', ic_gorunum: 'Telefonla aracın içini görme', ev_tarama: 'Evini tarayıp sürme' }],
  ['Ev', { ev_baglantisi: 'Home Assistant bağlantısı', disari_izleme: 'Dışarıdan nöbet izleme' }],
  ['Erişim', { yavas_tepki: 'Yavaş tepki desteği', anahtar_surus: 'Anahtarla sürüş', bas_surus: 'Baş hareketiyle sürüş', sesli_komut: 'Sesli komut', serbest_komut: 'Serbest cümleyle komut', rutinler: 'Hazır rutinler' }],
  ['Eğitim', { blok_kodlama: 'Blok kodlama', komut_kartlari: 'Komut kartları', surus_dersleri: 'Sürüş dersleri', ariza_oyunu: 'Arıza bulma oyunu', sinif_modu: 'Sınıf modu', ros_koprusu: 'ROS 2 köprüsü' }],
  ['Garaj', { sanal_garaj: 'Sanal garaj', kaplama_studyosu: 'Kaplama stüdyosu' }],
  ['Eklentiler', { ses: 'Aracın sesi', motor_sesi: 'Motor sesi paketleri', yapay_vites: 'Yapay vites', yavas_ses: 'Yavaş gidiş sesi', korna: 'Korna ve kısa sesler', nobet_alarmi: 'Nöbette sesli alarm', bas_konus: 'Araçtan konuşma', nisan: 'Nişan', kizilotesi: 'Kızılötesi oyun', ekran: 'Burun ekranı', yuzgec: 'Hareketli yüzgeç', hava_freni: 'Hava freni', kalkan: 'Burun kalkanı', sarj_kapagi: 'Şarj kapağı', kapak_algilama: 'Kapak algılama', su_algilama: 'Su algılama', atis_talimi: 'Atış oyunu', bitis_kapisi: 'Bitiş kapısı', duello: 'İki araçlı düello', pist_gucleri: 'Pistteki güç levhaları', yakalamaca: 'Yakalamaca ve kral oyunu', operasyon_kipi: 'Operasyon kipi', murettebat_kipi: 'Mürettebat kipi', sonar_gorusu: 'Sonar görüşü' }],
];
export const ADLAR = Object.assign({}, ...TABLO.map(([, a]) => a));

/* Tek soru: bu özellik açık mı? Listede olmayan anahtar da açık sayılır (sunucu eski, panel yeni). */
export const acik = (oz, k) => !oz?.[k] || !!oz[k].acik;
export const harita = (oz) => Object.fromEntries(Object.keys(ADLAR).map((k) => [k, acik(oz, k)]));

/* Düğme, tuş ve oyun kolu işlevlerinin özelliği. surus.js ayar() ve surus-kumanda.js bunlara bakar. */
export const AYAR_OZ = { far: 'far', isik: 'isik_efektleri', zb: 'isik_efektleri', zk: 'isik_efektleri', efekt: 'isik_efektleri', parlak: 'isik_efektleri', turbo: 'turbo', asistan: 'otomatik_fren', mode: 'hiz_kipleri', karakter: 'karakter', titresim: 'surus', sinir: 'sarj', sarj: 'sarj' };
export const ISLEV_OZ = { korna: 'korna', dortlu: 'dortlu', sinyal_sol: 'elle_sinyal', sinyal_sag: 'elle_sinyal', stop: 'surus', baslat: 'surus', turbo: 'turbo', far: 'far', asistan: 'otomatik_fren', sabitle: 'hiz_sabitleme', park: 'park_modu', mod_ust: 'hiz_kipleri', mod_alt: 'hiz_kipleri', karakter_sonraki: 'karakter', karakter_onceki: 'karakter', sakla: 'kara_kutu', ses: 'ses' };
export const islevVar = (g, i) => (i === 'kamera' ? g.kamera : !ISLEV_OZ[i] || g.oz[ISLEV_OZ[i]]);

/* Zifyr'in kendi çizimi ve yerleşimi bunların hepsini ister; biri eksikse ya da araç başkaysa kendi kendine kapanan sade yerleşim çizilir */
const TAM = ['surus', 'hiz_kipleri', 'turbo', 'karakter', 'misafir', 'hiz_olcumu', 'performans', 'hiz_sabitleme', 'otomatik_fren', 'park_sensorleri', 'park_modu', 'on_kamera', 'arka_kamera', 'takip', 'cizgi_takibi', 'tur_sayaci', 'far', 'otomatik_far', 'isik_efektleri', 'karsilama_isigi', 'konum', 'egim', 'nobet', 'pil', 'sarj'];

/* Ekranın hangi bölümleri var */
export function gorunum(arac) {
  const o = harita(arac?.ozellik), tam = (!arac || arac.profil === 'zifyr') && TAM.every((k) => o[k]), kam = o.on_kamera || o.arka_kamera, t = arac?.tavan;
  const g = { oz: o, tam, sade: !tam, surus: o.surus, izle: !o.surus, ad: arac?.ad || 'Zifyr', hucre: arac?.hucre ?? 3,
    gosterge: tam || (o.surus && !kam), kamera: kam, park: o.park_sensorleri && o.surus, isik: o.far || o.isik_efektleri, sarj: o.pil || o.sarj, sarjAd: o.sarj ? 'Şarj' : 'Pil',
    ikiKam: o.on_kamera && o.arka_kamera, konumSayfa: o.konum || o.egim, bul: o.far || o.fren_isigi || o.sinyal || o.isik_efektleri };
  g.mini = o.park_sensorleri && !g.ikiKam; g.seg = [g.gosterge, g.kamera, g.park].filter(Boolean).length > 1;
  g.dahaKam = !tam && g.surus && g.kamera && !g.gosterge;
  g.not = t ? `Gaz en çok %${t.ileri}. ${arac.ozellik?.otomatik_fren?.eksik?.includes('ön mesafe sensörü') ? 'Araç engelleri görmez.' : 'Araç kendi hızını ölçmüyor.'}` : '';
  g.ev = g.surus ? 'ana' : kam ? 'kamera' : 'tani';
  return g;
}
/* İstenen ekran bu araçta yoksa yerine açılacak olan */
export function ekranSec(g, e) {
  const surus = g.gosterge ? 'surus' : g.kamera ? 'kamera' : g.park ? 'park' : 'ana';
  if (e === 'ortulu') return g.izle ? g.ev : e;
  if (g.izle && ['ana', 'surus', 'park'].includes(e)) return g.ev;
  if (['surus', 'kamera', 'park'].includes(e)) { const v = e === 'surus' ? g.gosterge : g[e]; return v ? e : surus; }
  return (e === 'isik' && !g.isik) || (e === 'sarj' && !g.sarj) ? g.ev : e;
}

/* Tanılama → Bu araç: açık olanlar bölüm bölüm; kapalılar aynı parçayı bekleyenler bir arada */
export function dokum(arac) {
  const oz = arac?.ozellik || {}, a = [], k = new Map();
  for (const [ad, L] of TABLO) {
    const var_ = Object.keys(L).filter((x) => oz[x]?.acik).map((x) => L[x]); if (var_.length) a.push([ad, var_]);
    for (const x of Object.keys(L)) if (oz[x] && !oz[x].acik) { const p = oz[x].eksik.join(', '); k.set(p, [...(k.get(p) || []), L[x]]); }
  }
  return { acik: a, kapali: [...k].sort((x, y) => x[0].split(', ').length - y[0].split(', ').length || y[1].length - x[1].length), sayi: a.reduce((n, [, l]) => n + l.length, 0) };
}
