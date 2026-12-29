# İlk günler: gerçek parçayla ne ölçülür, hangi sayı iyidir

İlk paket masada, elinde multimetre var. Bu belge sırayı, geçme sınırını ve “kalırsa ne yaparım”ı verir; ayrıntılı adım bağlantıdadır.

**Durum (28 Aralık 2026):** hiçbir adım gerçek parçayla yapılmadı, her şey benzetimde denendi. **(T)** = tahmin. “Sınır yok, ölç ve yaz” = belgelerde sayı yok; uydurma, yaz.

| Bölüm | Elinde ne olmalı | Ne kanıtlanır |
|---|---|---|
| [1. Masa A](#1-masa-a-sepet-1) | Sepet 1 ve Pi 5 | kartlar konuşuyor, Pi susunca gaz sinyali kesiliyor |
| [2. Masa A, güç](#2-masa-a-güç-sepet-a) | Sepet A, ayarlı kaynak | pil, 5 V ve direksiyon servosu sağlam |
| [3. Masa B](#3-masa-b-kendi-kartların) | kendi kartların | her kart tek başına güvenli |
| [4. Tekerler havada](#4-tekerler-havada) | şasi, motor, ESC (motor sürücüsü) | motor her kopmada duruyor |
| [5. Yerde ilk sürüş](#5-yerde-ilk-sürüş) | 4. bölümün hepsi geçmiş | hız ve durma yolu |

**İlk sürüş Masa B’yi beklemez:** hazır modüllerle 1 → 2 → 4 → 5 yapılır. Kendi kartların gelince 3’ü yap, sonra 4’ü **baştan** yinele.

## Henüz yapma

- Sepet 1 ile **pil, motor, ESC ve servo bağlama.** Bütün besleme USB’den gelir.
- 4. bölümün durma sınamaları geçmeden aracı yere indirme.
- **Kablosuz STOP’u açma:** gerçek kart ve düğmeyle masada, tekerler havadayken denenmedi ([kapışma](kapisma.md#7-ne-denendi)).
- **Alt ön bölmeyi takma:** önce motor ve ESC sıcaklık sensörü çalışacak ([koruma § 3](koruma.md#3-motor-ve-esc-sıcaklığı)).
- **İki korumayı açma:** `koruma.servo_akimi.takili` ve `koruma.kacak.acik` kapalı gelir, [6. bölümdeki](#6-yazılımın-beklediği-ölçümler) ölçümden sonra açılır.
- `can.offline_locks_drive` ve `park_sensors.timeout_locks_drive` kilitlerini kapatma. Sigortayı büyütme.
- Merdiven ya da masa kenarında sürme: düşme sensörü yok. Pili araçta şarj etme.

## Durma kuralları

- **Hemen kes:** duman, koku, ıslık, 60 °C’yi geçen parça, hücre alarmı, atan sigorta, tekrar tekrar açılan Pi ([ilk açılış](ilk-acilis.md#güvenlik), [ilk deneme](ilk-deneme.md#4-i̇lk-sürüş)).
- **Nasıl kesilir:** masada kaynağın düğmesi ya da USB. Hazır modüllü araçta **XT90-S** (renkli kulplu güç fişi). GÜÇ KARTI’lı araçta XT90-S yoktur; kesme düzeni yenileniyor, güncel hâli [fiziki ekler § 1](fiziki-ekler.md#1-acil-durdurma). O kartla motor döndürmeden önce hangi hareketle keseceğini orada oku ve motorsuz dene.
- **Kesmeyi kim tutar:** tekerler havadayken sen, elin XT90-S’de. Yerde iki kişi: biri kumandada ve STOP’ta, öbürü aracın yanında. Giden aracın fişine uzanma: önce STOP, durunca fiş.
- **Tekerler havada:** araç sehpada sabit, dört teker boşta; el, saç ve kablo uzakta.
- **LiPo (araç pili):** yalnız başındayken, yanmaz zeminde. Şişmiş, ezilmiş, delinmiş ya da bir hücresi 3,0 V’un altına inmiş pili kullanma, şarj etme. Pil bağlıyken lehim ve kablo işi yok.
- **LiPo bozulursa ne yapacağını başlamadan oku:** [ilk açılış, güvenlik](ilk-acilis.md#güvenlik). Alevde 112.
- **Günü bitir:** durma sınamalarından biri kalınca, bir parça ısı ya da koku yapınca, hücre alarmı çalınca, aynı adım iki kez kalınca ya da yorulunca. Kalan adımın üstüne yeni adım kurma.
- **Bitirirken:** Kapat → `sudo poweroff` → Pi’nin ışığı sönünce fişi çek → pili çıkar. Bir günden uzun bekleyecekse hücre başına 3,80–3,85 V ([bitirince](ilk-acilis.md#bitirince)).

## 1. Masa A: Sepet 1

Bağlantı ve komutlar: [masa denemesi](pi/bolge/masa-denemesi.md). A = ana kart, B = arka kart, C = ön kart. CAN, kartların konuştuğu iki tellik hattır.

| Sıra | Ne ölçülür | Nasıl | Geçme sınırı | Kalırsa |
|---|---|---|---|---|
| 1 | Paket | say; ESP32’de N8 ya da N8R2 yazmalı, iki USB girişi olmalı ([liste](alisveris-listesi.md#sepet-1-masa-denemesi-şimdi)) | 3 ESP32, 3 CAN modülü, 3 USB **veri** kablosu | N8R8 / N16R8 geldiyse geri gönder |
| 2 | ESP32’nin `5V` pini | USB takılı, `5V`–`GND` DC volt | 4,7–5 V | arkadaki “IN-OUT” köprüsüne bak; o pinden besleme alma |
| 3 | CAN modülünün direnci | tek tek, güçsüz, `CANH`–`CANL` | ≈ 120 Ω ya da çok yüksek; hangisiyse yaz | kısa devreyse modülü kullanma |
| 4 | A–B hattı, güç yok | `CANH`–`CANL` direnci; `3V3`–`GND` ve `5V`–`GND` kısa mı | ≈ 60 Ω; kısa devre yok | [direnç tablosu](pi/bolge/masa-denemesi.md#bağlantı); düzelmeden güç verme |
| 5 | Yükleme | yalnız bir kart takılı, `_ilk` yazılımı | `SUCCESS`; B `?` sorusuna `BATBOLGE R …` der, `fw` en az **0.5.0** | [BOOT / RST sırası](pi/bolge/masa-denemesi.md#yazılım-yükleme-mac) |
| 6 | Pi ↔ A | `masa_olcum.py kopru` | 300/300 cevap, %95’i < 10 ms, bozuk paket 0 | USB kablosunu değiştir, “USB” girişi mi bak |
| 7 | A ↔ B | `masa_olcum.py izle` | 3 sn içinde ikisi de `hazır`; `U-034` yok | `CTX` / `CRX`, `CANH` / `CANL`, ortak `GND`, 60 Ω |
| 8 | Telefon paneli | [5. deneme](pi/bolge/masa-denemesi.md#5-tanılama-ekranı) | `2/3 kart yanıt veriyor`, sürüş **kilitli** | kilitli değilse dur ve yaz: güvenlik hatasıdır |
| 9 | Kopan kart | B’nin beslemesini, sonra `CANH` telini çek | ≈ 1 sn’de `U-033`; takınca 5 sn içinde gider | gevşek tel, sonlandırma direnci |
| 10 | Işık ve hat yükü | `renk --piksel 12`, sonra `yuk` | renkler doğru; yük ≈ %34, en az 28 kare/sn, hata 0 | `DIN` yönü, `5V`, ortak `GND` |
| 11 | Gaz sinyalinin gecikmesi | [8. deneme](pi/bolge/masa-denemesi.md#8-gaz-komutundan-darbeye-gecikme), ESC yok | işleme < 5 ms, en uzun < 25 ms | önce `--yuk` olmadan yinele |
| 12 | **Pi susunca gaz** | aynı komutun son iki satırı | nötr 280–350 ms, sinyal kesik 580–650 ms | motor hiç bağlanmaz; sonucu sakla |
| 13 | Üçüncü kart | A modülünün 120 Ω’unu sök, C’yi ekle, 7 ve 9’u yinele | ≈ 60 Ω; `3/3 kart`; C kopunca `U-031` ve kilit | ≈ 40 Ω: A’nın direnci hâlâ takılı |

Hepsi geçince Sepet A verilir; servo ve pil şasi kararını bekler ([liste](alisveris-listesi.md#sepet-a-masa-denemesi-geçince)).

## 2. Masa A, güç: Sepet A

Motor yok. İlk elektrik pille değil **akım sınırlı kaynakla** verilir.

| Sıra | Ne ölçülür | Nasıl | Geçme sınırı | Kalırsa |
|---|---|---|---|---|
| 1 | Pil | denge fişinden üç hücre ([ilk deneme](ilk-deneme.md#1-parça-geldikçe)) | fark ≤ 0,03 V, her biri ≥ 3,6 V (T); şişlik yok | kullanma, satıcıya yaz |
| 2 | İlk beş şarj | araç dışında, LiPo çantasında, başında | ≤ 1 A (sonra ≤ 3 A); hiçbir hücre 4,25 V’u geçmez ([şarj](elektrik/guc-ve-sarj.md#şarj)) | fişi çek, pili dışarı al |
| 3 | 5 V düşürücü, boşta | kaynak 12,0 V / 0,5 A; Pi bağlı değil ([adım 3](ilk-acilis.md#3-güç-kolunu-akım-sınırlı-kaynakla-dene)) | akım < 0,1 A; çıkış 5,0–5,2 V, yönü doğru | kaynağı kapat, kısa devre ara. Pi’yi bağlama |
| 4 | Pi düşürücüden | sınır 3 A; `vcgencmd get_throttled` | ≈ 0,4–1,3 A (T); `0x0` | kablo ya da düşürücü yetmiyor |
| 5 | Düşürücü yükte | işlemci tam yük, kamera açık, 30 dk ([ilk deneme](ilk-deneme.md#2-masada-motor-ve-pil-yok)) | Pi’de ≥ 4,9 V, `0x0`, modül ≤ 60 °C | başka düşürücü seç |
| 6 | Servo hareketi | test cihazı, 1100–1900 µs, kol takılı değil | takılma ve vınlama yok | değiştir |
| 7 | Servo akımı ([koruma § 5](koruma.md#5-direksiyon)) | kaynağı **5,4 V / 3 A** yap (kendi kartının servo gerilimi); dururken, dönerken, kolu tutarken en çok 1 sn (T) | durma 4–5 mA (kılavuz); dönme: sınır yok, ölç ve yaz; kilitli ≈ 2,0–2,35 A (hesap) | ısınıyorsa hemen bırak; sayıları [6. bölüme](#6-yazılımın-beklediği-ölçümler) taşı |
| 8 | Kamera gecikmesi | [ağır çekim yöntemi](on-cift-kamera.md#gecikme), 20 karenin ortancası | ≤ 100 ms iyi, ≤ 150 ms olur | üstündeyse telefondan bakarak sürme |
| 9 | Dört kamera, kamera modülünde | [kamera modülü](kamera-modulu.md#masada-denenecekler), 1–4 ve 8–9; parçaları Sepet D’de | dördü 10 dk akar; kamera başına ≤ 0,5 A; gecikme 8. satırdaki gibi | modülün **kartı ısmarlanmaz**; kare küçültülür ya da yedek karta dönülür |
| 10 | Ağ kablosunu çek, tak | 9 sürerken, motor bağlı değil, kamera ekranı açık | 0,5 saniyede görüntü ve gaz kesilir; takınca görüntü kendiliğinden döner | kamera ekranından sürme |

## 3. Masa B: kendi kartların

**Ana kart ve güç kartı şu an yeniden çiziliyor.** Bacak numarası ve gerilim için elindeki sürümün belgesini aç, buradan ezberleme. Her kart tek başına, motor bağlı olmadan. Belge ile kart uyuşmuyorsa enerji verme. Kart sınamasında ısı sınırı o satırınkidir; 60 °C kuralı hazır modüllü araç içindir.

| Sıra | Ne ölçülür | Nasıl | Geçme sınırı | Kalırsa |
|---|---|---|---|---|
| 1 | Kart, elektriksiz | gözle bak; besleme ile `GND` arası direnç | kısa devre yok | enerji verme, fotoğrafla, üreticiye sor |
| 2 | ZONE_R, sonra ZONE_F | akım sınırlı kaynak ([§ 8](elektrik/bolge-kartlari-sema.md#8-siparişten-önce)); sonra ışık ve CAN | 5,1 V ve 3,3 V. Pay yazılı değil: ölç ve yaz | dur; öbür kartı ısmarlama |
| 3 | ZONE_F ısısı | 6 A, 10 dk, ısı ölçer | hesap: havadan ≈ 60 °C sıcak (T). Sınır yok, ölç ve yaz | hesabı aşıyorsa yükü kes, kartı kullanma |
| 4 | GÜÇ KARTI | [ilk açılış planı](elektrik/guc-karti-sema.md#7-i̇lk-açılış-planı), 0’dan 15’e; pil ancak 11. adımda | her satırın kendi sınırı | bir satır tutmazsa dur, sonrakine geçme |
| 5 | GÜÇ KARTI, sıcak diyot | D8’i 85 °C’ye ısıt, `CHG_PRESENT_N`’i ölç (yapılacaklar) | 2,5 V’un altına inmez | araca takma: sürerken ESC kesilir |
| 6 | ANA KART | [şema](elektrik/ana-kart-sema.md#4-güvenli-durum); kendi ilk açılış adımları **henüz yazılmadı** | gaz çıkışı ESP32 yokken 0 V | adımlar yazılmadan enerji verme |
| 7 | Motor bölge kartı | sensör yerine direnç tak ([koruma, masada](koruma.md#masada-ilk-deneme)) | 10 kΩ → 25 ± 1 °C; tel çekilince “okunmuyor” | alt ön bölme takılmaz |
| 8 | Pi şeridi | 4 A, 30 dk ([açık kalanlar](elektrik/pi-seridi-sema.md#9-açık-kalanlar)) | Pi’ye 5,0–5,2 V; başlık en çok 20 °C ısınır | eski USB’li kurulumda kal |
| 9 | Kablolar | takmadan önce [test kutusu](kablo-testi.md#kullanımı) ya da multimetre; iki uç da sökük, **pil ucu kutuya girmez** | “Bağlantılar doğru”, 10 sn sallayınca da | kabloyu yeniden yap |
| 10 | Kablosuz STOP | gerçek kart ve düğme; önce motorsuz, sonra tekerler havada ([kapışma](kapisma.md#7-ne-denendi)) | her basışta sürüş kilitlenir; gecikme ve menzil: sınır yok, ölç ve yaz | kapalı kalır |

GÜÇ KARTI okununca: `koruma.guc_karti: true`. Servo ve kaçak akımını o kartla yeniden ölç (6. bölüm).

## 4. Tekerler havada

Araç sehpada, elin kesmede. Pinyon (motorun küçük dişlisi) 6. adıma kadar **sökük**. Önce [ilk deneme kipi](ilk-acilis.md#4-i̇lk-deneme-kipini-aç): gaz en çok %12. Satırda bağlantı yoksa sınır [ilk açılış, B](ilk-acilis.md#b-sehpada-tekerler-havada) ya da [ilk deneme § 3](ilk-deneme.md#3-tekerler-havada)’tendir; ikisi ayrışınca sıkı olan yazıldı.

| Sıra | Ne ölçülür | Nasıl | Geçme sınırı | Kalırsa |
|---|---|---|---|---|
| 1 | Öz denetim | `zifyr.py --check` | üç kart ✓, `sürüş kilidi: yok`, döngü < 110 ms | döngü uzunsa GPIO 14 ve 15’in 4,7 kΩ dirençleri |
| 2 | Gaz teli, ESC bağlı değil | `RST` basılıyken ölç ([§ 6](elektrik/ana-kart-sema.md#tekerler-havada-her-biri-geçmeden-sürme)) | gaz hattı 0 V, `GPIO 47` ≈ 3,3 V | 10 kΩ dirençlere bak; ESC’yi bağlama |
| 3 | ESC’nin servo beslemesi | servo **bağlı değilken** kırmızı–siyah ([adım 5](ilk-acilis.md#5-esc-beslemesini-ölç-sonra-servoyu-bağla)) | 5,8–6,2 V | ≈ 7,4 V: servoyu bağlama, ESC ayarını 6,0 V yap |
| 4 | Direksiyon ortası | `zifyr.py --olc direksiyon` | düz; kaydırma ≤ 60 µs; iki uçta dayanma yok | kolu bir diş kaydır; vınlarsa hemen çık |
| 5 | ESC’ye gazı öğretme | [adım 7](ilk-acilis.md#7-escye-gazı-öğret), kip “ileri / fren / geri” | her değer onaylanır; bırakınca motor durur | pili çıkar, baştan yap |
| 6 | **Üç durma sınaması** | pinyonu tak; düşük gazda `RST`, USB, ESC sinyal teli; ikişer kez, videoyla | motor ≤ 0,6 sn’de durur, kendiliğinden kalkmaz | **araç yere inmez:** ESC ayarı, olmazsa [nötr darbe üreteci](eksik-donanim.md#6-bağımsız-nötr-darbe-üreteci) |
| 7 | Telefonun Wi-Fi’ını kapat | gaz basılıyken | 0,5 sn’de durur, geri gelince kalkmaz | yere inmez |
| 8 | Oyun kolunu kapat | gaz basılıyken | hedef ≤ 0,6 sn; yazılımın üst sınırı 2 sn | 2 sn’yi geçerse yere inmez; 0,6–2 sn arasıysa kolla sürme, telefonla sür |
| 9 | Ön, sonra arka kartı kes | beslemesini çek | ≈ 1 sn’de durur | yere inmez |
| 10 | STOP, sonra güç fişi | STOP’a iki kez bas; XT90-S’yi çek | kilitli kalır; fişte her şey söner | yere inmez |
| 11 | Donan görüntü | telefonda kamera ekranıyla sürerken yayını kes ([FPV](fpv.md#sırası)) | gaz 0,5 sn’de kesilir | kameradan bakarak sürme |
| 12 | Hareket sensörünün yönü (GY-521 takılıysa) | [6. bölümdeki](#hareket-sensörünün-yönü) dört hareket | dört işaret de doğru | modülü doğru yöne çevir |
| 13 | Savrulma düzeltmesinin yönü | ilk kez burada aç; sehpa döner tablada, tekerler ≥ 0,8 m/sn dönerken **tablayı** sola çevir, araca dokunma | teker **sağa** (ters yöne) kırılır | kapalı bırak |
| 14 | En düşük gaz | gazı azar azar ver | sınır yok, ölç ve yaz | – |
| 15 | Isı | 10 dk düşük gaz; fişler, teller, motor, ESC | elle tutulur; fişte artış ≤ 30 °C, hiçbir parça > 60 °C | lehimi ve tel kesitini düzelt |

**Yalnız kendi kartlarınla, ek olarak:** motor kartının kablosunu çek → gaz sıfırlanır. Motor sıcaklık sensörünün telini çek → 2 sn sonra güç %30’a iner. Teker elle dönerken `sudo poweroff` → güç ancak teker durunca kesilir ([koruma § 10](koruma.md#10-gerçek-donanımla-kapanacaklar)). Servo koruması açıldıktan sonra servo fişini çekip direksiyonu çevir → araç durur, `C-010` yazar.

## 5. Yerde ilk sürüş

Boş, düz, kuru, kapalı alan, en az 20 × 10 m; çocuk ve hayvan yok; iki kişi. **Araç engel görmez.** Hücre alarmı 3,5 V’a ayarlı, denge fişinde: pilin bittiğini yalnız o söyler. Sınırlar: [ilk açılış, C](ilk-acilis.md#c-yerde), [ilk deneme § 4](ilk-deneme.md#4-i̇lk-sürüş).

| Sıra | Ne ölçülür | Nasıl | Geçme sınırı | Kalırsa |
|---|---|---|---|---|
| 1 | İlk 5 m | gaz ver, 5 m git, bırak; üç kez | en çok ≈ 1,1 m/sn (13 diş, %12, hesap) | hızlıysa `ilk_deneme.ileri` 0,08; hiç kalkmıyorsa en çok 0,15 |
| 2 | Kumandayı bilerek kapat | önü boşken | araç durur | **deneme biter** |
| 3 | 5 dk sekiz çiz | sonra pil, motor, ESC, fişler | hiçbiri > 60 °C | soğumadan, neden bulunmadan sürme |
| 4 | Tam gaz hızı | 10 m, iki ayrı gazla ([hesap](ilk-acilis.md#10-ölç-ve-yaz)) | üç ölçüm ≤ %15 ayrılır; hesap 13 dişte ≈ 9,5 m/sn | hesabın altındaysa hesabı yaz |
| 5 | Gazsız durma yolu | sabit hızdan bırak, çizgiden ölç | sınır yok, ölç ve yaz; en kötüsü geçerli | – |
| 6 | Fren yolu | sabit hızdan tam fren, **beş** kez | sınır yok, ölç ve yaz; en kötüsü geçerli | çekiyor ya da savruluyorsa gazı düşür |
| 7 | Bağlantı menzili ([koruma § 1](koruma.md#1-bağlantı)) | yanında ikinci kişiyle, yavaşça uzaklaş | 250 ms üstünde güç ≤ %30, 400 ms üstünde ≤ %15 (T) | o uzaklığı yaz, geçme |
| 8 | Rampada geri | hafif eğim, %12 gaz | sınır yok, ölç ve yaz | gaz sınırını yükseltme, yaz |
| 9 | Sürüş sonu pil | üç hücre | fark ≤ 0,03 V; hiçbiri < 3,5 V | dengeli şarj; yinelerse pili ayır |

Hız 1’in üstüne ancak 4, 5 ve 6 yazılınca çık. İlk deneme kipinden çıkmanın üç koşulu: [ilk açılış § 11](ilk-acilis.md#11-i̇lk-deneme-kipinden-çıkmak).

## 6. Yazılımın beklediği ölçümler

Araca ait ayarlar `pi/araclar/zifyr.json` dosyasındadır. Önce yedek al; değiştirince sunucuyu yeniden başlat.

| Ölçüm | Nereye | Kural |
|---|---|---|
| Servo: dönerken görülen en düşük ve en yüksek akım | `koruma.servo_akimi.yanit_a` (bugün 0,04 A, T) | duran servonun üstünde, dönenin en düşüğünün altında |
| Servo: kolu tutunca kilitli akım | `koruma.servo_akimi.sikisma_a` (bugün 1,7 A, T) | dönüşün en yükseğinin üstünde, kilitli akımın **altında**; yoksa koruma hiç çalışmaz |
| İkisi GÜÇ KARTI’yla da doğrulanınca | `koruma.servo_akimi.takili: true` | ancak o zaman; servo arızasında durmayı da açar |
| Sürüş kapalı, bütün ışıklar ve fanlar açık: pilden en yüksek akım | `koruma.kacak.acik: true` | olağan ≈ 5,5 A, en kötü 18,8 A (hesap). 20 A’e yaklaşıyorsa **açma**. `esik_a` 25, `esik_hiz_a` 20 kalır |
| ESC sinyal kesilince kaç saniyede duruyor | yazılım ayarı yok | ≤ 0,6 sn değilse nötr darbe üreteci gerekir |
| ESC pil takılınca kendiliğinden açılıyor mu | `esc_ac`: kendisi açılıyorsa ya da düğmesine sen basıyorsan `"elle"`; güç kartında röle takılıysa `"role"` | açılıyorsa güç kartına düğme rölesi dizilmez |
| Dört kamera birlikte akıyor mu | Pi’de `camera: "ag"`; modülde `giris` (`ls /dev/v4l/by-path` yolu) | akmıyorsa modülün kart siparişi durur |
| Direksiyon ortası | `steer_center_us` | `--olc direksiyon` yazar |
| Tam gaz hızı | `geometry.v_full_mps` | `--yaz v_full_mps=…`; yüksek değer güvenli taraftır |
| Gazsız yavaşlama | `assist.coast_mps2` | hız² ÷ (2 × durma yolu), en küçüğü; `--yaz` |
| Fren | `assist.esc_brake_mps2` | hız² ÷ (2 × fren yolu) ÷ fren gücü, beş ölçümün en küçüğü; `--yaz` |
| Sürüş titreşimi ve yanlış “çarpma” kaydı | `hareket.carpma` | önce yaz; eşiği tek sürüşe bakıp yükseltme |
| Ölçerle ekranın motor sıcaklığı farkı | `koruma.isi.motor.takili`, `koruma.isi.esc.takili` | fark ≤ 5 °C ise sensör iyi değiyor |

### Hareket sensörünün yönü

Yazılımda düzeltme ayarı yok: modül doğru takılır (X burna, Y sola, Z yukarı). Ters takılırsa araç kendini devrik sanır ve motoru keser ([konum ve hareket](konum-ve-hareket.md#yalnız-gerçek-araçla-ayarlanacaklar)). [Zifyr Tanı](tani.md) ekranında bak:

| Hareket | Görmen gereken |
|---|---|
| düz dururken | dikey ivme ≈ +1 g |
| burnu yukarı kaldır | ileri ivme **artı** |
| sağa yatır (sol yan yukarı) | yanal ivme **artı** |
| üstten bakınca sola çevir | dönme hızı **artı** |

## 7. Aletler ve eksikler

| Alet | Ne zaman | Not |
|---|---|---|
| Multimetre, havya, lehim | Masa A, **şart** | Sepet 1’in alet tablosunda (28 Aralık’ta eklendi) |
| Pi 5, adaptörü, ≥ 32 GB kart; iki telefon adaptörü (5 V, ≥ 1 A) | Masa A, **şart** | evdekiler olur |
| 4,7 kΩ direnç, 2 adet | ilk `--check` | Sepet 1’de; hareket sensörü takılı değilken GPIO 14 ve 15 için ([§ 6](elektrik/ana-kart-sema.md#6-hazır-modüllerle-ilk-deneme)) |
| Akım sınırlı ayarlı kaynak, 0–30 V / 5 A | 2. bölümden önce, **şart** | [neden](eksik-donanim.md#3-akım-sınırlı-masa-kaynağı-ve-ölçü-aletleri) |
| Isı ölçer | 2. bölüm | 60 °C sınırı elle anlaşılmaz |
| LiPo çantası, kum kovası, kuru kimyevi tozlu söndürücü, gözlük | pil gelmeden, **şart** | Sepet A ve A2 |
| Tamponlu sehpa, şerit metre, ağır çekim yapan telefon | 4 ve 5 | sehpa tahta takozla olur |
| DC ölçen pens ampermetre | motor akımı | multimetreyle 10 A’in üstünü ölçme |
| Kamera modülü, SD kart, ağ kablosu | kamera denemesi | Sepet D |
| Osiloskop, 10 Ω 50 W direnç | GÜÇ KARTI | ödünç yeter |

## 8. Kayıt

Yazdır ya da kopyala. Boş kutu “geçti” sayılmaz.

| Tarih | Bölüm ve sıra | Ölçülen (birimiyle) | Sınır | Geçti / kaldı | Ne yaptım, not |
|---|---|---|---|---|---|
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
