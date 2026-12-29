# Burun paneli ZONE_F’nin üstüne oturuyor

25 Aralık 2026. Karar: **iki kart 2 × 6 pimle, Raspberry Pi’nin üst kartı gibi birbirine geçer; `X9` kablosu kalktı.** ZONE_F’nin bütün kablo fişleri kartın altına, kablosunun geldiği kenara alındı. Hepsi bilgisayarda çizim ve hesaptır; hiçbir parça alınmadı, takılıp denenmedi.

![Önce ve sonra](burun-istif.jpg)

## Sığıyor mu

| Ölçü | Önce | Sonra |
|---|---|---|
| ZONE_F üst yüzü, zeminden | 33 mm | **78,5 mm** |
| Burun paneli | 18° eğik, ZONE_F’nin 6 cm üstünde, iki kolda | düz, 11,05 mm üstünde, üç dikmede |
| Panelin üst yüzü | 95–102 mm | 91,2 mm |

ZONE_F yatay ve eskisinden 2,5 mm önde. İki kart ön amortisör kulesinin önünde, burun kaputunun altındadır.

### Bakılan yollar

| Yol | Sonuç |
|---|---|
| ZONE_F yerinde kalsın, panel üstüne insin | iki kart arası ≈ 62 mm: bu boyda başlık yok; panel de çukurda kalır |
| Dik fişler üstte kalsın | fiş ve kablo kıvrımı 35–40 mm ister; panel araya giremez |
| Dik fişler altta | yer var (51 mm’nin ≈ 42’si) ama fişler görünmez, parmak düz giremez |
| Yatık fişler üstte, öne bakar | kablo burun kaputuna değer |
| **Yatık fişler altta, kenarda** | **seçildi:** üst yüz panele kalır, her fiş yandan çekilir |

### En dar yerler (modelden, burun kaputu kapalı)

| Nerede | Boşluk |
|---|---|
| Panel (vidası ve düğmesi dahil) – burun kaputu | **1,4 mm** (eskiden 2,1) |
| ZONE_F – ön kiriş (T0) | 2,7 mm |
| ZONE_F – amortisör kulesi | 6,0 mm |
| Panel – ön kiriş | 5,0 mm |
| USB-C ağzının önü | 53 mm |

Kaput açılırken yalnız uzaklaşır; direksiyon ve süspansiyon bu bölgeye girmez (hareket testi temiz).

## X9: başlık

| | ZONE_F | BURUN |
|---|---|---|
| Parça | Samtec `SSW-106-01-G-D`, dişi, 2 × 6, 2,54 mm | Samtec `TSW-106-07-G-D`, erkek |
| Yükseklik | gövde 8,51 mm (üretici çizimi) | yalıtkan 2,54 mm ([DigiKey](https://www.digikey.ca/en/products/detail/samtec-inc/TSW-106-07-G-D/1101271); üretici çizimi açılmadı) |

- **Kart arası 11,05 mm.** Dikme 11 mm (M2,5, dişi–dişi, hazır satılır): 0,05 mm fark pimde kalır.
- **Yük pimde değil dikmede:** üç M2,5 dikme. Yerleri simetrik değil, kart ters çevrilince ya da bir sıra kaydırılınca delikler tutmaz.
- **Ters takma:** 12. pim kesilir, 12. deliğe tıpa (Samtec `PK-06-N`) konur. Kart 180° dönerse 1. pim (3,3 V) tıpaya dayanır, takılmaz.

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `V3_F` | GND | `F_SDA` | `F_SCL` | GND | `PWR_BTN` | `BTN_LED` | GND | `USB_DP` | `USB_DN` | GND | anahtar |

- Toprak dört pim (kabloda birdi). USB çifti yan yana ve iki yanı topraklı. USB’nin ESD koruması eskisi gibi BURUN’da, USB-C’nin dibindedir.
- ESP32’nin pinleri değişmedi; yazılım aynı.

## ZONE_F’nin fişleri

Kart yeri mm: u sağdan sola 0–70, v önden arkaya 0–45. “Kaput” burun kaputudur.

| Fiş | Önce (u; v) | Şimdi (u; v) | Yüz ve yön | Önce kaput açıkken | Şimdi kaput açıkken |
|---|---|---|---|---|---|
| `X1` ana kablo | 39,5; 38 | 70; 24,5 | alt, sola | panelin altında, ulaşılmaz | ulaşılır |
| `F_L1` ön ışık | 16; 38 | 0; 23,4 | alt, sağa | panelin altında, ulaşılmaz | ulaşılır |
| `F_P1` ön sol dış (28 Aralık’ta `F_P1` + `F_P2` = `F_PL`, `F_P3` + `F_P4` = `F_PR`) | 58,5; 6,5 | 70; 10,9 | alt, sola | ulaşılır, fişler arasında dar | ulaşılır |
| `F_P2` ön sol iç | 47,7; 6,5 | 50,5; 0 | alt, öne | ulaşılır, dar | ulaşılır |
| `F_E5` IR tabancası | 35; 6,5 | 35; 0 | alt, öne | ulaşılır, dar | ulaşılır |
| `F_P3` ön sağ iç | 22,3; 6,5 | 19,5; 0 | alt, öne | ulaşılır, dar | ulaşılır |
| `F_P4` ön sağ dış | 11,5; 6,5 | 0; 11 | alt, sağa | ulaşılır, dar | ulaşılır |
| `X9` burun paneli | 58; 30,4 | 36,3; 31,3 | üst, başlık | panelin altında | kablo yok |

Eski yerler fişin ortası, yeniler ağzının ortasıdır. Ulaşma ölçüsü: fişin arkasında 20 mm’lik yer yukarıdan görünüyor mu (yedi fişte %92–100 açık) ve fiş kendi ekseninde engelsiz çekiliyor mu (yedisinde de evet).

- Aynı türden dört sensör fişi artık yan yana değil: P1 solda, P2 ve P3 önde, P4 sağda; her kablo kendi yanında. Adları alt yüzde fişin yanında, üst yüzde kartın kenarında yazar. Yine de aynı fiştir: P1 yerine P4 takılırsa zarar vermez, sensörler yer değiştirir.
- `F_E5` dört uçlu, `F_L1` ve `X1` başka ailedendir; karışmazlar.
- `F_EK`, `F_E1` ve `F_LID` (seçenek) alt yüzde, dik. `F_EK`’e zemin sensörü ve kızılötesi alıcının kablosu gider, öbür ikisi boş. Bunlara takmak için kart çıkarılmalı: burun paneli, sonra dört vida.

## Kablo

| | Önce | Sonra |
|---|---|---|
| `X1` | 22,6 cm | 18,2 cm |
| `F_L1` | 12,5 | 7,5 |
| `F_P1` / `F_P4` | 13,0 / 13,0 | 10,0 / 10,0 |
| `F_P2` / `F_P3` | 11,2 / 11,2 | 8,5 / 8,1 |
| `F_E5` | 12,0 | 10,1 |
| `X9` | 6,9 | yok |
| **Burundaki kablo** | **8 adet, 102,4 cm** | **7 adet, 72,4 cm** |

Kameranın USB kablosu `U1` ayrı: 49,2 → 48,9 cm. Hiçbir kablo başka fişin üstünden geçmiyor. Fanın yeni `X6` kablosu `X1`’e en yakın yerde 7,9 mm uzakta; kameranın `U1`’ine 23,8 mm, sensör ve ışık kablolarına daha uzak.

## Takma ve sökme

1. Tezgâhta üç dikme ZONE_F’ye alttan M2,5 × 5 ile bağlanır.
2. Kart ön taşıyıcının dört direğine üstten vidalanır, kısa kablolar kenardan takılır.
3. Ön modül iskelete vidalanır, `X1` soldan takılır.
4. Burun paneli yukarıdan indirilir, pimler sokete girer; üç M2,5 vida.

Paneli sökmek: burun kaputunu aç, üç vidayı çöz, düz yukarı çek. ZONE_F’yi sökmek: sonra altı fişi yana çek, dört vida.

## Bedeli

- Düz oturan panelde 17 mm’lik kare kod etiketine yer kalmadı; `M06` dizinden bulunur.
- Anten kenarı arkaya döndü ve amortisör kulesine 6 mm yaklaştı. Kule plastik değilse menzil düşer [?]: ilk örnekte ölçülmeli.
- Ön taşıyıcının üst köprüsü kalktı (kameranın çıkış yolu ile öndeki fişlerin arasına sığmadı). İki yanağı kamera braketi ve ZONE_F’nin vidaları bağlar; sağlamlık hesabı yapılmadı [?].
- Panel iki kart arasındaki havayı kapatır. Düşürücü panelin altında; sıcaklık ölçülmedi [?].
- Titreşimde pim teması ölçülmedi [?].
- BURUN çizildi ([modul-kartlari-sema.md](modul-kartlari-sema.md#burun)); üretilmedi, uzman gözü bekliyor. Arka sol dikme deliği kenara 1,5 mm düştüğü için kartın o köşesine 2,5 mm’lik kulak eklendi; 3D model de kulaklıdır.

## Kaynaklar

- [Samtec SSW çizimi](https://www.physics.utoronto.ca/~astummer/Archives/2013%20Triple%20Coil%20Driver/Docs/Samtec%20SSW%20data%20sheet.pdf) (üniversite arşivindeki kopya; siparişte güncel çizim istenecek)
- [TSW-106-07-G-D](https://www.masterelectronics.com/en/samtec/tsw10607gd-45028456.html) satıcı sayfası
- [11 mm M2,5 dikme örneği](https://www.pololu.com/product/1952) (bu örnek erkek–dişi; bize dişi–dişi gerekir)
- JST XH ve Nano-Fit: [fisler.md](fisler.md)
