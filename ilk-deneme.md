# İlk deneme: siparişten ilk sürüşe

Amaç, özel baskı devreleri beklemeden aracı hazır modüllerle **güvenle** ilk kez sürmek. Hiçbir adım henüz yapılmadı; sayılar hesap ya da ürün sayfasıdır, (T) = tahmin.

| Konu | Belge |
|---|---|
| Ne alınacak, durum ve fiyat | [`alisveris-listesi.md`](alisveris-listesi.md) |
| Kart, CAN ve gecikme denemeleri | [`pi/bolge/masa-denemesi.md`](pi/bolge/masa-denemesi.md) |
| Elektrik verme adımları | [`ilk-acilis.md`](ilk-acilis.md) |
| Hangi pin nereye | [`elektrik/ana-kart-sema.md`](elektrik/ana-kart-sema.md) |

## İlk deneme aracı

| Var | Ertelendi |
|---|---|
| Şasi, motor, ESC, direksiyon servosu | Gövde, iskelet, yüzgeçler (deneme tepsisi yeter) |
| Pi 5, oyun kolu, bir USB kamera | GÜÇ KARTI, ANA KART, ZONE_F, ZONE_R baskı devreleri |
| 3 hazır ESP32-S3 + 3 CAN modülü (ön, ana, arka) | 12 park sensörü; asistan engel **görmez** |
| 74HCT125: servo ve ESC sinyali, `DRIVE_EN` ile kesilir | 288 LED (yalnız 8’li şerit), GPS, IMU, hall |
| 3S LiPo, 60 A ana sigorta, sökülebilir güç fişi | Araçta şarj portu: pil **sökülüp** şarj edilir |
| Hücre alarmı | Akım ve hücre ölçümü (INA226, ADS1115) |

Park sensörü daha takılmadığı için (profilde takılı yazar, yani susuyor sayılır) normal kipte sürüş kilitlidir. Bu araç yalnız **ilk deneme kipiyle** sürülür (`config.json` → `ilk_deneme.acik`): gaz %12, turbo ve asistan yok ([`ilk-acilis.md`](ilk-acilis.md)). `can.offline_locks_drive` **kapatılmaz**: üçüncü ESP32 bunun için alınır.

## Güç yolu ve akım

```mermaid
flowchart LR
  PIL[3S LiPo, XT60] --> F60[60 A MIDI<br>pile en çok 10 cm] --> K[XT90-S<br>elle çekilir] --> P((dağıtım))
  P -->|12 AWG| ESC --> M[Motor]
  ESC -->|BEC 6 V| S[Servo]
  P --> F5[5 A bıçak] --> D[HCW-P715, 5 V] -->|USB-C| PI[Pi 5] -->|USB| E[3 × ESP32]
```

| Kol | Olağan (T) | En kötü | Sınır | Pay |
|---|---|---|---|---|
| Pi 5 + kamera + 3 ESP32, 5 V | 2,6 A (13 W) | 4,45 A (Pi 4,0 + 3 × 0,15) | HCW-P715 en çok 5 A | %89: **sınırda**, ısısı ölçülür |
| Aynı yük pilden (%88 verim (T)) | 1,3 A | 2,6 A (9,9 V’ta) | 5 A sigorta | %52 |
| Servo kilitli, 6 V | < 1 A | ≈ 2,5 A | BEC 6 A sürekli | %42 |
| Servo pilden (%85 (T)) | < 0,5 A | 1,8 A | ESC üstünden | |
| Motor | 8 A | 20 A sürekli, ≈ 100 A ≤ 2 sn | ESC 150 A, sigorta 60 A | |
| **Pil toplamı** | **≈ 10 A** | **≈ 24 A sürekli** | 60 A sigorta | %41 |

Süre: 5,4 Ah’in %80’iyle olağan yükte ≈ 27 dk, 20 A motorla ≈ 12 dk (T).

- Servo **ESC’nin BEC’inden** beslenir, Pi’nin düşürücüsünden değil. Servo takılmadan BEC’te **6,0 V** ölç: 7,4 V ayarı servonun 6,8 V sınırını aşar.
- BEC’in kırmızı teli Pi’ye, ESP32’ye ve 5 V hattına değmez. Yalnız eksiler ortaktır ve dağıtım noktasında birleşir.
- Sigorta atarsa büyütme; nedenini bul. 100 A tepe sigortayı attırabilir [?].

### Şart olan güvenlik

- [ ] 60 A ana sigorta, pilin artı ucunda, en çok 10 cm tel.
- [ ] XT90-S fişi aracın üstünde, tek elle çekilebilir, renkli kulplu. Aracın **acil kapatması** budur.
- [ ] Hücre alarmı denge fişinde, 3,5 V’a ayarlı.
- [ ] Şarj: LiPo çantasında, yanmaz zeminde, başında durarak. İlk beş şarj ≤ 1 A, sonra ≤ 3 A.
- [ ] Yakında kum kovası ve kuru kimyevi tozlu söndürücü. Şişen ya da ezilen pil kullanılmaz, açık havaya alınır.
- [ ] Pil takılıyken lehim ve kablo işi yok.

## Sıra

### 0. Sipariş

1. Pil denge fişi ve şasi sorularını gönder (metinler alışveriş listesinde).
2. Önce Sepet 1’i ver (masa denemesi). Geçince Sepet A’yı ver. Pinyon, motor ve ESC şasi kararını bekler.

### 1. Parça geldikçe

| Gelen | Hemen yapılacak | Geçerse |
|---|---|---|
| ESP32-S3 | Pin yazılarını DevKitC-1 ile karşılaştır, `5V` pininde gerilimi ölç | masa denemesi 1–2 |
| CAN modülleri | `CANH`–`CANL` direncini ölç. Üç kartta yalnız uçtakilerde 120 Ω kalır | masa denemesi 3–8 |
| Pil | Üç hücreyi ölç: fark ≤ 0,03 V, her biri ≥ 3,6 V (T). Denge fişi JST-XH 4 pim mi | ilk şarj |
| Düşürücü | Pi’siz 5,0–5,2 V, artı / eksi yönü | yük denemesi |
| Servo | Test cihazıyla 1100–1900 µs, vınlama yok | direksiyona tak |
| Şasi | Aks aralığı, iz, lastik çapı, ana dişli modülü, motor mili | pinyon siparişi |
| ESC + motor | XT60 lehimi, BEC ölçümü | 3. bölüm |

### 2. Masada (motor ve pil yok)

1. [Masa denemesinin](pi/bolge/masa-denemesi.md) adımları.
2. **Düşürücü yük denemesi:** Pi 5’i düşürücüden besle, işlemciyi 30 dk tam yükte çalıştır, kamera açık. `vcgencmd get_throttled` `0x0` kalmalı, Pi’deki gerilim ≥ 4,9 V, modül ısısı ≤ 60 °C.
3. Kamerayı aracın ön yüksekliğine koy: gündüz, gece, füme malzemenin arkasında birer görüntü al.

### 3. Tekerler havada

Araç sehpada, pinyon **motordan sökülü** başlar. Elektrik verme sırası `ilk-acilis.md`’de. Bu aşamadan geçmek için:

- [ ] Kumanda kapatılınca, Pi’nin USB’si çekilince ve ESP32 sıfırlanınca motor kendiliğinden durur (≤ 0,6 sn). Pi’ye bağlı oyun kolunda yazılımın sınırı 2 sn: 0,6 sn’yi aşan kolla sürme, telefonla sür.
- [ ] XT90-S çekilince her şey söner.
- [ ] ESC’nin bağlantı kesilince verdiği tepki görüldü; “ileri / geri, frenli” kipte.
- [ ] Direksiyon iki uçta mekanik sınıra dayanmıyor.
- [ ] 10 dk düşük gazda hiçbir fiş ve tel elle tutulamayacak kadar ısınmıyor.

### 4. İlk sürüş

Boş, düz, kuru, kapalı bir alan; en az 20 × 10 m, çocuk ve hayvan yok. İki kişi: biri kumandada, biri aracın yanında. Bu araç **engel görmez**.

1. İlk deneme kipi (gaz %12), yürüyüş hızı, 5 m düz git ve dur. Üç kez.
2. Kumandayı bilerek kapat: araç durmalı. Durmazsa deneme biter.
3. Sekiz çiz, 5 dk. Dur, bütün fişleri, motoru ve ESC’yi ölç.
4. 10 m işaretli düz yolda hız ölç, telefonla çek. Sonra frenleme mesafesini ölç.
5. Hız 1’in üstüne ancak hız ve fren değerleri yazılınca çık.

**Hemen dur:** hücre alarmı, yanık kokusu, 60 °C’yi geçen pil ya da motor (T), tekrar eden Pi yeniden başlatması, sigorta atması.

## Hangi ölçüm hangi kararı açar

| Ölçüm | Sonuç | Karar |
|---|---|---|
| ESC pile takılınca kendiliğinden açılıyor mu | evet | Güç kartındaki düğme rölesi dizilmez |
| | hayır | Röle kalır; bu denemede düğmeye elle basılır |
| Düşürücü 30 dk yük | geçti | Aynı modül tam araca aday; en kötü yük ayrıca denenir |
| | kaldı | Pololu 5572 sınıfı, ANA KART yerleşimi güncellenir |
| Fiş ve sigorta ısısı, 10 dk sürüş | artış ≤ 30 °C | GÜÇ KARTI siparişinin ısı koşulu desteklenir |
| | daha fazla | Lehim ve tel kesiti düzeltilir, kart bekler |
| Gerçek tam gaz hızı | ölçülen değer | `geometry.v_full_mps`; 8’den büyükse eski değerle asistan açılmaz |
| Fren ivmesi, 5 ölçümün en kötüsü | ölçülen değer | `assist.esc_brake_mps2` |
| Pil akımı (ölçü kelepçesi) | sürekli ≤ 20 A | F0 60 A kalır |
| | tepe sigortayı attırıyor | ESC akım / gaz sınırı düşer, sigorta büyümez |
| Kamera açısı ve gece görüntüsü | yeterli | ikinci kamera alınır |
| Tek park sensörünün en yakın ve en uzak mesafesi | ≈ 24–150 cm’de her seferinde yankı | 12’lik sensör siparişi |
| | tutmuyor | sensör ya da sürücü değişir, ZONE kartları bekler |
| Aks aralığı, iz, direk yerleri | modelle aynı | iskelet ve gövde baskısı başlar |

Kart siparişi sırası: ZONE_R, ZONE_F, GÜÇ KARTI, en son ANA KART. Yurt dışından alınacaksa hepsi tek koliye toplanır ([gümrük](alisveris-listesi.md#gümrük-2026)).
