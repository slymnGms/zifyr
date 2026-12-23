# Zifyr: alt taban, sızdırmazlık ve havalandırma

22 Aralık 2026. Kapsam: iskelet ile gövdenin birleştiği zeminin kapatılması (su, toz), gövde içinin soğutulması.
Sayılar `blender/v3/tools/havalandirma_hesap.py --model` çıktısıdır (açıklık alanları modelden ölçülür); kabuller o
dosyanın başında durur, ölçüm geldikçe yalnız orası değişir. Modeldeki karşılığı: `src/alt_taban.py`,
`src/havalandirma.py`; görseller `previews/26_alt_taban.jpg` ve `previews/27_hava_akisi.jpg`;
sınama `tools/alt_taban_test.py`.

> **Isı tablosu eski elektrik düzenine göredir** (UBEC’ler, USB-C şarj modülü, LiDAR). Bunlar başlangıç sürümünde yok; yeni model bitince hesap yeniden çalıştırılacak. SHT40 (`sht40`) ve su pedleri (`su`) opsiyondur, başlangıçta takılmaz; o zaman fan kart ve Pi sıcaklığına göre döner. Şarj cihazı araçta değildir: T_şarj sensörü yoktur. **Fanı ve devrini ZONE_F değil ANA KART sürer** (X6, GPIO 7 ve 8).

## 1. Karar özeti

- **Hedef IPX4** (her yönden sıçrayan su), toz için süzülmüş pozitif basınç. Daldırma, basınçlı yıkama ve 12 mm'den
  derin su hedef dışı. Sınanmış bir sınıf değil, tasarım hedefidir.
- **Üç bölge.** Gerçek arabadaki kabin / motor bölmesi / davlumbaz ayrımı:
  **kuru kat** (elektronik katının üstü: Pi, güç kartı, bölge kartları; ön perdenin arkası, yalnız süzülmüş hava),
  **yarı ıslak şasi bölmesi** (katın altı: motor, ESC, servo, pil; alt panellerle sıçramadan korunur, drenajlı),
  **ıslak aks bölmeleri ve teker yuvaları** (salıncak açıklıkları; korunmaz).
- **Alt taban: 4 panel**, 2 mm PETG, toplam 445 cm², ≈ 113 g. Alt yüzleri şasi plakasının alt yüzüyle aynı düzlemde:
  yerden yükseklik değişmez. Aks bölmeleri (salıncak, şaft, rot, amortisör) açık kalır.
- **Hava yolu tek ve kademeli**, bilgisayar kasası gibi önden arkaya: burun paneli giriş ağızları ve ön aks bölmesi →
  **emiş ünitesi** (ön amortisör kulesinin arkasında, diferansiyelin üstünde; filtre kaseti + fan) → **köprü kanalı**
  (iki gövde direğinin arasından, direksiyonun üstünden) → **ön perde** (katın ön kenarındaki göğüs sacı) → kuru kat
  → kat kenarlarından şasi bölmesi → kuyruk paneli panjuru ve arka aks bölmesi. Temiz hava önce hassas parçaya,
  sıcak hava en son dışarıya gider; toz içeri yalnız filtreden girebilir.
- **Fan: tek 50 × 50 × 15 mm, 12 V** (Sunon MF50151V1 sınıfı), 3S pil hattından, ANA KART üzerinde PWM. İlk taslaktaki
  2 × 40 mm fan iskelet geldikten sonra sığmadı: ön aksın çevresinde üst rot yatakları, amortisörler, rot kolları ve
  gövde direkleri var; ortadaki tünel 5,5 × 5 cm. Tek 50 × 15 fan bu yolda iki 40 × 10 fandan fazla hava verir.
- **En büyük ısı kaynağı LED'ler** (tam beyazda içeride ≈ 43 W: şerit + düşürücü kaybı), ardından bölge kartları.
  Yazılım, çıkış havası 45 °C'yi geçerse parlaklığı kısar; fan büyütmekten daha etkili.

## 2. Araştırma

### Gerçek araç: alt taban ve soğutma
- Soğutma havası yüksek basınçtan alınır, alçak basınca atılır: ön tampon durma noktası → radyatör → kaput üstü,
  ön teker arkası ya da araç arkası. Alt kaplama (belly pan) motor bölmesinin altında alçak basınç yaratıp havayı
  aşağı çeker; kaput çıkışları ısıyı iyi atar; bölmeye alttan basınç veren açıklık ters etki yapar.
  ([Rennlist, motor bölmesi soğutma](https://rennlist.com/forums/924-931-944-951-968-forum/518490-engine-bay-cooling.html),
  [Fiesta ST forumu, havalandırmalı alt kaplama](https://fiestastforum.com/threads/front-undertray-vented.4848) — forum
  deneyimi, ölçüm değil.)
- Difüzör, alt akışı hızlandırıp basıncı düşürür; en düşük basınç düz tabanla difüzörün birleştiği boğazdadır.
  Çıkış panjurunu boğazın hemen arkasına koymak bu yüzden mantıklı.
  ([Wikipedia: Diffuser (automotive)](https://en.wikipedia.org/wiki/Diffuser_(automotive)),
  [Symscape: underbody tunnels and diffusers](https://www.symscape.com/blog/secrets_of_diffusers.html))
- Alt kaplamalar sızdırmaz değildir: sıçramayı keser, drenaj deliği bırakır; sızdırmaz olan kabindir. Bizde de
  sızdırmazlık sınırı alt panel değil, elektronik katıdır.

### RC araç: su geçirmezlik pratiği
- Yaygın çözüm bütün aracı kapatmak değil: su geçirmez ESC ve servo + contalı alıcı kutusu + kablo çıkışında
  kauçuk rakor. Koruma sınıfı ancak kablo ve anten geçişleri de sınandıysa anlamlıdır.
- IEC 60529: IPX4 her yönden sıçrayan su, IPX5 su jeti, IPX7 geçici daldırma. Sınıflar birbirini kapsamaz
  (IPX7 olan IPX5 olmayabilir). ([Wikipedia: IP code](https://en.wikipedia.org/wiki/IP_code),
  [IEC 60529 metni](https://law.resource.org/pub/us/cfr/ibr/inc/iec/iec.60529.2013.pdf))
- Sonuç: şasideki parçalar (ESC, direksiyon servosu) su geçirmez sınıftan seçilir; Pi ve kartlar için kuru kat
  bizim "alıcı kutumuzdur".

### Bilgisayar kasası: hava akışı
- Pozitif basınç (giriş > çıkış): fazla hava aralıklardan dışarı sızar, toz yalnız filtreden girer; filtre
  temizlenebilen parçadır. Negatif basınç daha güçlü akış verir ama tozu her aralıktan emer.
  ([Tom's Hardware, pozitif / negatif basınç](https://www.tomshardware.com/desktops/pc-building/how-to-optimize-your-pcs-airflow-using-positive-vs-negative-pressure),
  [Digital Trends, kasa hava akışı](https://www.digitaltrends.com/computing/pc-case-airflow-explained/))
- Etiketteki akış engelsiz ölçülür. Filtre, ızgara ve dar kanal arkasında belirleyici olan statik basınçtır; iki fan
  yan yana iki kat akış vermez. Bu yüzden aşağıda fan eğrisi ile yol direncinin kesişimi hesaplandı.
- Fan verileri: NF-A4x20 5V PWM 9,4 m³/h, 2,26 mmH₂O, 14,9 dB(A), 0,42 W
  ([Noctua](https://noctua.at/en/nf-a4x20-5v-pwm/specification)); NF-A4x10 5V PWM 8,9 m³/h, 1,95 mmH₂O, 19,6 dB(A)
  ([Noctua](https://noctua.at/en/nf-a4x10-5v-pwm/specification)); Sunon MF40200V1 8,9 CFM, 0,22 inH₂O, 25,5 dB(A),
  0,75 W ([DigiKey](https://www.digikey.ca/en/products/detail/sunon-fans/MF40200V1-1000U-G99/7927777)).

### Pi 5 ve nefes alma
- Pi 5 boşta 4–5 W, tepe ≈ 12 W; fanlı soğutucu 67,5 °C'de hızlanır, kısma 80–85 °C'de başlar.
  ([Raspberry Pi: heating and cooling Raspberry Pi 5](https://www.raspberrypi.com/news/heating-and-cooling-raspberry-pi-5/))
  Pi'nin kendi Active Cooler'ı kalır; gövde fanları ona taze hava getirir.
- Kapalı kutularda basınç dengeleme membranı (ePTFE) hem basıncı eşitler hem yoğuşmayı azaltır; vidalı M12 tipler
  IP65–IP67 sınanmıştır. ([Gore PolyVent Screw-In veri sayfası](https://kr.gore.com/system/files/2025-04/gore-ptv-screwin-datasheet-en.pdf))
  Bizim kuru kat fanla havalandığı için membran yalnız tam kapalı kutulara gerekir: şarj modülü kutusu.
- Seçilen fan sınıfı: Sunon MF50151V1 (alınacak kod 1000U-**G99**, 3 telli; değerler A99 sayfasından), 50 × 50 × 15 mm, 12 V (çalışma aralığı 4,5–13,8 V), 17 CFM (28,9 m³/h),
  0,23 inH₂O (57 Pa), 33 dB(A). ([DigiKey ürün sayfası](https://www.digikey.com/en/products/detail/sunon-fans/MF50151V1-1000U-A99/7652225))
  3S pil 9,9–12,6 V verdiği için fan doğrudan pil hattından beslenebilir; başka gerilimdeki değerler fan yasalarıyla
  ölçeklendi (Q ∝ V, p ∝ V²), ölçüm değildir.

## 3. Isı bütçesi

Kapalı gövde iç hacmi modelden ölçüldü (`montaj.blend`, 2,5 mm ızgarada yukarı ışın): tabandan kabuğa ≈ 13,9 L;
teker yuvaları (≈ 2,9 L) düşülünce ≈ 11 L, parçalar (≈ 2 L) çıkınca **serbest hava ≈ 9 L** (kat üstü ≈ 5,5 L brüt).
Dışa bakan kabuk ≈ 0,25 m². Fan seyirde bu hacmi dakikada yaklaşık 26 kez değiştirir.

Kabuller: 30 °C hava (ρ 1,16 kg/m³, cp 1005 J/kgK); düşürücü verimi 0,88; LED akımları `anchors.json`
(en kötü 17,52 A, varsayılan sahne 10,47 A); LED gücünün % 70'i ısı, onun yarısı içeride kalır (şerit kabuğa yapışık);
motor kaybının yarısı yatağından alüminyum şasi plakasına, oradan alt akışa gider. Motor ve ESC kayıpları tahmindir
(ortalama 8 A seyir, verim 0,85 / 0,96); ESC telemetrisiyle ölçülünce düzeltilecek. Bölge kartları satırı iskelet
arayüzünden (`iskelet.arayuz.isi_kaynaklari`) alındı: tipik 11,5 W, tepe 21,5 W; park gösteride ikisinin ortası.
Bölge kartlarındaki düşürücüler UBEC'lerin yerini alıyorsa "UBEC kaybı" satırıyla çift sayım olur; bütçe bu yüzden
güvenli tarafta.

| Kaynak | Bölge | Park, gösteri (LED tam beyaz) | Seyir (varsayılan sahne) | Sert sürüş | USB-C şarj (araç duruyor) |
|---|---|---:|---:|---:|---:|
| Pi 5 (SoC + PMIC + USB) | ust | 8,0 | 10,0 | 12,0 | 4,0 |
| Pi düşürücü 5 V / 5 A kaybı | ust | 1,1 | 1,4 | 1,6 | 0,5 |
| UBEC-A + UBEC-B kaybı | ust | 11,9 | 7,1 | 7,1 | 0,7 |
| LED şeritleri (içeri kalan pay) | ust | 30,7 | 18,3 | 18,3 | 1,8 |
| Taşıyıcı kart, USB hub, amfi, kameralar, LiDAR, sonar | ust | 6,0 | 6,0 | 6,0 | 2,0 |
| Bölge kartları ZONE_F/M/R (3 adet) | ust | 16,5 | 11,5 | 11,5 | 3,5 |
| Servolar + 6 V BEC | ust | 1,0 | 2,5 | 4,0 | 0,0 |
| ESC (150 A sınıfı, kısmi gaz) | alt | 0,5 | 4,0 | 9,0 | 0,0 |
| Motor 4074 (içeri kalan pay) | alt | 0,0 | 7,0 | 15,0 | 0,0 |
| USB-C PD şarj modülü (60 W, verim 0,92) | alt | 0,0 | 0,0 | 0,0 | 5,2 |
| Pil (şarjda iç direnç) | alt | 0,0 | 0,6 | 1,5 | 0,5 |
| **Toplam (W)** | | 75,7 | 68,4 | 86,1 | 18,2 |
| Kabuk + şasi plakasından pasif (W, ΔT 15 °C) | | 8,2 | 10,8 | 11,4 | 8,2 |
| **Havanın taşıması gereken (W)** | | 67,5 | 57,6 | 74,7 | 10,0 |
| **Gereken akış (m³/h)** | | 13,9 | 11,9 | 15,4 | 2,1 |
| Pasif kayıp sayılmazsa (m³/h) | | 15,6 | 14,1 | 17,7 | 3,7 |

Hesap: Q = P / (ρ · cp · ΔT). Örnek, seyir: 57,6 W / (1,16 × 1005 × 15) = 3,29 × 10⁻³ m³/s = **11,9 m³/h**.

## 4. Hava yolu direnci ve fan seçimi

Yol direnci Δp = Σ K · ½ρ(Q/A)². Alanlar modelden ölçülür; K katsayıları el kitabı mertebesinde tahmindir.
En dar yer filtredir (19 cm²): tünel kesiti başka büyüklüğe izin vermiyor.

| Hava yolu elemanı | Alan (cm²) | K | Hız (m/s) | Δp (Pa) |
|---|---:|---:|---:|---:|
| Giriş: burun paneli ağızları + labirent, ön salıncak açıklıkları | 34 | 3,0 | 0,82 | 1,18 |
| Filtre kaseti (naylon elek + 30 PPI sünger 5 mm) | 19 | 6,0 | 1,44 | 7,19 |
| Fan çerçevesi (50 mm) | 12 | 1,0 | 2,23 | 2,89 |
| Köprü kanalı (direkler arası) ve perde ağzı | 23 | 1,2 | 1,20 | 1,00 |
| Kat üstü geçiş, kat kenarından şasi bölmesine iniş | 26 | 1,5 | 1,09 | 1,03 |
| Çıkış: kuyruk panjuru + arka salıncak açıklıkları | 50 | 2,5 | 0,55 | 0,44 |
| **Toplam (10 m³/h'te)** | | | | **13,7** |

Araç hızı da basınç verir: giriş burun altında, çıkış kuyruk dibinde; basınç katsayısı farkı 0,5 alındı (ölçülmedi).
4 m/s'de 4,6 Pa, 7 m/s'de 14 Pa. Fan eğrisi doğrusal alındı (p = p_max · (1 − Q/Q_max)); gerçek eksenel fanın orta
bölgede çukuru olduğundan sonuçlar ± % 15 okunmalı.

| Fan | Adet | Serbest akış (m³/h) | En yüksek basınç (Pa) | dB(A) | W | Park, gösteri (LED tam beyaz): Q / ΔT | Seyir (varsayılan sahne): Q / ΔT | Sert sürüş: Q / ΔT | USB-C şarj (araç duruyor): Q / ΔT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sunon MF50151V1 50×15, 3S nominal 11,1 V | 1 | 26,7 | 48,8 | 31,0 | 0,75 | 13,3 m³/h · 15,6 °C | 14,2 m³/h · 12,9 °C | 15,8 m³/h · 14,7 °C | 13,3 m³/h · 3,7 °C |
| Aynı fan, boş pil 9,9 V | 1 | 23,8 | 38,8 | 28,0 | 0,60 | 11,9 m³/h · 17,2 °C | 12,8 m³/h · 14,0 °C | 14,6 m³/h · 15,7 °C | 11,9 m³/h · 4,1 °C |
| Aynı fan, %50 PWM (yaklaşık 6 V eşdeğeri) | 1 | 14,4 | 14,2 | 20,0 | 0,25 | 7,2 m³/h · 26,3 °C | 8,7 m³/h · 19,4 °C | 11,2 m³/h · 19,6 °C | 7,2 m³/h · 6,3 °C |
| Noctua NF-A4x10 5V PWM (40 mm, adaptörle tek) | 1 | 8,9 | 19,1 | 19,6 | 0,25 | 6,3 m³/h · 29,2 °C | 7,5 m³/h · 21,8 °C | 9,6 m³/h · 22,2 °C | 6,3 m³/h · 7,0 °C |

**Seçim: 1 × 50 × 50 × 15 mm, 12 V, 3 telli (Sunon MF50151V1-1000U-G99; A99 iki tellidir, devir ölçmez).** Nominal pilde seyir 12,9 °C,
sert sürüş 14,7 °C, şarj 3,7 °C. "Park + tam beyaz" 15,6 °C ile hedefin yarım derece üstünde; orada LED kısma devreye
girer. Boş pilde (9,9 V) park 17,2 °C. Tam devirde 33 dB(A): sessiz değil, bu yüzden eğri çoğu zaman % 50'nin altında
tutar; % 50'de seyir 19,4 °C'ye çıkar, yani sıcak günde fan duyulur.

Dürüst sınırlar:
- **Tek fan, yedek yok.** Fan durursa hava yalnız araç hızıyla geçer; bölge kartı LED tavanını % 40'a indirir ve
  uyarı verir.
- **5 V'tan beslenirse yetmez** (Q ve basınç düşer): ZONE_F fan başlığında pil gerilimi (ya da 12 V) gerekir.
  40 mm 5 V fan (Noctua NF-A4x10) adaptör çerçevesiyle takılabilir ama seyirde 21,8 °C verir.
- Fan değerleri satıcı listesinden, 12 V içindir; başka gerilimler ölçekli.
- 20 mm kalın 40 mm çift fan ya da 60 mm fan sığmıyor (kule arkası ile gövde direkleri arası 19,5 mm; tünel 55 mm).

## 5. Sızdırmazlık

| Yer | Çözüm | Modelde | Neden |
|---|---|---|---|
| Gövde alt kenarı ↔ alt panel | Panel kenarı gövde kenarının altına biner, arada **1 mm düz TPU 95A conta**; içeride panelden yükselen **4 mm labirent dili** | `alt_conta`, panel dili | Yanal sıçrama düz derzden içeri yürümesin; sökülebilir |
| Alt panel ↔ şasi yan koruması | Panel iç kenarında TPU dudak | `alt_conta` | Şasi esner; sert derz çatlar, dudak takip eder |
| Alt panel ↔ iskelet | Eşik kirişlerindeki M3 gömme somunlara 5'er vida (iskelet arayüzü `esik_L/R_0..4`); iç kenarda şasi yan korumasına 3'er vida | `alt_vida` | Panel gövdeye değil iskelete bağlı: gövde parçası sökülünce taban yerinde kalır |
| Ön perde ↔ davlumbaz iç duvarları | TPU dudak; perde üstü kaput contasına dayanır | `on_perde`, `hava_conta` | Islak ön aks bölmesini kuru kattan ayırır |
| Tavan kablo şeritleri ↔ ön perde | Perdenin üst köşelerinde **yarık zarlı TPU rakor** | `rakor_tavan_L/R` | Omurga kabloları perdeyi sızdırmadan geçer |
| Kat çevresi ↔ iskelet rafı | **EPDM kapalı gözenek şerit 3 × 6 mm**, % 25–30 sıkışma | iskelet tarafında | Kuru katın yan ve arka contası |
| Üç kaput ve servis kapağı | Kapak çevresinde iskelette **oluk** + TPU dudak; oluk suyu teker yuvasına akıtır | iskelet / gövde tarafında | Gerçek araç kaput oluğu; conta tek başına bırakılmaz |
| Fiş ağızları | Kuru kattaki soketlerin ağzı aşağı ya da yana; şasideki XT60 / XT30 ve motor uçlarına dielektrik gres | kablo tarafında | Açık ağız su biriktirmesin |
| Aks geçişleri (şaft, salıncak, rot, amortisör) | Kapatılmaz; ıslak bölge | açık bölge, `alt_taban.acik_bolge` | Hareketli geçişe conta sürtünme ve aşınma demek |
| Hava girişi | Burun panelinde alttan iki ağız, üstünde kapalı kutu + sıçrama sacı (iki dönüş); iskeletin `burun_sol` / `burun_sag` boş hacimlerinde | `giris_labirenti_L/R`, `sensor_su_L/R` | Su yukarı düz çıkamaz; ıslanınca fan durur |
| Emiş ünitesi | Yerden 6 cm yukarıda, filtre yüzü öne (kule arkasına) bakar; üstü kaset kapağı + conta | `fan_govdesi`, `filtre_kaseti` | Sıçrama filtreye doğrudan ulaşmaz |
| Hava çıkışı | Kuyruk panelinde 8 enine yarık, önlerinde 35° kanat | `cikis_panjuru` | Önden gelen sıçrama kanada çarpar, hava arkadan çıkar |
| Drenaj | Panellerde 12 adet **Ø 4 mm delik, üstünde labirent şapka** | `alt_drenaj` | İçeri giren su ve yoğuşma kalmasın |
| Nefes | Şarj modülü kutusunda **M12 ePTFE membran** | iskelet tarafında | Kapalı kutu ısınıp soğurken conta emip su çekmesin |
| Kartlar | Pi hariç bütün kartlara akrilik koruyucu kaplama; Pi'ye yalnız alt yüz | — | Yoğuşmaya karşı ikinci savunma |

**Sınırlar.**
- IPX4 sınanmış değil. Aks bölmeleri ve teker yuvaları ıslanır; oradaki parçalar zaten açık hava parçasıdır.
- Filtre ıslak ön aks bölmesinden emer. Sıçrama doğrudan gelmez ama sis ve ince toz filtreye yüklenir: sünger ayda bir
  yıkanır.
- Kuyruk panelinde labirent dili yok (yer yok: tampon parçaları panelin hemen üstünde); orada yalnız düz conta var.
  Orta panellerde dil, gövde dikiş flanşlarının geçtiği yerlerde kesik (uzunluğun % 16'sı), burunda % 27'si.
- Fan çalışırken su birikintisinden geçmek giriş ağzına su çektirebilir: su sensörü ıslaksa fan durur.
- Basınçlı su, daldırma, kum fırtınası kapsam dışı. Gövde üstündeki hoparlör ızgarası labirentli ve drenajlı olmalı
  (gövde tarafında).

## 6. Fan sürüşü ve sensörler

| Sensör | Yer | Tip | Okuyan |
|---|---|---|---|
| T_giriş | köprü kanalının üstü, ucu kanalın içinde | SHT40 (sıcaklık + nem), opsiyon | ANA KART (X6) |
| T_çıkış | kuyruk, `kuyruk_sol` boş hacmi | SHT40, opsiyon | ZONE_R |
| T_güç | 5 V güç kartı soğutucusu | NTC 10 k B3950, yapıştırma | ZONE_M |
| T_ESC | ESC telemetrisi, yoksa soğutucuda NTC | NTC / telemetri | ZONE_M |
| T_Pi | SoC | dahili | Pi |
| Su | giriş labirenti, sol ve sağ | iletkenlik pedi (iki uç), opsiyon | ANA KART (X8) |
| Fan devri | fanın takometre ucu | açık kolektör | ANA KART (X6) |

Fanı ANA KART sürer: pil hattından sigortalı besleme, alçak taraf MOSFET, 25 kHz PWM, takometre girişi. Eğri,
ΔT = T_çıkış − T_giriş ve en sıcak parçaya göre:

| Durum | PWM |
|---|---|
| ΔT < 4 °C ve bütün parçalar < 45 °C | % 0 (fan durur) |
| ΔT 4 → 12 °C | % 35 → % 100 doğrusal, 2 °C histerezis (3 telli fan % 30'un altında kalkmayabilir) |
| T_Pi > 70 °C, T_güç > 70 °C ya da T_ESC > 80 °C | % 100 |
| Kontak kapandıktan sonra | 60 s % 50 (ısı boşaltma), sonra durur |
| Su sensörü ıslak | % 0, 20 s sonra yeniden dener |
| T_çıkış > 45 °C | LED parlaklık tavanı her 1 °C için % 10 iner (en az % 40) |
| Fan devri 0 ve PWM > % 35, 3 s | teşhis ekranında uyarı, LED tavanı % 40 |

ANA KART sıcaklıkları 1 Hz yayınlar; Pi yalnız LED tavanını ve teşhis ekranını yönetir. Pi kilitlenirse
fan eğrisi ANA KART’ta çalışmaya devam eder.

## 7. Bakım

- Filtre kaseti burun kaputu açılınca yukarı çekilir (araç çevrilmez); sünger yıkanır, ayda bir ya da tozlu
  sürüşten sonra. Teşhis ekranı, aynı PWM'de ΔT'nin yükselmesinden "filtre dolu" uyarısı çıkarabilir.
- Alt paneller alttan sökülür: orta paneller 6–7 vida, burun 7, kuyruk 2. Drenaj delikleri kürdanla açılır.
- TPU contalar yılda bir kontrol; kalıcı ezilme % 50'yi geçtiyse yeniden basılır.

## 8. Modeldeki parçalar ve sınama

| Modül | Nesneler |
|---|---|
| `alt_taban` (katman `8_AltTaban`) | `alt_panel_burun`, `alt_panel_orta_L`, `alt_panel_orta_R`, `alt_panel_kuyruk`, `alt_conta`, `alt_drenaj`, `alt_vida` |
| `havalandirma` (katman `9_Havalandirma`) | `fan_govdesi`, `filtre_kaseti`, `fan_emis`, `fan_ara_kart`, `kopru_kanali`, `on_perde`, `hava_conta`, `rakor_tavan_L/R`, `giris_labirenti_L/R`, `sensor_su_L/R`, `cikis_panjuru`, `sensor_T_giris`, `sensor_T_cikis` |

Ölçüler elle yazılmaz: panel çevreleri `govde.blend` ve `sasi.blend` üzerinde ışınla ölçülür, vida yerleri iskelet
arayüzünden gelir. Gövde ya da şasi değişince modül yeniden derlenir, paneller yeni kenara oturur.

`tools/alt_taban_test.py` (kopya `montaj.blend` üzerinde): tam direksiyon (−1 / 0 / +1) × süspansiyon (tam açılma /
orta / tam sıkışma) + çapraz pozlar, toplam 15 poz × 36 hareketli parça; sabit parçalarla kesişim; kablolarla
kesişim; en alt nokta. Sonuç `out/alt_taban_test.json`.
