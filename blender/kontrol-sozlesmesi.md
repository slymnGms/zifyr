# v3 kontrol sözleşmesi (model ↔ kumanda paneli)

Model (`blender/v3/src/*`) ile onu süren yazılım (3D sayfası `3d.html`, Pi `pi/zifyr.py`) arasındaki tek arayüz. Model yalnız bu adları ve özellikleri sağlar; panel yalnız bunlara yazar. İki taraf birbirinin iç yapısına dokunmaz.

## Kök nesne

`BAT_Kontrol` (Empty, montajda aracın kökü; aracın tüm nesneleri buna bağlı). Konum/yön = aracın dünyadaki konumu (sürüş modu bunu hareket ettirir).

Özel özellikler (`BAT_Kontrol["…"]`, hepsi float, library override ile yazılabilir: `property_overridable_library_set`):

| Özellik | Aralık | Ne sürer |
|---|---|---|
| `steer` | −1…1 | ön teker kırması, ±24° (yazılım sınırı) |
| `wheel_rot` | rad, sınırsız | 4 teker dönüşü (sürüşte integrallenir) |
| `susp_fl`, `susp_fr`, `susp_rl`, `susp_rr` | 0…1 | amortisör sıkışması (0 = serbest, 1 = tam) |
| `body_pitch`, `body_roll` | rad, ±0,08 | gövde yaylanması (şasi değil, yalnız gövde katmanı) |
| `fin` | 0…1 | A1 yüzgeçler: 0 yatık, 1 dik |
| `airbrake` | 0…1 | A2 hava freni: 0 kapalı, 1 = 50° |
| `shield` | 0…1 | A3 burun kalkanı: 0 yukarıda (açık), 1 kamera önünde |
| `winch` | 0…1 | A4 kanca: 0 yuvada, 1 = ip tam açık (≈ 40 cm) |
| `hatch` | 0…1 | A5 tavan kapağı: 0 kapalı, 1 açık |
| `turret_up` | 0…1 | taret asansörü: 0 içeride, 1 dışarıda (kapak ≥ 0,9 olmadan > 0 olmaz; panel uygular) |
| `turret_pan` | −1…1 | ±180° |
| `turret_tilt` | −1…1 | −10°…+40° (−1 → −10°, 1 → +40°) |
| `dart_spin` | 0…1 | B5 volan dönüşü (görsel) |
| `smoke` | 0…1 | A6/A7 duman yoğunluğu (model yalnız ağız konumlarını sağlar, efekti panel kurar) |

Sürücüler (drivers) modelde kurulur; menteşe/mil pivotları gerçek menteşe konumunda olmalı. Hareket sınırları modelde sabittir, panel 0…1 dışını yazmaz.

## Adlandırılmış noktalar (Empty, `BAT_Kontrol` altında)

| Ad | Yön (yerel −Y'ye bakan Empty, “ileri” = ışın yönü) |
|---|---|
| `pt_cam_front`, `pt_cam_rear` | kamera optik merkezi ve bakış yönü; FOV özelliği `fov` (derece) |
| `pt_sonar_FL`, `pt_sonar_FC`, `pt_sonar_FR`, `pt_sonar_R` | sonar ekseni; `range` = 4,0 m, `cone` = 15° |
| `pt_park_F1` … `pt_park_F4`, `pt_park_R1` … `pt_park_R4`, `pt_park_SFL`, `pt_park_SFR`, `pt_park_SRL`, `pt_park_SRR` | park sensörü ekseni (2026-12-22, aşağıdaki bölüm); `range` = 1,5 m, `cone` = 35° |
| `pt_tof_L`, `pt_tof_R` | D1 yan ToF; `range` = 4,0 m, `cone` = 27° |
| `pt_lidar` | D2 LiDAR tarama merkezi; `range` = 12 m |
| `pt_ir_gun` | taret namlu ucu (IR verici); `range` = 12 m |
| `pt_laser_dot` | görünür nişan LED'i |
| `pt_dart` | dart çıkış noktası |
| `pt_ir_rx_F`, `pt_ir_rx_B`, `pt_ir_rx_L`, `pt_ir_rx_R` | IR alıcı pencereleri |
| `pt_smoke_tail`, `pt_smoke_under` | duman ağızları |
| `pt_hook` | vinç kanca ucu (ip `winch` ile uzar) |
| `pt_speaker` | hoparlör |

## LED pikselleri

Her LED pikseli ayrı nesne değil: zincir başına bir nesne, piksel başına bir köşe/örnek. Gerekli veri:

- `LED_chain0..N` nesneleri; mesh'te nokta (veya örnek) sırası = zincirdeki piksel sırası.
- Nokta öznitelikleri: `zone` (int: v, intake, hood, gill, sill, fin, tail = 0..6), `side` (−1/0/1), `pos` (0…1, efekt konumu, `zifyr.py` ile aynı tanım), `color` (FLOAT_COLOR, panel yazar).
- Malzeme `color` özniteliğini emission rengi olarak kullanır (Attribute düğümü), güç = 1 renk parlaklığına göre.
- `BAT_Kontrol["led_count"]` = toplam piksel, `BAT_Kontrol["led_chains"]` = "50,30,130,38" gibi zincir uzunlukları.

Yüzgeç pikselleri yüzgeçle birlikte döner (yüzgeç nesnesinin çocuğu ya da aynı sürücüyle).

## Fiziksel değerler (sürüş modu için)

`BAT_Kontrol` üzerinde: `mass_kg`, `wheelbase_m`, `track_m`, `wheel_r_m`, `cg_h_m`, `susp_travel_m`, `max_speed_ms`, `max_accel_ms2`. Model bu değerleri kendi ölçülerinden yazar.

## Sürüm

Bu belge değişirse iki taraf da güncellenir; değişikliği ana oturum yapar.

## Netleştirmeler (2026-12-21, oyun paneli kurulumundan sonra)

- **Kök orijini:** zeminde, iki aks ortasında; **burun = −Y** (model, vekil ve oyun köprüsü böyle). `rear_axle_m` (arka aksın kökteki y koordinatı, pozitif; v3'te +0,1645) ve dış ölçüler `len_front_m`, `len_rear_m`, `half_w_m` özellikleri de yazılır.
- **İşaretler:** `steer` + = sağa; `body_pitch` + = burun yukarı; `body_roll` + = sağa yatış; `turret_pan` + = sağa, 1 = 180°; `turret_tilt` −1 = −10°, 0 = +15°, 1 = +40°.
- **Süspansiyon:** `susp_*` = 0 çizilen duruş (statik çökme dahil), 1 = teker 16 mm yukarı.
- **LED:** noktalara `idx` (= `zifyr.py` anahtarındaki `i`) ve `n` (= grup içi sıra) eklenir. `side` int (−1 sol, 0 orta, 1 sağ). Parlaklık: `color` 0…1 doğrusal; **kazancı yalnız malzeme uygular** (`BAT_Kontrol["led_gain"]`, varsayılan 9); panel kendi ayrıca çarpmaz.
- **Yüzgeç pikselleri:** zincir nesnesinde kalır; yüzgeç pikselleri ayrı bir nesneye (`LED_fin_L/R`, aynı öznitelikler, `chain`+`chain_index` ile zincir sırası) bölünür ve yüzgeç nesnesine bağlanır.
- **Kilit:** `turret_up` 0→0,4 kapağı açar, 0,4→1 asansör; pan/tilt yalnız `turret_up` > 0,9 iken etkili (sürücülerde). Ek noktalar: `pt_cam_turret`, `pt_cam_side_L/R`. Montaj Append ile kurulur.
- **`dart_spin`:** 0 duruyor, 1 tam devir hızında (görsel dönüş).

## Taret kaldırıldı (2026-12-21)

`hatch`, `turret_up`, `turret_pan`, `turret_tilt`, `dart_spin` özellikleri; `pt_dart`, `pt_cam_turret` noktaları ve yukarıdaki taret kilidi maddesi **geçersiz**. `pt_ir_gun` ve `pt_laser_dot` burunda sabit, ileri bakar (≈ 3° yukarı). Üstteki tablolarda bu satırlar yalnız tarih için duruyor.

## Vinç ve duman kaldırıldı, yüzgeç beklemede (2026-12-21)

`winch`, `smoke` özellikleri; `pt_hook`, `pt_smoke_tail`, `pt_smoke_under` noktaları **geçersiz**. `fin` şimdilik sabit (yüzgeçler dik); yeni mekanizma seçilince anlamı yeniden yazılır.

## Yüzgeç: geriye katlanma (2026-12-21)

`fin` 0 = park: yüzgeç ön uçtaki enine mil etrafında geriye yatmış, üst kenarı yere paralel (gövdeye gömülmez); 1 = sürüş: dik. Önceki "dik ve sabit" maddesi geçersiz.

## Yüzgeç: hıza göre açılan arka kesim (2026-12-21, öncekinin yerine)

Eksen yüzgeç ön ucundan ≈ %40 geride; eksenin önü sabit ve gövdeyle aynı hizada. `fin` 0…1 → arka kesimin açısı 7°…14° (üst kenar yatayına göre); 0 = park/duruş, 1 = en yüksek hız. Panel `fin`'i hızdan doğrusal hesaplar.

## Servis kapakları, iç iskelet, bölge kartları (2026-12-21)

Karar: `kapaklar.md` başındaki “Karar (2026-12-21)”. Mevcut özellik ve `pt_*` adları **değişmedi**; aşağıdakiler eklendi.

Yeni özellikler (`BAT_Kontrol["…"]`, float 0…1, varsayılan 0, library override ile yazılabilir). Hepsi **elle** açılan servis kapaklarıdır (servo yok); sürüşte 0 kalır.

| Özellik | 1 = | Eksen (gizli, sanal eksenli yay‑ray menteşe) | Rig mafsalı | Birlikte dönenler |
|---|---|---|---|---|
| `hood_nose` | burun kaputu 55° açık | enine, s = 15,9 cm (kaputun arka kenarı); önü kalkar | `rig_hood_nose` | `body_hood_nose`, `hinge_tongue_nose` |
| `hood_mid` | orta kaput 62° açık | enine, s = 33,8 cm (iskeletin T2 kirişi); önü kalkar | `rig_hood_mid` | `body_hood`, `hinge_tongue_hood`, `led_hood`, `cob_hood`, `carrier_hood`, `kb_govde_H2`, **`LED_chain1`** |
| `hood_deck` | güverte kapağı 62° açık | **aynı eksen** (s = 33,8); arkası kalkar → ikisi birlikte V | `rig_hood_deck` | `body_deck`, `hinge_tongue_deck` (hava freni ve menteşesi güverteyle taşınır) |
| `rear_service` | arka servis kapağı 92° aşağı | enine, stop bandının alt kenarı hizasında kapağın alt kenarı (z ≈ 4,7 cm) | `rig_rear_service` | `body_service_R`, `cam_glass_rear`, `win_ir_B` |
| `charge_flap` | şarj kapağı 105° açık | enine, s = 51,2 cm (hava freni panelinin arka kenarı); arkası kalkar | `rig_charge_flap` | `body_charge_flap` |

Sürücü: `rotation_euler[0] = özellik × radians(açı) × yön` (tek değişkenli basit ifade). `hood_mid` ile `hood_deck` aynı eksende ters yöne döner; ikisi 1 iken açıklık V biçimindedir (iç açı 56°).

Kurallar (panel uygular, model sınamaz):

- Sürüş modunda beş özellik de 0 yazılır. `hood_deck` > 0 iken `airbrake` 0 kalmalı değil (birlikte çakışmıyor), ama gerçek araçta güverte açıkken fren servosu sökülmez; panel isterse kilitleyebilir.
- `LED_chain1` (kaput şeritleri, 56 px) artık `rig_hood_mid` çocuğu: kaput açılınca piksel noktaları da döner. Zincir sırası, `zone/side/pos/color` öznitelikleri, `led_count` = 288 ve `led_chains` = "70,56,112,50" (2026-12-23, gerçek şerit ölçüsü).

Kaldırılan / adı değişen nesneler (oyun bunlara adla bakıyorsa güncellemeli):

| Eski | Yeni |
|---|---|
| `body_nose_C` | `body_bumper_F` (V bandının altı) + `body_hood_nose` (üstü, kaput) |
| `body_hatch` (yan şarj kapağı) | yok; şarj `body_charge_flap` + `charge_port` |
| `body_tail_*`, `body_bumper_R*` | yeniden bölündü: `body_tail_C/L/R` (stop bandının üstü), `body_service_R`, `body_bumper_R/RL/RR` (altı) |
| `body_board` (gövde LED kartı) | `backbone_board` (omurga kulesi) + `zone_F`, `zone_M`, `zone_R` |
| `ubec_led_a`, `ubec_led_b`, `bec_servo_6v` | yok (bölge kartlarındaki yerel dönüştürücüler) |
| `xt60_switch` | `power_switch` (MOSFET yumuşak anahtar; düğme burun panelinde) |
| `kb_kat_U4`, `kb_kat_P8…P12` | `kb_kat_C0` (CAN), yok |
| — | yeni katman `iskelet`: `frame_tubes(_on/_arka)`, `frame_nodes(_T0/_T2/_T3/_K)`, `frame_hoops`, `frame_hinges(_T1)`, `frame_dayama`, `frame_nose_cradle`, `frame_zone_tray`, `nose_panel`, `nose_panel_port`, `zone_ports`, `hinge_tongue_*` |

Gövde 21 parça: `body_bumper_F/FL/FR`, `body_hood_nose`, `body_nose_L/R`, `body_hood`, `body_deck`, `body_airbrake`, `body_side_L/R`, `body_haunch_L/R`, `body_tail_C/L/R`, `body_charge_flap`, `body_service_R`, `body_bumper_R/RL/RR`.

`mass_kg` iskeletle birlikte 0,19 kg arttı (rig yazar). Diğer fiziksel değerler, `pt_*` noktaları ve sensör konumları aynı.

Sınama: `tools/sozlesme_test.py` beş yeni özelliği 0 / 0,5 / 1 değerlerinde ve birlikte pozlarda (V açık, V yarım, güverte + fren, arka servis + şarj, hepsi açık, burun kaputu + kalkan) kablolar dahil bütün parçalarla çarpışmaya karşı dener.

## Park sensörleri (2026-12-22)

Karar ve ayrıntı: [`../park-sensorleri.md`](../park-sensorleri.md). Mevcut özellik ve `pt_*` adları **değişmedi**; `pt_sonar_FL / FC / FR / R` eski adlar olarak duruyor (konumları eski yarıklarda). 12 nokta eklendi:

| Ad | Yer | Yön (0° = ileri, + sağa) | Bölge kartı / kanal |
|---|---|---|---|
| `pt_park_F1`, `pt_park_F4` | ön köşe tamponları (dış) | ∓35° | `ZONE_F` / 0, 3 |
| `pt_park_F2`, `pt_park_F3` | ön tampon kanatları (iç) | ∓15° | `ZONE_F` / 1, 2 |
| `pt_park_SFL`, `pt_park_SFR` | yan panel, ön tekerin arkası | ∓82° | `ZONE_M` / 0, 3 |
| `pt_park_SRL`, `pt_park_SRR` | yan panel, arka tekerin önü | ∓105° | `ZONE_M` / 1, 2 |
| `pt_park_R1`, `pt_park_R4` | arka köşe tamponları, pah yüzü (dış) | ∓152,3° | `ZONE_R` / 0, 3 |
| `pt_park_R2`, `pt_park_R3` | arka köşe tamponları (iç) | ∓170° | `ZONE_R` / 1, 2 |

2026-12-22 akşam: yönler ve kart dağılımı değişti (adlar aynı); ayrıntı `park-sensorleri.md` “Sürüm 2” notu.

- Empty, yerel −Y = ışın yönü (diğer `pt_*` ile aynı); özellikler `range` = 1,5 (m), `cone` = 35 (yatay yarı açı, derece; düşey yarı açı 20°).
- Sıra: `F1`…`F4` ve `R1`…`R4` aracın **solundan sağına**. Hepsi gövdeye bağlıdır (`body_pitch` / `body_roll` ile oynar); açılan kapaklarda nokta yok.
- Nesneler `park_<AD>` (katman `10_Park`), kesin konumlar `anchors.json → park.sensorler`.
- Panel için ölçüm sırası: aynı anda yalnız kanal 0 + 3, 1 + 4, 2 + 5 ateşler; çevrim 37,5 ms. Kör bölge ≈ 6–15 cm (belgede).

Eski → yeni eşleme (panelin eski 4 dilimli göstergesi için):

| Eski nokta | Yeni |
|---|---|
| `pt_sonar_FL` | `pt_park_F2` (yedek `F1`, `SFL`) |
| `pt_sonar_FC` | en küçüğü: `pt_park_F2`, `pt_park_F3` (tam karşılığı yok: ikisi de 27° dışa bakar) |
| `pt_sonar_FR` | `pt_park_F3` (yedek `F4`, `SFR`) |
| `pt_sonar_R` | en küçüğü: `pt_park_R2`, `pt_park_R3` |

## Opsiyonlar ve kaldırılan noktalar (2026-12-22, mimari-tur3 § 2b)

- Opsiyon anahtarları `blender/v3/moduller.json → opsiyon` içinde: `sht40, su, kapak_algi, sarj_kapak_servo, yuzgec_servo, hava_freni, kalkan, ses`. Başlangıç sürümünde hepsi kapalı.
- `fin`, `airbrake`, `shield` özellikleri `BAT_Kontrol`'de durur; opsiyonu kapalıyken sürücüsü yoktur, değer değişince hiçbir parça oynamaz. `fin_*`, `body_airbrake`, `rig_fin_*` düğümleri sabit olarak kalır; servo, kol, çubuk ve kalkan parçaları üretilmez.
- Kaldırılan noktalar: `pt_tof_L`, `pt_tof_R`, `pt_lidar`, `pt_ir_rx_F/B/L/R`, `pt_cam_side_L/R`. `pt_speaker` yerinde (hoparlör opsiyonu kapalıyken de).
- `tools/sozlesme_test.py` ve `tools/alt_taban_test.py` opsiyonu `moduller.json`'dan okur; `BAT_OPSIYON=hepsi` ile hepsi açık sayılır.
- Deneme derlemesi: `BAT_OPSIYON=hepsi BAT_OUT=<klasör> Blender -b -P build.py -- --no-render` (depodaki `out/` ve `moduller.json` ezilmez).
