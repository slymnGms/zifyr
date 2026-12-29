# 3. tur mimarisi: modüller iskelete, paneller en son

22 Aralık 2026. Bu belge 3. turun **sözleşmesidir**; `kablo-demeti.md`, `park-sensorleri.md`, `kapaklar.md` ile çelişirse bu geçerli.
Koordinat: cm; x sol +, s burundan kuyruğa, z yukarı.

## 1. Neden yeniden

`out/montaj.blend` üstünde yapılan temas ölçümü (≤ 0,5 mm) ve kılavuz incelemesi:

- Sabit gövde panellerinin hiçbirinde iskelete vida / pim bağlantısı yok; paneller birbirine flanşla tutunuyor, iskelete yalnız yaylı pimler değiyor.
- Ön ışık, stop bandı ve yan göstergelerin iskelette yuvası yok: adımda önce LED geliyor, onu tutacak panel sonra.
- `bracket_rear` şasiye değmiyor (≈ 1 mm boşluk); şarj portu ve park kamerası bu yüzden havada.
- Alt taban, fan, filtre, su sensörleri, bazı camlar (27 düğüm) hiçbir montaj adımında yok.
- Kılavuz çizimi yalnız 1–6 numaralı koleksiyonları alıyor; iskelet, alt taban, havalandırma ve park sensörü çizilmiyor.
- Kablolar karşı kart gelmeden boşlukta duruyor.

## 2. Kararlar

Kullanıcı kararları (22 Aralık):

| Konu | Seçilen | Elenen | Neden |
|---|---|---|---|
| Işıklar | İskelete vidalanan ışık modülleri; panel boş kabuk | Işık panelde + 64 yaylı pim | Panelde elektrik kalmaz, tezgâhta denenir. Bedeli: yarık–ışık hizası (ayarlı braket) |
| Pi ve kat | İskelete asılı kat | Şaside kat | Tek ayrılma noktası, bütün elektronik araçsız denenir. Bedeli: şasi gövdesiz sürülemez |
| Kaput LED’i | Menteşe yanından esnek kablo | Yaylı kontak; iskelette LED tablası | Kaput açıkken de yanar, sağlam. Bedeli: kaput sökerken bir fiş |
| Kartlar | Özel PCB | Hazır modül + delikli kart | En az kablo. Bedeli: şema/PCB çizimi, bekleme |

Bunlardan çıkan tasarım kararları (uygulayan ajan ölçüyle doğrular; tutmazsa ikinci seçeneğe geçer ve nedenini buraya yazar):

| Konu | A (öncelikli) | B (yedek) | Değerlendirme |
|---|---|---|---|
| Kat kartları | Tek **ANA KART**: Pi 5 üstüne 40 pinle oturur; güç dağıtımı, Pi 5 V, CAN, PWM (PCA9685), ses, IMU/GPS ve `ZONE_M` aynı kartta | Taşıyıcı + `ZONE_M` ayrı, kart-kart başlıkla | A kat içi 11 kabloyu ≈ 1’e indirir (hoparlör). B kart arızasında ucuz. `ZONE_M` yazılımda yine ayrı düğüm (no 2): protokol değişmez |
| Şarj portu | İskeletteki arka modülde; akım + denge hattı şasi ayrılma fişinden geçer | Şasideki arka brakette | A’da port, kapak ve halka tek parçada hizalı; gövde kalkarken kablo kalmaz. B’de port–kapak hizası şasi–gövde payına bağlı |
| Park sensörleri | Modüllerde; panelde yalnız delik + 0,5 mm pay | Panelde | A’da panel elektriksiz kalır. B, 12 sensör için yine kontak ister |
| Panel bağlantısı | M3 vida + iskelette pirinç insert, konum pimi | Mıknatıs / geçme | Vida titreşime dayanır. Mıknatıs yalnız açılan kapaklarda mandal |

## 2b. Başlangıç sürümü (kullanıcı kararı, 22 Aralık): daha ucuz ilk araç

Bu bölüm §§ 3–4 ile çelişirse **bu geçerli**. Amaç başlangıç maliyetini düşürmek; sonradan eklemek gövdeyi bozmasın.

| Parça | Durum | Uygulama |
|---|---|---|
| IR alıcı (4) + pencereleri, vuruş LED’leri | **kaldırıldı** | Model, netlist, yazılım, parça listesi, panel delikleri. IR tabancası + nişan LED’i kalır |
| Hava sıcaklığı / nem (SHT40 × 2) | opsiyonel, kapalı | Kartta boş yer; fan, kart ve motor NTC’siyle yönetilir |
| Su sensörü (2), X8L/R | opsiyonel, kapalı | Kartta boş yer; kablo ve sensör başlangıçta yok |
| Kapak açık algılayıcıları (5) | opsiyonel, kapalı | Kapak elle açılır |
| Şarj kapağı servosu | opsiyonel, kapalı | Şarj kapağı elle açılır, mıknatıs mandallı |
| Yüzgeç servoları (2) | opsiyonel, kapalı | Yüzgeç sabit: bugünkü duruş açısında (`fin` = 0) kaideye pim + vidayla kilitli; ışıkları yanar. Servo yuvası, mil ve delikler kalır |
| Hava freni servosu | opsiyonel, kapalı | Panel kapalı konumda iskelete vidalı, sabit; menteşe ve servo yuvası kalır |
| Burun kalkanı (servo + kızak + plaka) | opsiyonel, kapalı | Hiçbiri üretilmez; ön modülde bağlantı kulağı kalır |
| Ses (amfi + hoparlör) | opsiyonel, kapalı | Kartta boş yer, katta yuva |
| LiDAR, yan ToF | sonraki sürüm | Yer ve pim ayrılmaz; X3’e zorlanmaz |

**ANA KART sadeleşir:** Pi HAT’ı ve pahalı kart değil, **ESP32-S3 taşıyıcısı**. GPS, IMU, hall, INA226 / güç kartı I2C, direksiyon ve ESC PWM’i bu ESP32’ye bağlanır; aynı ESP32 `ZONE_M`’dir (düğüm 2). Pi ile bağlantı seçenekleri:

| | A (öncelikli): ESP32 = USB–CAN köprüsü | B (yedek): Pi’de MCP2515 kalır |
|---|---|---|
| Artı | MCP2515, PCA9685 ve 40 pin bağlantı kalkar; tek USB kablosu; Pi sustuğunda direksiyon/ESC güvenli duruma ESP32’de geçer | Yazılım değişikliği az; ESP32 arızasında CAN yaşar |
| Eksi | Köprü yazılımı gerekir; ESP32 tek arıza noktası | Daha çok parça, SPI kablosu ya da HAT |

Kart 2 katlı, küçük; hazır ESP32-S3, GPS, IMU ve düşürücü modülleri sokete/lehime oturabilir (ucuzsa). Pi 5 V’u ayrı hazır düşürücüden alabilir.
**Pil güvenliği ucuzlatılmaz:** ana sigorta, ters gerilim, denge hattı sigortaları, şarjda motor kilidi, pil ve kart sıcaklığı kalır.

Opsiyon anahtarları tek yerde ve aynı adla: `sht40, su, kapak_algi, sarj_kapak_servo, yuzgec_servo, hava_freni, kalkan, ses` (hepsi `false`): `pi/araclar/zifyr.json → opsiyon`, `elektrik/netlist.json → opsiyon`, `blender/v3/moduller.json → opsiyon`. Başlangıçta tek servo **direksiyondur**; `ZONE_R`’deki 6 V servo beslemesi de boş yer olur. Kapalı opsiyonun parçası modelde, kılavuzda, toplam fiyatta ve arızalarda görünmez; bağlantı yeri kalır.

## 3. Modüller

Her modül **tezgâhta** tamamlanır, tek parça taşınır, vidayla bağlanır. “Saha fişi” = araç üstünde takılan fiş.

| Modül | İçindekiler | Bağlandığı yer | Saha fişi |
|---|---|---|---|
| **M-ŞASİ** | Kit, motor, ESC, direksiyon servosu, hall, pil tablası, **GÜÇ KARTI** (XT60 giriş, MOSFET anahtar, INA226, sigortalar, ESC çıkışı, X0 şasi yarısı), 4 direk | – | pil XT60 |
| **M-İSKELET** | Boru, düğüm, çember, eşik, kablo kanalı, menteşe yanakları, bütün modül ve panel bağlantı kulakları | direkler (4 × M3) | X0 kör geçme |
| **M-KAT** | Kat levhası, Pi 5, ANA KART (`ZONE_M` dahil), hoparlör, X0 gövde yarısı | iskeletin altına asılı (≥ 4 × M3) | – |
| **M-ÖN** | Ön taşıyıcı, V bandı + hava girişi LED, ön kamera, IR tabancası, ön IR alıcı, kalkan + servo, F1–F4, `ZONE_F` | iskelet burun kirişi (≥ 4 × M3, ayarlı) | X1, `K_ON` |
| **M-BURUN PANELİ** | Ana düğme, teşhis ekranı, USB-C | `ZONE_F` (üç M2,5 dikme) | kablosuz: X9 kart-kart başlığı |
| **M-YAN L / R** | Yan ray, solungaç + eşik LED, 2 yan park sensörü, yan IR alıcı, ToF yeri, yan ayna kamerası ([dikiz-ayna.md](dikiz-ayna.md#yan-aynalar)) | iskelet çemberleri + eşik (≥ 3 × M3) | X3L / X3R, `K_SOL` / `K_SAG` |
| **M-YÜZGEÇ L / R** | Kaide, mil, bıçak, servo, kol, kaide + bıçak LED’i | iskelet arka kirişi (≥ 3 × M3) | X4L / X4R |
| **M-ARKA** | Arka taşıyıcı, stop bandı LED, park kamerası, R1–R4, arka IR alıcı, hava freni servosu, şarj portu + ışık çerçevesi, SHT40, `ZONE_R` | iskelet kuyruk (≥ 4 × M3, ayarlı) | X2, `K_ARKA`, X5 (şarj) |
| **M-HAVA** | Fan, filtre, köprü kanalı, giriş SHT40 | iskelet T1 | X6 |
| **M-KAPUT** | Orta kaput kabuğu + kaput LED’i | menteşe | X7 (esnek), LED şeridine lehimli |
| **Paneller** | Yan L/R, omuz L/R, burun köşesi L/R, ön tampon + köşeler, kuyruk, arka tampon + köşeler, davlumbazlar | iskelet, her biri ≥ 3 nokta (≥ 2 vida + konum pimi) | **yok** |
| **Açılan kapaklar** | Burun kaputu, güverte, hava freni, arka servis, şarj kapağı | menteşe + mıknatıs mandal | yok |
| **Alt taban** | 4 panel, conta, drenaj, su sensörleri | alttan eşik insertlerine | X8L / X8R |

## 4. Fişler

| Ad | Nereden → nereye | Aile (öneri) | Hatlar |
|---|---|---|---|
| X0 | GÜÇ KARTI ↔ ANA KART, kör geçme; tek braket, kılavuz pimli | Mini-Fit BMI sınıfı; güç + sinyal | VBAT × 3, GND × 3, şarj +/− (şarj − = ayrı pim), denge B1, B2, direksiyon 6 V, direksiyon PWM, ESC PWM, hall, 3V3, SDA, SCL, PWR_BTN |
| X1, X2 | ANA KART → `ZONE_F` / `ZONE_R` | Micro-Fit 2×4, **aynı pin düzeni** (yer değişse zarar vermez) | VBAT × 2, GND × 2, CANH, CANL, PWR_BTN, DRIVE_EN |
| X3L/R | ANA KART → yan modül | kilitli, 8 pim, L/R anahtarlı | 5 V × 2, GND × 2, LED veri, PARK × 2, IR |
| X4L/R | `ZONE_R` → yüzgeç | kilitli, 6 pim, L/R anahtarlı | 5 V, GND × 2, 6 V, LED veri, servo PWM |
| X5 | ANA KART → şarj portu | kilitli, 8 pim | şarj +/−, B1, B2, NTC, CHG_PRESENT, GND, yedek |
| X6 | ANA KART → hava modülü | kilitli, 7 pim | 12 V, fan PWM, takometre, 3V3, SDA, SCL, GND |
| X7 | ANA KART → kaput | kilitli, 3–5 pim, silikon tel | 5 V, GND, veri |
| X8L/R | ANA KART → su sensörü | 2 pim | iki elektrot |
| X9 | `ZONE_F` → burun paneli | 2 × 6 kart-kart başlık, kablosuz (12. uç anahtar) | NP hatları |
| `K_ON`, `K_ARKA`, `K_SOL`, `K_SAG` | KAMERA KARTI → dört kamera (28 Aralık 2026’dan beri; `U1` ve `U2` kalktı) | kilitli JST GH, 5 pim, dördü aynı düzende | USB 2.0, 5 V |
| `K_USB1`, `K_USB2` | KAMERA KARTI → Pi’nin iki USB soketi | kart ucu GH, Pi ucu kilit braketli USB-A | USB 2.0 |
| `K_MOTOR` | GÜÇ KARTI → MOTOR KARTI | kilitli JST GH, 8 pim | gaz sinyali, hız sensörü, motor ve ESC sıcaklığı |

Kurallar: yakındaki iki fiş yanlış takılamaz (farklı pim sayısı ya da anahtar) ya da aynı pin düzenindedir; pil gerilimi taşıyan açık uç **dişi/korumalı** taraftadır; her hat kaynağında sigortalıdır (denge hatları dahil); `ANA KART` pil tarafında ters gerilim korumalıdır.

## 5. Kablo sınıfları ve hedefler

- **Saha kablosu:** araç üstünde takılan ya da iki modül arasında giden. Hedef ≤ 12 adet, toplam ≤ 230 cm; dört kamera USB’ye geçince 13 adet, 267 cm oldu, denetim bunu uyarı olarak yazar (25 Aralık’ta 220’den; X6 ve X7 fan ve kaput LED’inin telini de kapsıyor); X1, X2, X5 kanal içinde; kamera kabloları klipslerde.
- **Modül içi kablo:** tezgâhta modülün içinde kalan, taşıyıcıya klipsli. Hedef: tek parça ≤ 8 cm.
- **Şasi kablosu:** pil ucu, ESC gücü, 3 motor fazı, direksiyon, ESC sinyali, hall. Hedef ≤ 8, hepsi şasi kanalında ya da doğrudan komşu; GÜÇ KARTI pil, ESC ve motorun arasında.
- **Kapak açıkken görünen, kanalsız kablo:** ≤ 4 (X7 dahil).

Hedef tutmazsa sayı değiştirilmez; nedeni ve ikinci seçenek yazılır.

## 6. Montaj sırası

Her adım tek yerde geçer (tezgâh ya da araç). Tezgâhta modül kendi altlığında durur.

1. M-ŞASİ (tezgâh, tekerler dahil) · 2. M-İSKELET (tezgâh, iki kızaklı altlık) · 3. M-KAT · 4. M-ÖN · 5. M-ARKA · 6. M-YÜZGEÇ L/R · 7. M-YAN L/R · 8. M-HAVA
9. M-KAT iskelete → 10. hava, burun paneli, ön, arka, yüzgeç, yan modüller iskelete; her modül vidalanır **sonra** fişi takılır → 11. tezgâhta ışık ve sensör denemesi (panelsiz)
12. İskelet şasiye iner, X0 söküm kolunun yataklarına elle bastırılarak oturur, 4 vida → 13. alt taban alttan → 14. paneller (altta kalan flanş önce) → 15. kapaklar, X7 → 16. pil, deneme.

Söküm aynı sıranın tersidir; tek panel, komşusunu sökmeden ya da en çok bir komşuyla çıkar.

## 7. Modelin verdiği veri

`out/anchors.json → baglanti` (model üretir, test ve kılavuz okur):

```json
{
  "moduller": {"M-ON": {"ad": "Ön modül", "taban": "carrier_front", "dugum": ["^..."], "baglandigi": "M-ISKELET"}},
  "tutucular": [{"id": "v_on_1", "tur": "vida|pim|mentese|gecme|miknatis|yapistirma", "parca": "carrier_front", "karsi": "frame_nose",
                 "nokta": [0, 0, 0], "eksen": [0, 0, 1], "olcu": "M3x8", "asama": "tezgah|arac"}],
  "fisler": [{"ad": "X1", "a": {"parca": "...", "nokta": [0,0,0], "yon": [0,0,1]}, "b": {}, "aile": "...", "pim": 8, "asama": "arac"}],
  "kablolar": [{"ad": "X1", "sinif": "saha|modul|sasi", "kanalda": true, "boy_cm": 0}]
}
```

Netlist: `elektrik/netlist.json` (pim → hat, akım, kesit). Fiş adları iki dosyada aynıdır.

## 8. Kabul ölçütleri (betikle ölçülür)

1. **Tutunma:** her parça, takıldığı adımın sonunda tabana kadar uzanan bir `tutucu` zinciriyle bağlı; yalnız değmek yetmez. Tutucu noktasında iki parça arası ≤ 0,3 mm.
2. **Yol:** parça / modül, takılış yolu boyunca o ana kadar takılmış hiçbir şeye girmez.
3. **Alet erişimi:** her vidaya Ø6 mm tornavida ekseninde ≥ 80 mm açık yol var (o adımda).
4. **Eksiksiz:** modeldeki her düğüm tam bir montaj adımında geçer.
5. **Kablo ucu:** hiçbir adımda boşta uç yok: iki ucu da takılı ya da park klipsinde.
6. **Elektrik:** eş fişlerde pim sayısı, hat adı ve yön tutar; akım pim ve kesit sınırının altında; gerilim düşümü ≤ % 3; aynı bölgedeki farklı fişler karışmaz.
7. **Hareket:** kapaklar, yüzgeç, hava freni, kalkan ve kaput kablosu bütün hareket aralığında çarpışmaz.
8. Eski testler (kablo denetimi, `sozlesme_test`, `alt_taban_test`, park koni denetimi) geçer; 288 LED sırası ve `BAT_Kontrol` sözleşmesi değişmez. Dış görünüş değişmez.

## Uygulama kararları (2026-12-22, model)

Her satırda iki seçenek ölçüyle tartıldı; seçilen modelde duruyor. Sayılar `blender/v3/out/anchors.json` ve `out/montaj_test.json` dosyalarından.

| Konu | A | B | Seçilen ve neden |
|---|---|---|---|
| GÜÇ KARTI yeri | Kat levhasında, ANA KART'ın altında | Şaside ayrı brakette (99 × 60 mm), X0 ile kör geçme | B. Pil, ESC, motor kabloları şaside kalır (10 kablo, en uzunu 19,8 cm); gövde tek X0 fişiyle ayrılır. Eksi: X0 ≈ 100 N, iki konik pim, iki M3 direk ve bir söküm kolu gerekti. |
| Katın asılması | 4 köşe vidası | 6 × M3 (4 köşe + 2 orta, alttan) | B. Orta askılar X0 kuvvetini iskelete verir; levha bükülmez. Eksi: iki vida daha. |
| ANA KART | Pi üstünde HAT | 120 × 90 mm ESP32-S3 taşıyıcısı, Pi yanında (1 USB + 5 V) | B (§ 2b). Kart küçülmedi; Pi arka dilde, GNSS 20 mm ayakta. |
| ZONE_R fişleri | Tek yüz, dik fişler | İki yüzlü kart + çerçeve perde | B. Dik fişler amortisör kulesine 14 mm'lik aralıkta çarpıyordu. Eksi: kart iki yüzlü dizilir. |
| X2 çıkışı | Dik, yukarı | Yatık, +x; kule yanından 90° yay | B. Kapak altında 8 mm yükseklik kazanır. |
| X4L / X4R | ZONE_R → yüzgeç kartı, düz 5,5 cm | ZONE_R → panel ağzı → yüzgeç kuyruk fişi, 10,9 cm | B (koordinatör kararı). Kart ve ara kablo kalkar; fiş yüzgeç oturmadan hemen önce takılır. |
| X3 (yan modül) | Kartın üst kenarı | Kartın ön kenarı, ANA KART ön kenarından U | B. Kanalın üstünden geçmez; yan panel çıkarken fişe elle erişilir. |
| X7 kaput kablosu | Menteşe ekseninden düz geçiş | Pi üstünde yatay U ilmek, menteşe ekseninde (s 33,8) bölünür | B. 62° açıkken ≈ 1,9 cm bolluk. Eksi: kapak açıkken görünen 1 kablo; açık pozda ANA KART'a 0,3 mm değiyor. |
| Pil ve ESC güç uçları | Çift damarlı tek kablo | İki ayrı 12 AWG tel, kat levhasında açık ön yarık | B. 5 × çap yarıçap tek telde sağlanır; yarık açık olduğu için kat inerken tel sıkışmaz. |
| Kanal | İki kısa kanal | Tek hat, 11 mm genişlik, 3 parça (ön / orta / arka) | B. X1, X2, X5, U1 kanalda. U2 kanala sığmadı (USB fişi 12 mm), kule arkasından ayrı gider. |
| Saha kablosunun sahibi | Ayrı "kablo" modülü | Kat ucundaki modül (X4 → arka) | B. Düğüm `kb_<modül>_<ad>`; uçlar iskeletteki 24 park klipsinde bekler. |
| Vida kaydı `nokta` | İki parçanın arayüzü | Baş oturma yüzü (`arayuz` ayrıca yazılır) | B. Alet erişimi baştan ölçülür; arayüzden ölçünce vida kendi parçasına takılıyordu. |
| Kayıtsız parçaların zinciri | En yakın parçaya bağla | Tabandan başlayıp en yakın TAKILI parçaya bağla, aralığı yaz | B. Zincir tabana ulaşır; aralık > 0,3 mm olanlar gizlenmez, `aralik_mm` ile raporlanır. |
| Yüzgeç takımı | Taşıyıcıdan 11 cm konsol kol + teker üstünde göbek | Tekerin önünde iki göbek, iskelet kulağından 5 cm kol; arkada dil | B. Teker tam sıkışmada panele 1–3 mm kalıyor: teker üstündeki göbek ve vida tekere 0,5–6,3 mm giriyordu. Eksi: iki vida başı kaide üstünde görünür (mat siyah havşa). |
| Sabit hava freni | Şarj kapağı ağzından 2 × M3 | Arka servis kapağı açıkken arkadan 1 × M3 (x −3,5, z 9,3) + menteşe mili + mıknatıslar | B. 36 × 8 mm port ağzı doldurdu, eski vidalara tornavida girmiyor. Dışarıdan vida görünmez. |
| Kamera yuvası | Taşıyıcının parçası | Ayrı braket: `kam_braket_on` (4 × M2 + 2 × M2,5), `kam_braket_arka` (2 × M2 + 2 pim, 2 × M2) | B. Başka kamera denenirse yalnız braket basılır. Ön kamera arkadan, perdedeki ağızdan girer. |
| Ön kamera camı | 2 mm füme | 1 mm füme, mercek dış yüzden 4,3 mm geride | B. 84° × 54° görüşte çerçeve hiçbir ışını kesmiyor (`tools/kamera_gorus.py`); 2 mm camla köşeler kesiliyordu. |
| Şarj ışığı | Ø19,6 yuvarlak halka | 40 × 12 mm çerçeve, 8 LED port kartında | B. Port 36 × 8 mm; çerçeve kapak ağzına (41,4 × 13,6 mm) 0,7 mm payla sığar. |
| LED parça boyu | Yarık boyuna göre, tek sayı olabilir | Hep çift piksel (12,5 mm'de kesim), 6,25 mm sabit adım | B. Yarıklar değişmedi; şerit yarıktan uzunsa ucu kabuğun altında, kısaysa uçta ışıksız pay kalır (eşik iki uçta 6,7 mm, yüzgeç ucu 8 mm). |
| Ön kamera fişinin kuyruğu | 15 mm düz | 10 mm (`KISA_KUYRUK`, yalnız bu uç) | B. SH1.0 fiş aşağı bakıyor, alt panele 25 mm var; 15 mm + 11,5 mm yay sığmıyor. Kamera kablosu gelince ölçülecek. |
| Hava modülü vidaları | x = ± 5,0 | x = ± 4,3 | B. ± 5,0'da burun kaputu menteşe dili 0,25 açıklıkta ayağa 1,0 mm giriyordu. |
| Burun paneli 2. vidası | s = 10,6 | s = 6,2 (teker zarfının önü) | B. 10,6'da tam kırma + sıkışmada tekere 3,5 mm giriyordu. |
| Yan difüzör | Panelde | Taşıyıcının uç tırnaklarında | B. Panel çıkınca difüzör modülde kalır. Eşik difüzöründe tırnak alt panele çarptığı için yok (bilinen kusur). |
| Kuyruk köşe paneli | Gizli tırnak | 1 görünen mat siyah havşa başlı vida | B. İçeriden erişim yok; vida stop bandının altında, gölgede. |
| Hoparlör yuvası (opsiyon) | Yuvarlak Ø 40 mm | Dikdörtgen 30 × 40 mm, x −8,9 / s 25,6 | B. Ø 40 mm pil çıkış yoluna giriyordu; dikdörtgen tip aynı dört inserte oturur. |
| Pil çıkışı (günlük) | Menteşe kirişini ve kaput dış çizgisini taşı | Menteşe yerinde; pilin önü 50° kalkar, eğik eksende öne-yukarı 16 cm çekilir | B. Dış çizgi değişmez. 96 ara pozda en dar aralık 2,1 mm (direksiyon servosu). Bedeli: kat levhası ağzı büyüdü, servo enine döndü, kaput dudağı inceldi. Yol `anchors.json` → `pil_cikis_yolu`, ölçüm `tools/pil_yol_test.py`, görsel `previews/49_pil_cikis.jpg`. |
| Panel içi boşaltma | Çakışan parçaları tek tek kaydır | Panelin iç yüzünde parçanın biçiminde cep (`bosalt.py`) | B. Baskı parçasında cep ek iş getirmez. Dış yüzde yeterli et kalmayan yer kesilmez, derlemede `BOSALT UYARI` yazar. |
| Cep kesme sırası | Bütün kesiciler tek seferde | Kutuları ayrık demetler, sırayla | B. Üst üste binen kesicilerde çözücü kesimi sessizce atlıyordu. |
| Panel vidası | Pabuç, kapak dudağının altında | Havşa baş panelin kendi dudağında | B. Kapak açıkken tornavida doğrudan girer. Eğik burun dudağına ve omuzun arka dudağına (gizli) D7 delik açıldı. |
| Ön yan tampon | 2 vida | 1 vida (x 11,5 / s 6,2) + pim (x 12,3 / s 5,5) | B. Öbür yerlerde dikey tornavidanın önünde V bandı ya da taşıyıcı var; eski pim tam kırmada tekere giriyordu. |
| Yüzgeç kaidesi | 2 × M3 (s 41,0 ve 42,6) + arka dil | 1 × M3 (s 42,6) + panel ağzına gömülü taban + arka mıknatıs | B. s 41,0’da kaide 1 mm geniş, vida başı sığmaz. Dil üstten oturuşu engelliyordu. |
| Yüzgecin iç zinciri | İtme pimi 3,6 mm, kabuğa 2,2 mm uzak | Pim kabuğun iç cidarına kadar uzar, yapışır; mil kaidenin kör yatağında | B. Eskisinde çekirdek ile kaide tezgâhta birbirine bağlı değildi. |
| GÜÇ KARTI braketi | Vidalar tablanın altında | Tablada dört tornavida deliği, sigorta arka kenarda | B. Şasi vidalarına üstten girilir. |
| Hava modülü kartı (25 Aralık’ta kalktı: fanın teli doğrudan X6’ya) | Perdenin arkasında | Perdenin önünde, fişler kartın üst kenarında | B. Arkada modül üstten inerken T1 kirişine, fişler kart ortasındayken üst salıncağa değiyordu. |
| Kanal kapağı | Üstten geçme | Boyuna (s) sürülür | B. Ana kart kenarı ve askı kulakları üstten yolu kapatıyor. |
| Arka servis ve şarj kapağı menteşesi | Menteşe kaydı yok | Derzin altında, iki iç yüze yapışık TPU film | B. Dışarıdan görünmez. Filmin yorulma ömrü denenmedi. |
| X4 geçişi | Davlumbazı alttan dolaş | Davlumbaz iç duvarında üst kenara açık U yarık (17 mm, s 48,85–50,55, z 10,35 üstü) | B. Kablo dosyasındaki güzergâha uyar; X4L/R geçiş hatası kapandı. |
| Arka köşe ışığı | Köşede ışıklı üçgen | Üçgen kabuğun altında, görünen ışık şerit ucunda biter | B. Üçgen beyaz ve kırık kenarlı parlıyordu. Üçgenin 2 pikseli kaldırıldı; zincirler 70, 56, 112, 50. |
| İç parça dışarı taşması | Gözle bakmak | `sozlesme_test.py` ölçer; dıştan görünmesi beklenen parça modelde `o.disari()` ile işaretli | B. Ad listesi yok; işaretsiz parça kabuğu aşarsa test kalır. |
| Arka tampon köşesinin yönü | Yandan | Arkadan çapraz (45°) | B. Yandan gelirken park sensörüne ve taşıyıcıya giriyordu. |
| Panel cebi | Yalnız oturmuş konum | Parçanın takma yolu da süpürülür (`bosalt.py`, `UZUN_YOL`) | B. Montaj yolunda 1 mm'den derin değme kalmadı. Kesimden sonra havada kalan küçük öge atılır ve derlemede yazılır. |
| Montaj testinde iç/dış ölçümü | Tek ışın | Üç ışının çoğunluğu | B. Kenara denk gelen tek ışın dışarıdaki noktayı içeride sayıyordu. |

### Bilinen kusurlar (düzeltilmedi)

1. (Kapandı) Yüzgeç takımı panelden sonra üstten takılan ayrı modül; güncel tutturma yukarıdaki tabloda. X4 davlumbazdaki yarıktan geçer.
2. (Kapandı) Kablo denetimi 0 hata.
3. (Kapandı) Yüzgeç LED ara kablosu ve yüzgeç kartı kalktı; teker zarfına giren kablo yok.
4. (Kapandı) `alt_panel_orta` ↔ `carrier_side`; alt taban testi 0 hata.
5. 11 klipsin ayağı yüzeye değmiyor (0,3–5,8 mm; `kablolar.py`). `kanal_govde` ↔ iskelet kapandı.
6. Opsiyonlar: `hava_freni` dışındaki yedisi birlikte açıkken sözleşme, kablo, alt taban ve pil yolu testleri 0 hata. `hava_freni` açılınca servo kolu `ZR_X4R` ve `ZR_RE2` fişlerinin yerinden geçiyor, servo gövdesi dört arka kabloya 1,0–1,5 mm giriyor, bir askı vidası kabuktan 2,5 mm çıkıyor; `ZONE_R` sağ fiş sütunu ya da servo yeri değişmeden açılmaz. `yuzgec_servo` açıkken itme çubuğu `vida_tail_L_2` / `R_2` ve `carrier_rear` kolundan geçiyor (testler bunu saymaz); kuyruk köşe vidası taşınmadan açılmaz.
7. `carrier_side` ve `vida_yan_3` yan panelin içinde 1,2–1,4 mm; parça panelin dış yüzünü 0,3–0,6 mm aştığı için cep açılamıyor (`tasiyici.py`).
8. (Kapandı) Tornavida yolu: 0 kapalı vida.
9. Montaj yolunda 1 mm'den derin değme yok; 84 değme 1 mm ya da altında (`out/montaj_test.json`).
10. `body_tail_C` iki ayrı parça: şarj kapağı ağzı paneli böler (ikincisi 4,55 cm³). Her yarının kendi vidası ve pimi var.


### Ek (2026-12-22, netlist 226192b)

- K_USBC: 7,9 cm, Pi ucunda 90° USB-C fiş, düşürücü ucunda vidalı klemens. Düşürücü (−8,9 / 32,0)’ye taşındı; Pi USB-C soketinin önü 22 mm boş.
- K_PI 8,0 cm, düşürücü ucu vidalı klemens. K_GPS 7,1 cm: GNSS fişi yana bakar, modül vidalandıktan sonra takılır.
- Saha: 12 kablo, 210,7 cm (hedef ≤ 220). Modül içi 23 kablo 191 cm, şasi 10 kablo 127 cm.
- (Kapandı) Pil çıkarma yolu: yukarıdaki tabloda.