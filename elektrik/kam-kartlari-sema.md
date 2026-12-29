# Kamera fiş kartı ve yuva kartı

29 Aralık 2026. Sade kablo düzeninin üç küçük kartı. **KiCad denetimi 0 hata; hiçbiri üretilmedi, ölçülmedi. Uzman bakmadan ve modül masada denenmeden sipariş edilmez.** (T) = tahmin.

| Kart | Ölçü (mm) | Kat | İş |
|---|---|---|---|
| KAM_FIS | 34 × 36 × 1,6 | 4 | 12 V → 5,19 V, sağ ve arka kamera, yuva kartına kablo, modüle teller ([ön](modul/kicad/kam_fis_on.png), [arka](modul/kicad/kam_fis_arka.png)) |
| KAM_YUVA, taban | 28,7 × 27 × 1,6 | 4 | ön ve sol kameranın akım sınırlı anahtarı ([ön](modul/kicad/kam_yuva_on.png), [arka](modul/kicad/kam_yuva_arka.png)) |
| KAM_UST | 14,8 × 11,8 × 1,6 | 4 | tabanın üstünde iki dik yuva ([ön](modul/kicad/kam_ust_on.png), [arka](modul/kicad/kam_ust_arka.png)) |

Kaynak [`modul/kam_devre.py`](modul/kam_devre.py), yerleşim `modul/kicad/modul_yer.py`, bakır `modul_bakir.py`, sınama `test_modul_kart_pcb.py`. İç 1 kesintisiz GND; USB çiftleri yalnız dış yüzde.

## Fişler

| Fiş | Kart | Gözler |
|---|---|---|
| `K_PI`, Micro-Fit 43650-0200 | KAM_FIS | 1 12 V, 2 GND |
| `K_SAG`, `K_ARKA`, Nano-Fit 1×4 | KAM_FIS | 1 D+, 2 D−, 3 GND, 4 5 V |
| `K_ON`, `K_SOL`, Nano-Fit 1×4 | KAM_UST | aynı |
| `K_KAM`, Nano-Fit 2×4 | KAM_FIS ↔ KAM_YUVA | 1 ön D−, 2 GND, 3 5 V, 4 sol D+, 5 ön D+, 6 GND, 7 5 V, 8 sol D− |
| `J_KAMB`, 11 delik | KAM_FIS → modül | 1 5 V, 2–3 GND, 4–5 ön D+ D−, 6–7 sol D+ D−, 8–9 sağ D+ D−, **10–11 arka D− D+** |

- `K_KAM`’ın sırası değişti: her çiftin iki teli üst üste gelir, iki çiftin arasında 5 V ve toprak durur.
- `J_KAMB` modülün başlığına **geçmez**, kısa tellerle bağlanır. Bulunan kaynaklara göre Orange Pi Zero 3’ün 13’lü başlığında yalnız iki USB hattı var; öbür ikisi USB-A ve USB-C yuvasındadır. Kaynaklar: [CNX Software](https://www.cnx-software.com/2023/07/03/orange-pi-zero-3-allwinner-h618-sbc-ships-with-up-to-4gb-ram/), [çekirdek yaması](https://patchew.org/linux/20230804170856.1237202-4-andre.przywara@arm.com/mbox); üreticinin şeması okunmadı.
- **Bu yüzden 11 telin hepsi başlığa gitmez:** iki kameranın D+ ve D− teli başlığa, üçüncününki USB-A’ya, dördüncününki USB-C’ye gider. Hangi kameranın nereye gideceği seçilmedi. USB-C’nin kamerayı sürebildiği, o sırada modülün başlıktan beslenebildiği denenmedi. Modül elde ölçülmeden tel lehimlenmez.
- Taban ile üst kart arasında sekiz adet 15 mm tel var; aynı numara aynı numaranın tam üstündedir.

## Besleme

Düşürücü [kamera kartındakinin](kamera-karti-sema.md) aynısı: AP64350, 500 kHz, 5,6 µH, 3 × 22 µF.

| En kötü yük: dört kamera × 0,5 A + modül 0,8 A (T) | Hesap | Sınır |
|---|---|---|
| Çıkış | 5,05–5,33 V | – |
| Çıkış akımı, tepe | 2,8 A, 3,6 A | 3,5 A sürekli, tepe sınırı en az 4,25 A |
| Giriş akımı, pil 9,9 V | 1,60 A | netlist 1,7 A |
| Kayıp | 1,3 W (T) | – |
| Yonga, 45 °C havada | **96–122 °C** (T) | 125 °C sürekli |
| Karttaki en çok düşüm | 8 mV | 25 mV |

Üst değer sınıra yakın: tam yükte ölçülmeden araca takılmaz. Kamera anahtarları (AP2171) 1,1–1,9 A’de keser; netlistteki 12 V sigortası ANA KART’tadır.

USB çiftleri 0,30 mm yol, 0,20 mm ara: hesapla 88 Ω (kart üreticisinin katman ölçüsüyle doğrulanır). Kart içi iki tel farkı en çok 4,6 mm.

## Modelle uyuşmayanlar

Blender dosyaları değiştirilmedi.

| Ne | Modelde | Kartta |
|---|---|---|
| KAM_FIS eni | 34 mm; netlistte 42 yazıyordu | **34 mm**, netlist düzeltildi. 42 mm ağ fişine çarpar |
| Ön kenardaki dört fiş | `K_KAM`, `K_SAG`, `K_ARKA`, `K_PI` yan yana; ikisi dar yanı üstünde, 7 mm aralıkla | Katalogda böyle duran başlık yok. Yatık dört fiş ≈ 44 mm ister, sığmaz. **`K_ARKA` arka kenara geçti**, x 6,6–14,1 mm, ağzı arkaya bakar |
| Modül başlığı | ≈ 28 mm, kartın ön ucundan 2 mm taşıyor ve `K_KAM` gövdesiyle çakışıyor | 25,4 mm’lik delik sırası, arka kenardan 17,1 mm’de, enine |
| Düşürücü | kartın altında | üstte; modülle arada 11,7 mm var, en yüksek parça 6 mm |
| KAM_FIS desteği | başlığa asılı | arka kenarda iki M2 delik, **önde dayanak yok** |
| KAM_YUVA | tek parça | taban + üst kart. Üst kartın kendi dayanağı yok: fişe bastırma kuvvetini teller taşıyamaz |
| `K_ON` | 10° eğik | düz |

Modelde gerekenler: `K_ARKA` kablosunun yeni ucu, KAM_FIS’in önüne bir ayak, KAM_UST’un altına baskı takoz, KAM_FIS’in iki vidası.
