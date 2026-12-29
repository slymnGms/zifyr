# Kumanda ve ekran

24 Aralık 2026. Araç yapılmadı: buradaki her sonuç benzetimdendir. Gerçek kolda, telefonda, güneşte ve Wi-Fi'de denenmedi.

Profiller, tuşlar ve görünüm **Araç → sürüş ayarı** sayfasındadır: Profiller, Karakter, Kumanda, Ekran.

## Sürüş ekranı

Sürerken öne çıkan beş şey vardır: hız, vites (P R N D), sürüş modu, dikiz aynası ve STOP. Far, ışıklar, asistan ve görünüm sessizdir: açıkken açık gri ve altında kısa çizgi, kapalıyken koyu gri.

- **Ayna** üst ortadadır, yanına düğme konmaz ([`dikiz-ayna.md`](dikiz-ayna.md)).
- **Sürüş modu** tek düğmedir: dokun sıradaki, basılı tut hepsi ([`surus-karakteri.md`](surus-karakteri.md)).
- **Görünüm** tek düğmedir: gösterge → kamera → park.
- **Vites** araçtan okunur, seçilmez. P: araç kilitli ya da kapalı ve duruyor.
- Parçaların birbirine binmediğini `pi/tests/test_surus_mod.py` ve `pi/tests/test_ayna.py` ölçer.

## Sürücü profilleri

Bir profil şunları saklar: sürüş karakteri, gaz ve direksiyon tepkisi, titreşim şiddeti, kumandaların yeri (iki el, solak, yalnız sağ el, yalnız sol el) ve karşılama ışığı. Tek dokunuşla geçilir. En çok 6 profil olur; silinen profil geri alınabilir.

- Profil hız modunu, asistanı, tavanı, kilidi ya da bakım modunu taşıyamaz. Bu alanları içeren profil reddedilir.
- **Tepki** komutu yalnız küçültür: çıkış = kol^x (Yumuşak 1,8, Orta 1,35, Tam 1). Tam basınca üçü de aynıdır. İleri giderken fren eğriden geçmez.
- Araç giderken ya da kumanda basılıyken profil, tepki ve tuşlar değişmez: “Önce dur ve kumandayı bırak”.
- Profiller araçta durur (`~/.config/zifyr/profil.*.json`), her telefonda görünür. Misafir göremez ve değiştiremez.

Kumandaların yeri ve karşılama ışığı “Daha fazla → Ayarlar”dan seçilir, sonra profile saklanır. Yer telefonda, karşılama ışığı araçta uygulanır. Bu alanı olmayan eski profil o ayarı değiştirmez.

Tepki eğrisi yalnız elle sürüşte çalışır. “Beni takip et” ve çizgi takibi kendi komutunu eğriden geçirmeden verir.

Yeni bir tercih eklemek: `pi/profil.py` → `ALANLAR`, sonra `pi/kumanda.py` → `simdi` ve `uygula`.

## Telefondan sürücü tanıma

Her telefon kendi profilini hatırlar. Telefonda seçtiğin, eklediğin ya da kaydettiğin profil o telefonun olur; telefon yeniden bağlanınca araç o profili kendisi seçer ve ekranda “Telefonun tanındı. Profil: Ece” yazar. Etkin profilin adı Araç sayfasında hep görünür.

- Telefon, eşleşirken aldığı kimlikle tanınır. Bluetooth taraması, yüz tanıma ya da yeni bir anahtar yoktur.
- **Yetki vermez.** Yalnız profildeki tercihler değişir; START, PIN, hız modu ve izinler aynı kalır.
- İki telefon bağlıysa profil direksiyonu alanındır. Başkası sürerken bağlanan telefon onun ayarını değiştirmez.
- Araç giderken, misafir varken ve çocuk modunda seçim yapılmaz.
- İstemezsen Profiller sayfasında “Bu telefon bağlanınca … seçilsin” satırını kapat.
- **Oyun kolu:** araca bağlı kol için aynı yerde ayrı bir satır çıkar. Kolun adresi açık yazılmaz, özeti saklanır. Adresini bildirmeyen aynı model iki kol birbirinden ayrılamaz.
- Listeden çıkarılıp yeniden eşleşen telefon yeni telefondur, eski profili almaz.
- Aynı telefonu iki kişi kullanıyorsa son seçilen profil gelir.

Kod: `pi/tanima.py`, kayıt `tanima.*.json`. Deneme: `tests/test_tanima.py`.

## Oyun kolu tuşları

Kumanda → **Oyun kolu tuşları**. Koldan tuşa bas (ya da listeden seç), işlevi seç. İşlev başka tuştaysa hangisinde olduğu yazılır; **Taşı** dersen eski tuş boş kalır. Aynı atama araca bağlı kolda ve telefona bağlı kolda geçerlidir.

| Tuş | Varsayılan | Tuş | Varsayılan |
|---|---|---|---|
| A | Far | Select | Park |
| B | STOP | Start | Başlat |
| X | Kamera | Yön ↑ ↓ | Hız modu |
| Y | Asistan | Yön ← → | Sürüş karakteri |
| RB | Turbo, basılı tut | LB | Hız sabitle |
| L3, R3 | Boş | | |

**Kol bağlanınca** sürüş ekranındaki gaz ve direksiyon kalkar (web ve iPhone). Yerinde yalnız temel tuşlar durur: Başlat, STOP, Hız modu, Sinyal ve Kamera. Bu yazılar START’tan önce hep, sürerken 6 saniye görünür. Bütün tuşlar yandaki **Tuşlar** düğmesinin penceresindedir. O pencere açıkken gaz kesilir ve koldan yalnız STOP çalışır. STOP düğmesi ekranda hep kalır, dokunmayla da çalışır. Kol koparsa gaz sıfırlanır ve ekrandaki kumandalar geri gelir.

Benzeticideki sanal kolla ve tarayıcıda taklit kolla denendi. Gerçek kolla telefonda henüz denenmedi: bağlantı, titreşim ve Start tuşu orada bakılacak.

- STOP her zaman en az bir tuştadır, son STOP tuşu değiştirilemez. STOP birden çok tuşa verilebilir.
- Gaz, fren ve direksiyon atanmaz.
- Atama ekranı açıkken araca bağlı koldan yalnız STOP çalışır. Araç hareket ederse bütün tuşlar geri gelir.
- Kayıt bozuksa varsayılan tuşlara dönülür ve ekranda söylenir.
- Araca bağlı kolda X eskiden sesi açıp kapatırdı, artık telefondaki gibi kameradır. Ses istenen tuşa atanabilir.

## Güneşte okunan ekran

Üstteki güneş simgesi ya da Ekran sekmesi: Koyu, Açık, Sisteme uy. Seçim o telefonda saklanır. Araç görselleri koyu zeminde çizildiği için açık temada da koyu bir alanda durur. Kamera ekranı iki temada da koyudur.

Tarayıcıda, 16 ekran durumu ve kol ekranındaki yazılardan ölçülen karşıtlık (dik 390 × 844, yatay 844 × 390):

| | Koyu | Açık |
|---|---|---|
| En düşük yazı | 5,4 | 5,4 |
| Hız ve pil | en az 17,8 | en az 17,0 |

Kamera görüntüsünün üstündeki yazılar bu ölçüme girmez: zemin her karede değişir. Orada yazılar açık renk ve koyu gölgelidir.

Bütün renkler `pi/panel/renk.py` tablosundadır. Yeni düğme tablodaki `#rrggbb` renkleri kullanırsa iki temada da çalışır; tabloda olmayan renk testte hata verir. Hep koyu kalacak yere `class="koyu"` verilir. “Daha fazla” sayfası, sürüş özeti, kayıt izleme, nöbet ve arıza çözümü iki temada da çalışır; 3D tekrar alanı hep koyudur (“Daha fazla”da ölçülen en düşük yazı 5,8). Giriş, davet, misafir ayarı, ev, mürettebat, izleme, ortak sürüş, konum ve güncelleme sayfaları da seçilen temayı izler. Kameralı misafir ve çocuk sürüşü, dışarıdan nöbet sayfası, ayrıntılı panel, kamera işaretlerinin pencereleri ve uyarı şeritleri yalnız koyudur.

## Gecikme

Sürüşte küçük gösterge, Tanılama → Kartlar → **Gecikme** satırında ayrıntı.

| | İyi | Orta | Yüksek (uyarır) |
|---|---|---|---|
| Komut, gidiş dönüş | 120 ms altı | 120–250 ms | 250 ms üstü |
| Kamera görüntüsü | 200 ms altı | 200–400 ms | 400 ms üstü |

Sınırlar başlangıç tahminidir, gerçek sürüşte ayarlanacak. Bu gösterge gazı kısmaz. Gazı zayıf bağlantıda `koruma.py` kendi ölçümüyle kısar ve “Bağlantı zayıf, hız sınırlı” der; o şerit görünürken gecikme uyarısı ayrıca çıkmaz.

- **Komut:** telefon ping yollar, araçtaki yazılımın yanıtı gelene kadar geçen süre. Yanıt gelmezse süre büyümeye devam eder. Bölge kartı, servo ve motor sürücüsü bu süreye girmez.
- **Görüntü:** karenin Pi'ye geldiği andan telefonun onu tamamen aldığı ana kadar. Kameranın pozlaması ve telefonun kareyi çizmesi girmez; gerçek gecikme bundan uzundur.
- Deneme: her yöne 160 ms ekleyen ve hızı kısan bir ara sunucuyla panel komutta 322 ms, ön kamerada 2,4 sn gösterdi ve uyardı.

## Dosyalar

`pi/kumanda.py` (bağlantı), `pi/profil.py`, `pi/kol_atama.py`, `pi/gecikme.py`, `pi/panel/renk.py`, `pi/static/surus-kumanda.js`, `surus-gecikme.js`, `surus-tema.js`. Testler:

```bash
cd pi && python3 -m unittest tests.test_kumanda tests.test_tema
```

## Gerçek araçta denenecek

1. Kolun tuş adları: X ve Y, kolun markasına göre yer değiştirebilir (Xbox sürücüsü için düzeltme var).
2. Tepki eğrilerinin elde nasıl hissettirdiği.
3. Açık temanın güneşte okunması.
4. Gecikme sınırları ve Pi'de (Linux) görüntü ölçümü; ölçüm yalnız Mac'te denendi.
