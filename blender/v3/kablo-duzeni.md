# Sadeleştirilmiş kablo düzeni

28 Aralık 2026. Kaynak: [src/kablo_duzeni.py](src/kablo_duzeni.py), netlistte `kablo_sade` kurulumu. Eski düzen (`BAT_KABLO_DUZEN=eski`) 29 Aralık 2026’dan beri kurulmaz: model fiş yerlerini KiCad kartlarından okur, onlar artık yeni düzende. Eskisi gerekirse `b908bcf6` sürümüne dönülür. Araç henüz yapılmadı; her sayı modelden ya da hesaptan gelir. **(T)** = tahmin, veri sayfasında bulunamadı.

Görseller (aynı kamera, üstte önce, altta sonra): [üstten](previews/50_kablo_duzen_ust.jpg), [sağdan](previews/51_kablo_duzen_sag.jpg). Yeniden çizmek: `tools/kablo_duzen_render.py`.

## Önce / sonra

| | Önce | Sonra |
|---|---|---|
| Kablo kodu (kollar dahil) | 56 | 56 |
| Ayrı takılan kablo (kollar sayılmaz; yenide üç faz tek) | 52 | 43 |
| Fiş gövdesi | 58 | 51 |
| Toplam boy | 754,9 cm | 717,8 cm |
| Tutucu | 116 | 85, ayrıca tek parça şasi yolundaki 7 yatak |
| Kablo denetimi | 2 hata | 0 hata |

Kod sayısı aynı: `K_USB1` ve `K_USB2` çıktı, `K_KAM` ve `K_ETH` geldi; sensör kabloları ortak fişten ayrılan kol oldu.

## Düzen

- **Burun ve arka:** sensör telleri `F_EK` ve `R_EK` kılıfında birlikte gider, her kol kendi sensörünün yanında ayrılır.
- **Ortak kelepçe:** komşu iki kablo aynı direkteki iki yatağa oturur (8 yer).
- **Motor ile ESC arası:** ayrı klips yerine tek parça `sasi_kablo_yolu`. Sağda kat levhasıyla tek parça kanal, alttan sürülen kapaklı.
- **Karbon boruya yapışan kelepçe:** sağda pil çıkış hacmiyle yan panel arasında başka yüzey yok; `X3R` ve `K_SAG` orada boruya epoksiyle yapışan ayrı baskılarla tutulur.
- **Kamera:** 55 × 50 mm Linux modülü katın altında, pilin arkasında; altında fiş ve besleme kartı. Ön ve sol kameranın yuvaları ayrı kartta, boş modül yerinin önünde (`bos_yer` geçiyor). Kat üstüne sığmıyor: hoparlör ile davlumbaz arası 44 mm.

**Hedef 80 tutucuydu, 85 kaldı.** Kalanlar ayrı köşelerdeki tek kablolar; aralığı 5 cm sınırının üstüne çıkarmadan ya da ayrı fişte kalması gereken güvenlik kablolarını birleştirmeden azalmıyor.

## Kablo kanalları (model 3.6)

29 Aralık 2026. Plan: `notlar/kablo-kanal-plani.md`. Aynı kamera, üstte 3.4, altta 3.6: [ön modül](previews/52_kablo_kanal_on.jpg), [sağ üst](previews/53_kablo_kanal_sag.jpg). Araç yapılmadı; sayılar modelden.

| | 3.4 | 3.6 |
|---|---:|---:|
| Tutucu | 85 | 79 |
| Kablo tutmak için ayrı basılan parça | 8 | 7 |
| Toplam kablo boyu | 717,8 cm | 720,4 cm |
| Kablo denetimi | 0 hata | 0 hata |

Şasi yolundaki 7 yatak iki sürümde de var, tutucu sayısına katılmadı.

- **`kanal_on`:** ön taşıyıcıyla tek baskı, sol yarıda, ağzı öne bakar; `F_P1` içinde gider, `F_PL` ondan ayrılır. Kamera braketi ve vidası sığsın diye ortadan 3,4 cm sonra başlar.
- **`kanal_sag_ust`:** iki yüzlü tek parça, sağ karbon boruya üç kolla yapışır. `K_SAG` içe, `X3R` dışa bakan yuvada; boruya ayrı yapışan üç kelepçenin ikisinin yerini alır.
- Zaten var olanlar yeniden kullanıldı: `sasi_kablo_yolu`, `kanal_govde` ve sağ kat kanalı. Pil, ESC, direksiyon ve durdurma kabloları kendi yolunda.

Hava (`tools/hava_benzetim.py`, seyir, tahmin): Pi çevresi 0,5 °C ısındı; ana kart ve güç kartı değişmedi, ESC, motor ve pil 0,1 °C serinledi.

Konmayan kanallar:

| Yer | Neden |
|---|---|
| Ön sağ yarı | denendi: 2 tutucu daha azalttı ama ön kamera kablosu `K_ON` 7,7 cm, `F_PR` 6,1 cm tutucusuz kaldı |
| Arka üst | denendi: yalnız 1 tutucu azalttı, kabloyu 3 cm uzattı, `R_P1` keskin büküldü |
| Sol kat altı | denendi: 1 tutucu ekledi, kabloyu 16 cm uzattı |
| Kat arkası | `K_SOL` ve `X3R` artık pilin önünden geçiyor, orada toplanacak kablo yok |
| Ön ve arka kamera kabloları | tek tek kablolar; kanal iki baskıya yayılır ve bir parça ekler |
| ESC önü | kanal ESC’nin hava girişini kapatırdı; `J_HALL` ve `J_ISIM` motor kartından sonra ayrılıyor |

## Isı: kamera modülü

Yöntem: `tools/hava_benzetim.py`, sert sürüş ısısı, modüle 2,3 W ve fiş kartına 0,9 W eklenerek (T). Yonga sıcaklığı el hesabı: iki yüz, %75 etkin alan. Hepsi kaba.

| Durum | Modül çevresindeki hava | Motor çevresi | Yonga, dışarısı 40 °C, küçük soğutucu | Yonga, yeni soğutucu |
|---|---:|---:|---:|---:|
| 4 m/sn, fan çalışıyor | +4 °C | +64 °C | 87 °C | 71 °C |
| 4 m/sn, fan bozuk | +8 °C | +127 °C | 95 °C | 79 °C |

- Modül motordan uzakta ve hava çıkışına yakın: motorun ısısı oraya az gelir. Sorun modülün kendi ısısı.
- Sınır 85 °C alındı (T; yonganın kısma sıcaklığı veri sayfasından bakılacak). 14 × 14 × 5 mm soğutucu sınırı aşıyor; bu yüzden modelde **10 mm yüksek, L biçimli kanatlı alüminyum soğutucu** var. Kalkan gerekmedi.
- Araç ve fan ikisi de dururken bu model hesap yapamaz.

## Dayanım: kat levhasındaki iki açıklık

`tools/dayanim.py`, sınır 20 MPa. Var olan yüklerde fark yok: iki açıklık önceki sonuçların hiçbirini kötüleştirmedi (en büyük fark 0,1 MPa).

| Yeni yük (T) | Kat levhası | Sonuç |
|---|---:|---|
| Modül, kart ve kablolar 100 g, 20 g darbe | 16,7 MPa | sınırın %84’ü |
| Ağ kablosunu 20 N çekmek | 10,9 MPa | %55 |
| Yuva kartına desteksiz 40 N bastırmak | 25,4 MPa | **sınırın %127’si** |

Bu yüzden **ön ve sol kameranın fişi takılırken yuva kartı alttan elle desteklenir**; montaj adımında yazılı. Kulak da o yükte aşıyor (27,4 MPa).

## Tutucusuz uzun aralıklar

Sınır 5 cm. `K_ETH`, `K_ON`, `K_SOL` ve `K_SAG` kapandı. Kalanlar:

| Kablo | Aralık | Neden |
|---|---:|---|
| `J_ESC` | 10,9 cm | kalın, kendi duruyor; altı pil ve ön bölme |
| `J_HALL` | 10,0 cm | motorun üstünden geçiyor; sıcak yüzeye klips konmaz |
| `J_NTC`, `J_BAT` | 7,4 / 7,1 cm | pil çıkış hacmi boş kalmalı |
| `J_ISIE` | 7,3 cm | ESC gövdesine klips konmaz |
| `R_L4` | 7,1 cm | tek boş yeri kablo etiketi |
| `K_ARKA`, `R_EK`, `X3R` | 6,7 / 6,3 / 6,2 cm | arada yalnız gövde paneli var; panele klips konmaz |

## KiCad: kart kart durum

29 Aralık 2026’da çizildi; KiCad denetimi hepsinde 0 hata. Hiçbiri üretilmedi.

| Kart | Durum |
|---|---|
| KAM_FIS (yeni) | **Çizildi**, 34 × 36 mm. `K_ARKA` arka kenarda, modül kısa tellerle; modelle farkları [kart belgesinde](../../elektrik/kam-kartlari-sema.md#modelle-uyuşmayanlar) |
| KAM_YUVA (yeni) | **Çizildi**, taban 28,7 × 27 mm ve üst kart 14,8 × 11,8 mm. Üst kart kendi dayanağını ister |
| KAMERA | Olağan kurulumda yok; çizimi yedek, değişmedi |
| ZONE_F, ZONE_R | **Çizildi.** `F_EK` / `R_EK` 4. göz 12 V park, 5 ve 6 veri; `F_PL`, `F_PR`, `R_PL`, `R_PR` kalktı. Bedeli: fişten TX çıktı |
| YAN_L, YAN_R | **Çizildi.** `P1` 1×4, `P2` kalktı |
| MOTOR_KART | **Çizildi.** Motor sıcaklığı `J_HALL` 4. gözde, `J_ISIM` kalktı |
| Park sensör kartı | **Çizildi.** Adres köprüsü eklendi; göz, pin ve dirençler [park-hatti.md](../../elektrik/park-hatti.md). `park.h` değişmeli |
| MODUL (listede yoktu) | **Çizildi.** `F_EK` 4. gözü 12 V olunca eski taban onu kısa devre ederdi; o göz boşaltıldı |
| ANA, GUC, PI_SERIT, PORT | değişmedi |

## Açık kalan

- Masada: modülde dört kameranın aynı anda açılması, gecikme, açılış süresi. Dördüncü USB hattının modülde gerçekten ayrı olduğu doğrulanmadı.
- Ağ kamerası ve `park.h` yazıldı (29 Aralık), yalnız bilgisayarda denendi. Sensör kartının kendi yazılımı henüz yok.
- **`J_KAMB` modülün başlığına doğrudan geçmez:** Orange Pi Zero 3’ün 13 uçlu başlığında dört değil iki USB hattı var; öbür ikisi USB-A ve USB-C’ye telle gider ([kamera-modulu.md](../../kamera-modulu.md#usb-hatları)).
- (T): modülün kalınlığı, delik, soket ve yonga yerleri, fiş ölçüleri, yeni kablo çapları.
