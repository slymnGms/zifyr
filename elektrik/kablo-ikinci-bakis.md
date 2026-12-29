# Ana aracın kablolarına ikinci bakış

25 Aralık 2026. **(T)** tahmin ya da hesap, **[?]** doğrulanamadı. Ölçüler 3D modelden (`montaj.blend`) ve kart dosyalarından.

**Yapıldı (25 Aralık 2026, yalnız tasarımda):** fan ve kaput kartı kalktı, [Pi şeridi](pi-seridi-sema.md) olağan kurulum oldu. ANA KART’ın bakırı değişmedi. Hiçbir şey sipariş edilmedi, üretilmedi, ölçülmedi.

| Modelden sayılan | Önce | Sonra | Fark |
|---|---|---|---|
| Kablo | 46 | **42** | −4 |
| Toplam boy | 531,6 cm | **508,1 cm** | −23,5 cm |
| Takılan fiş ucu | 68 | **60** | −8 |
| Küçük kart / modül | 6 modül kartı + 5 V modülü | **4 modül kartı + Pi şeridi** | −2 |
| Fan yolu | 16,4 cm, 2 kablo | 13,5 cm, 1 kablo | |
| Kaput yolu | 24,2 cm, 2 kablo | 23,3 cm, 1 kablo | |
| Pi yolu | 27,9 cm, 3 kablo | 9,4 cm, 1 kablo | |
| Kaput ışığının gerilim düşümü | %2,82 | %1,77 | sınır %3 |

![Önce ve sonra, 3D modelden](kablo-once-sonra.jpg)

**Hâlâ koşullu:** kaput kartının kalkması masadaki denemeye bağlı ([kaput](#2--kaput)). Pi ile seri veri için ESP32 modülünden R7 sökülmeli ve Pi yazılımı tamamlanmalı; o güne kadar veri `K_USB` ile gidebilir. Aşağısı kararın dayandığı araştırmadır; “bugün” orada değişiklikten önceki hâldir.

## 1. Cevap

**Evet, kazanç var; ama kitteki kadar değil.** Pi şeridi dışında dört yer çıktı. İkisi bugün kart yeniden çizmeden yapılır.

- **Şimdi:** fanın ve kaputun kablosu bugün araya konmuş birer küçük karta uğruyor. Bu iki kart yalnız kablo ekliyor. İkisini de kaldır, kablo doğrudan gitsin.
- **İlk sürüşten sonra:** arka modülde `X5` ile `X2`’yi tek fişte birleştir; park sensörü fişlerini ikişer ikişer topla. Kartların ikinci çizimine kalsın.
- **Kalan 28 kablo yerinde kalsın.** Uçları ayrı modüllerde, açılan kapakta ya da yüksek akımda.

Kit kutusunda %53 kazandıran şey, kartların zaten yan yana olmasıydı. Ana araçta uçlar 15–50 cm uzakta: burada kısalan kablodan çok, **eksilen kart ve fiş** var.

![Kabloların üstten görünüşü, karara göre renkli](kablo-ikinci-bakis.svg)

| Bütün araç | Kablo | Toplam boy | Fiş ucu | Küçük kart / modül |
|---|---|---|---|---|
| Bugün | 46 | 532 cm | 68 | 6 modül kartı + ayrı 5 V modülü |
| Pi şeridiyle (ayrı iş) | 44 | ≈ 513 cm (T) | 64 | 6 modül kartı + şerit |
| **+ şimdi yapılacak ikisi** | **42** | **≈ 512 cm (T)** | **60** | **4 modül kartı + şerit** |
| + ilk sürüşten sonrakiler | 41 | ≈ 480 cm (T) | 54 | aynı |

Modelde 77 fiş ucu çizili. Dokuzu şemada lehim olduğu için sayılmadı. Pi şeridinin 40 pinli başlığı da sayılmadı.

## 2. Tablo, kazanca göre

> 25 Aralık 2026: 3. satırın bir parçası yapıldı. `R_RING` kalktı (11,8 cm, 1 fiş); halka stop bandının ucundan beslenir. ZONE_R’nin fişleri de yeniden dizildi: [bolge-kartlari-sema.md](bolge-kartlari-sema.md#fiş-yerleri).

| # | Yer | Bugün | Benzer çözüm | Kazanç | Bedel | Karar |
|---|---|---|---|---|---|---|
| P | Pi çevresi | 3 kablo, 27,9 cm, 6 fiş | Pi şeridi | 2 kablo, ≈ 19 cm (T), 4 fiş | [ayrı çalışma](kablosuz-baglanti.md) | çiziliyor |
| **1** | **Fan:** `X6` + `H_FAN` | 2 kablo, 16,4 cm, 4 fiş, arada HAVA kartı | Fanın kendi teli doğrudan ANA KART’taki `X6`’ya | 1 kablo, 3 fiş, 1 kart (4,8 cm²), 2 vida; boy ≈ aynı | kart çizilmez; ara perdeye küçük lastik geçiş | **şimdi** |
| **2** | **Kaput:** `X7` + `KP_LED` | 2 kablo, 24,2 cm, 2 fiş + lehim, arada KAPUT kartı | `X7` doğrudan LED şeridine lehimlenir | 1 kablo, 1 fiş, 1 kart (2,5 cm²), 1 vida; boy aynı | kart çizilmez; 220 µF kondansatöre yer; masada deneme | **şimdi**, deneme geçerse |
| **3** | **Arka modül:** `X2` + `X5` | 2 kablo, 43,0 cm, 4 fiş | Şarj hatları `X2`’nin içinde ZONE_R’ye; oradan port kartına ≈ 4 cm kuyruk | 1 kablo, ≈ 32 cm (T), 2 fiş; araç üstünde 3 fiş yerine 2 fiş | ZONE_R ve ANA KART yeniden; pil hücre telleri ZONE_R’den geçer | ilk sürüşten sonra |
| **4** | **Park sensörleri, ön ve arka** | 8 kablo, 78,2 cm, kartlarda 8 fiş | İki sensör tek kilitli fişte: sol çift, sağ çift | 4 fiş; ≈ 2–3 cm² kart yeri (T); boy aynı | ZONE_F ve ZONE_R yeniden | ilk sürüşten sonra |
| 5 | Hall sensörü: `J_HALL` | 18,8 cm | Fişi kartın sensöre yakın kenarına al | ≈ 10 cm (T) | GÜÇ KARTI yeniden; yol pil ve diferansiyel arasında dar | hayır |
| 6 | Ön iç sensörler: `F_P2`, `F_P3` | 22,4 cm | ZONE_F’nin ön kenarında yatık fiş | 5,8 cm | **yapıldı** (25 Aralık 2026): kart duvarın üstüne çıktı ([burun-istif.md](burun-istif.md)) | yapıldı |
| 7 | Yan sensörler: `YL_P1/2`, `YR_P1/2` | 4 kablo, 18,6 cm, 4 fiş | Yan karta lehimlemek | 4 fiş, 0 kablo | dışarı bakan, en kolay kırılan parça sökülemez olur | hayır |
| 8 | Yüzgeç: `X4L/R` | 2 kablo, 21,4 cm | Yüzgeç dibinde yaylı pim | 0 kablo, elle takma kolaylaşır | titreşimde anlık kopma [K1] | hayır |
| 9 | Arka modülü kör geçmeyle takmak | araç üstünde 3 fiş | Modül ekinde kendiliğinden oturan fiş | en çok ≈ 2 cm; 0 kablo | bir fiş çifti ve hizalama pimleri **eklenir** | hayır |
| 10 | Burun paneli: `X9` | 6,9 cm | Karttan karta oturtmak | 6,9 cm ve iki fiş | ZONE_F yukarı alındı, panel üstüne düz oturuyor ([burun-istif.md](burun-istif.md)) | **yapıldı** (25 Aralık 2026) |

## 3. Şimdi yapılacak ikisi

### 1 · Fan

**Yapıldı.** Modelde bak: `kb_hava_X6`, `hava_tipa`, `on_perde`.

- Fanın hazır fişi kesilir, teli `X6` fişine sıkılır. **Sıra fanınkinden farklı:** kırmızı 1 (`VBAT_FAN`), siyah 2 (`FAN_DRN`), sarı 4 (`FAN_TACH`). Siyah tel toprak değildir: 3’e takılırsa fan hiç durmaz.
- Perdedeki pencereyi ortası delikli, yarıklı TPU tıpa kapatır (Ø 3,4 mm). SHT40 istenirse dört teli aynı fişin 3, 5, 6 ve 7’sine takılır ve aynı delikten geçer (demet 3,1 mm).
- Karttaki 10 µF kalktı; ANA KART’ta fan hattında 100 nF ve diyot zaten var. Devir okuması masada denenir.

Kararın gerekçesi:

- HAVA kartında başlangıçta yalnız iki fiş ve bir küçük kondansatör var. Nem sensörünün (SHT40) yeri boş.
- Kablo fandan sola, yandaki karta gidiyor; öbür kablo oradan ANA KART’a dönüyor. Doğrudan yol **15,1 cm**, bugünkü iki kablo 16,4 cm.
- Yeni yolun çevresinde sabit parçalara en az **2 mm** boşluk ölçüldü. İki bekleme klipsi 0,3–0,7 mm’ye geliyor; `X6`’nınki kalkar, `X3R`’ninki biraz kayar.
- **ANA KART değişmez.** `X6` 7 uçlu kalır, bugün de yalnız üç ucu telli. Fanın teli o üç uca takılır.
- `X6`’nın altın kaplı kart parçası stokta yoktu; 28 Aralık 2026’da aynı ölçüdeki kalay kaplı 105313-1107 seçildi.

Kartın gizli bir görevi var: `X6` yuvası, ıslak ön bölme ile kuru elektronik katını ayıran perdedeki pencereyi dolduruyor. Kart kalkınca pencere kapatılır, yerine telin geçeceği küçük lastik geçiş konur. Bu, bugünkünden daha iyi kapanır (T).

Bakılacaklar: fanın kendi teli yeter mi (≈ 18 cm gerekir) [?]; yetmezse uzatılır. Fanın devri kondansatörsüz düzgün okunuyor mu, masada. SHT40 ileride istenirse aynı fişin boş uçlarına telle bağlanır.

### 2 · Kaput

**Yapıldı, denemeye bağlı.** Modelde bak: `kb_kaput_X7`, `kaput_led_ucu`.

- `X7` şeridin ucuna lehimlenir: 1 + 2 artı, 3 + 4 eksi, 5 veri (330 Ω üzerinden). 220 µF (EEE-FK1C221XP, Ø 6,3 × 7,7 mm) ve 100 nF aynı uçta, hepsi makaron içinde.
- Menteşedeki bölüm ve klipsi aynı: modelde en küçük yarıçap 44,2 mm, sınır 44. Kaputa sabit kalan bölümde 22,2 mm, sınır 22. İkisinde de pay çok az.
- **Masada dene:** 56 LED tam beyazda ve hızlı akan desende 10 dakika. Titreme, renk kayması, takılma olmamalı; makaron elini yakmamalı.
- **Olmazsa kartı geri koy.** `X7`’nin şeritteki ucu kesilir, küçük kartın girişine takılır; karttan şeride 10 cm’lik üç telli kablo lehimlenir. Kart aynı devredir (330 Ω, 220 µF, 100 nF), 18 × 14 mm. Çizimi yapılmamıştı; tarifi bu dosyanın git geçmişinde ve `bolge/bolge_devre.py`’nin eski sürümünde (`kaput()`). ANA KART değişmez. Bu yüzden deneme, modül kartlarının ortak paneli sipariş edilmeden yapılır.

Kararın gerekçesi:

- `X7` 14 cm gidip karta takılıyor; 10,2 cm’lik ikinci kablo oradan LED’in başına **geri dönüyor**.
- Kart iki 5 V telini birleştirir, bir direnç ve bir kondansatör taşır. Teller LED’in ucunda da birleşebilir.
- **Menteşedeki bükülme değişmez:** kablo kartın bugünkü yerine bir klipsle bağlanır, hareket eden bölüm aynı kalır. Lehim yeri menteşede değil, kapağın sabit kısmındadır.
- Gerilim düşümü artmaz (T): kablo biraz incelir ama bir fiş eksilir.
- Bir dert de biter: bu kartın 1,0 mm mi 1,6 mm mi olacağı [açık konuydu](bolge-kartlari-sema.md).

**Koşul:** 220 µF kondansatör LED’in başına sığmalı [?] ve masada ışık tam parlaklıkta titremeden yanmalı. Olmazsa kart kalır. Deneme, modül kartlarının ortak paneli sipariş edilmeden yapılır.

Bedeli: kaput ayrılırken fiş ANA KART’tan çekilir, 24 cm’lik kablo kaputla gelir.

## 4. İlk sürüşten sonra

### 3 · Arka modül: en uzun kazanç, en dikkatli iş

**Modelde bak:** `port_karti`, `zone_R`, `kb_kat_X2`, `kb_kat_X5`, `kb_arka_R_HALKA`.

`X2` ve `X5` aynı kanaldan aynı modüle yan yana gidiyor. Port kartı ile ZONE_R de aynı taşıyıcıya vidalı.

| Ölçü (modelden) | Değer |
|---|---|
| ZONE_R’nin üst kenarı → port kartının altı | yukarı 8,1 mm, arkaya 8,0 mm |
| Aralarındaki halka kablosu | kalktı; port kartına stop bandından ≈ 5 cm kuyruk gelir |
| `X5` de kalkınca ZONE_R’nin arkasında boş yer | 15 × 6,5 × 18 mm |
| Kamera ve braketi | tam ortayı kaplıyor; kuyruk onun solundan iner |

- `X2` 8’den 14 uca çıkar (Micro-Fit 2–24 uçlu yapılıyor [K2]). ZONE_R’nin kullanmadığı iki hat (`PWR_BTN`, `DRIVE_EN`) çıkar, yedi şarj hattı girer.
- **Port kartını ZONE_R’ye doğrudan fişlemek yerine kısa kablo:** arada taşıyıcının kirişi var; port her şarjda itilip çekiliyor. Sert bağlantı bu kuvveti lehime verir.

Neden şimdi değil:

1. **Pil hücrelerinin telleri LED kartından geçer.** Hatlar kaynakta 1 A sigortalı ama şarj eksisi ile kart toprağı hiç birleşmemeli. Bugün böyle bir risk yok.
2. **Denge ölçümü biraz bozulur:** yola bir fiş daha girer. Bu hat hedefini şimdiden tutmuyor: 0,5 A’de ≈ 80 mV, hedef 20 mV.
3. **Yer dar.** Tek kalın demet (≈ 5,7 mm, T) dönüşte arka sol amortisör yayına giriyor. İki ince demet hâlinde sığıyor, ama ZONE_R’nin vidasına 0,5 mm kalıyor.
4. ZONE_R en dolu kart (%77); fişin 9 mm büyümesi yerleşimi baştan ister.

**Şimdi istersen** karar ZONE_R siparişinden önce verilmeli; sonradan iki kartın yeniden siparişi demektir.

### 4 · Park sensörleri

- Sol iki sensör bir fişe, sağ iki sensör bir fişe. Önde 2×3, arkada 2×4 (yüzgeç fişi 2×3 olduğu için karışmasın) kilitli Nano-Fit, sol ve sağ farklı anahtarlı.
- Asıl kazanç sağlamlık: bugünkü XH fişinin **kilidi yok**. Yanlış yere takılabilecek dört özdeş fiş de ikiye iner ve birbirine girmez.
- Kablo azalmaz: her sensörün üç teli yine kendi yerine gider.
- ZONE_F, ZONE_R’nin ilk örneği ölçülünce zaten yeniden çizilebilir; o zaman eklenir. O güne kadar fişlere birer damla sıcak yapıştırıcı yeter (T).

**Neden sensör karta binmiyor?** Kart düz, sensörler ayrı yönlere bakıyor.

| Çift | Aradaki uzaklık | Bakış farkı |
|---|---|---|
| `F_P1` – `F_P2` | 8,5 cm | 20° |
| `R_P1` – `R_P2` | 6,2 cm | 18° |
| Yan ikili | 11,3 cm | 23° |

En yakını `R_P2`: ZONE_R’nin 2 cm yanında, 2,4 cm arkasında. Kablosu zaten 4,8 cm. Ortak zincir hattı ≈ 13 cm kısaltır (T); ama bir kopuk iki sensörü susturur ve dolu olan sensör kartına ikinci bir uç takımı ister.

## 5. Kablo kalanlar

| Kablo | Neden |
|---|---|
| `X1` | ZONE_F aracın ucunda, ayrı sökülen modülde |
| `U1`, `U2` | kamera hatları; önceki çalışmada incelendi |
| `X3L`, `X3R` | ANA KART ile yan kart arasında sol tarafta 4 cm var, içinden kablo kanalı geçiyor; sağda uzaklık çok daha büyük |
| `YL_LED`, `YR_LED` | zaten lehimli, 3,6 cm |
| `X4L`, `X4R` | yüzgeç paneller takıldıktan sonra dıştan oturuyor |
| `F_L1`, `R_L4` | ışık zinciri modülün **ucundan** başlıyor; o uç zaten lehimli |
| `F_E5` | IR tabancası hedefe bakar, sensörle aynı yerde değil |
| `K_GPS` | 4 cm; karta binerse anten düşürücülere yaklaşır |
| `J_BAT`, `J_ESC`, `M_A/B/C` | 20–29 A, titreşim; pil çıkar, ESC ve motor değişir |
| `J_BAL`, `J_NTC` | pil güvenliği. NTC’yi pilden ayırıp yuvaya koymak sıcaklığı düşük okutabilir: yapılmaz |
| `J_STEER`, `J_ESCS` | servonun ve ESC’nin kendi telleri |
| `J_HALL`, yan sensörler | tabloda 5 ve 7 |

**Yassı kabloya geçiş** hiçbir yerde kazandırmadı: bakılan parçalarda uç başına 0,5–1 A [K3]. Besleme taşıyan hatlar 1,1–3,4 A istiyor.

**Satın alırken bir ipucu:** motorun ve ESC’nin kendi telleri ≈ 16 cm’lik yolu birlikte kapatıyorsa ara kablo gerekmez, altı mermi fiş üçe iner. Hangi motor ve ESC alınacağı belli olmadığı için hesaba katılmadı [?].

## 6. Önceki çalışmanın kısa retleri doğru muydu?

| Ret | İkinci bakış |
|---|---|
| `H_FAN`: lehimlemek “fan değişimini zorlaştırır” | Lehim için doğru. Ama kartı tümden kaldırmak düşünülmemiş: fan yine fişle değişir |
| `X7`, `KP_LED`: “kaput 62° açılıyor” | `X7` için doğru, `KP_LED` için değil: o kapakla birlikte döner |
| `X5`: “ayrı sökülen modüllerde” | Eksik: `X2` ile aynı modüle gidiyor |
| Park sensörleri: “sensör ve ışık panel çizgisinde” | Kablo için doğru, fiş için eksik |
| `X1`, `X2`, `X3`, `X4`, güç kabloları | Doğru |
| `X9`: “burun paneli ayrı modül” | Yanlış çıktı: ZONE_F yukarı alınınca kablosuz oturdu ([burun-istif.md](burun-istif.md)) |

## 7. Senin kararın

1. Fan ve kaput kartı: kalktı.
2. **Arka modül şimdi mi, sonra mı?** Öneri: sonra. Araç önce bugünkü, ayrı ve basit şarj hattıyla yürüsün.

## 8. Doğrulanmayanlar

- Yeni fan ve kaput yolu modelde çizildi, çarpışma 0; gerçek kabloyla denenmedi. Arka modülün ve park sensörlerinin önerilen yolları çizilmedi. Fan fişi araç üstünde ANA KART’a takılacağı için el payı özellikle bakılmalı.
- Fan telinin boyu; LED başında kondansatör yeri; kaput ışığının kartsız davranışı.
- 14 uçlu `X2`’nin ZONE_R’ye sığması ve birleşik kablonun yayla payı (hareketli süspansiyonla ölçülmedi).
- Fiş gövdeleri modelde (T); Molex çizimleri açılmadı.

## 9. Kaynaklar

Arama alıntısından okundu; veri sayfalarının tamamı açılmadı.

| | |
|---|---|
| K1 | Yaylı pimde titreşimle anlık kopma: [Wikipedia](https://en.wikipedia.org/wiki/Pogo_pin), [Xinteng](https://www.xtpogopin.com/info/how-to-prevent-momentary-disconnection-in-pogo-103652350.html) (üretici yazısı) |
| K2 | Micro-Fit 3.0, 2–24 uç, en çok 5 A: [Molex belgesi, Jameco kopyası](https://www.jameco.com/Jameco/Products/ProdDS/1300304.pdf). Bazı satıcılar 8,5 A yazıyor; 5 A alındı |
| K3 | Yassı kablo fişi: 0,5 A, 20 takma ([Molex FD19](https://www.molex.com/content/dam/molex/molex-dot-com/en_us/pdf/datasheets/987651-8731.pdf)); 1,25 mm’lik 1 A, 30 takma ([Molex](https://www.molex.com/en-us/products/part-detail/39532165)). Titreşim değeri bulunamadı [?] |

Proje içi: [kablosuz-baglanti.md](kablosuz-baglanti.md), [fisler.md](fisler.md), [bolge-kartlari-sema.md](bolge-kartlari-sema.md), [guc-karti-sema.md](guc-karti-sema.md), [`montaj.json`](../assets/montaj.json).
