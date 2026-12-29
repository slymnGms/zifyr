# Zifyr: alt taban, sızdırmazlık ve havalandırma

22 Aralık 2026. Kapsam: iskelet ile gövdenin birleştiği zeminin kapatılması (su, toz), gövde içinin soğutulması.
Sayılar `blender/v3/tools/havalandirma_hesap.py --model` çıktısıdır (açıklık alanları modelden ölçülür); kabuller o
dosyanın başında durur, ölçüm geldikçe yalnız orası değişir. Modeldeki karşılığı: `src/alt_taban.py`,
`src/havalandirma.py`; görseller `previews/26_alt_taban.jpg` ve `previews/27_hava_akisi.jpg`;
sınama `tools/alt_taban_test.py`.

> Isı tablosu bugünkü elektrik düzenine göredir (25 Aralık 2026). SHT40 (`sht40`) ve su pedleri (`su`) opsiyondur, başlangıçta takılmaz; o zaman fan kart ve Pi sıcaklığına göre döner. Şarj cihazı araçta değildir. **Fanı ve devrini ZONE_F değil ANA KART sürer** (X6, GPIO 7 ve 8). Hiçbir sayı ölçülmedi.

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
- **En büyük ısı kaynağı LED'ler** (tam beyazda içeride ≈ 31 W), sert sürüşte ardından motor (17 W) ve Pi (12 W).
  Yazılım, çıkış havası 45 °C'yi geçerse parlaklığı kısar; fan büyütmekten daha etkili.
- **Kaputun altına hava perdesi konmadı.** Katın sağından geçen havayı ana karta çevirmek kartı 1 °C'den az soğutuyor (§ 4).
- **Alt ön bölme kondu.** Ön perde ile kat levhası arasını, şasi bölmesinin ön ağzını ve ön teker yuvalarına açık iki yanı kapatır (§ 9).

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
  Bizim kuru kat fanla havalandığı için membran yalnız tam kapalı kutulara gerekir; bugün araçta öyle kutu yok.
- Seçilen fan sınıfı: Sunon MF50151V1 (alınacak kod 1000U-**G99**, 3 telli; değerler A99 sayfasından), 50 × 50 × 15 mm, 12 V (çalışma aralığı 4,5–13,8 V), 17 CFM (28,9 m³/h),
  0,23 inH₂O (57 Pa), 33 dB(A). ([DigiKey ürün sayfası](https://www.digikey.com/en/products/detail/sunon-fans/MF50151V1-1000U-A99/7652225))
  3S pil 9,9–12,6 V verdiği için fan doğrudan pil hattından beslenebilir; başka gerilimdeki değerler fan yasalarıyla
  ölçeklendi (Q ∝ V, p ∝ V²), ölçüm değildir.

## 3. Isı bütçesi

Kapalı gövde iç hacmi modelden ölçüldü (`montaj.blend`, 2,5 mm ızgarada yukarı ışın): tabandan kabuğa ≈ 13,9 L;
teker yuvaları (≈ 2,9 L) düşülünce ≈ 11 L, parçalar (≈ 2 L) çıkınca **serbest hava ≈ 9 L** (kat üstü ≈ 5,5 L brüt).
Dışa bakan kabuk ≈ 0,25 m². Fan seyirde bu hacmi dakikada yaklaşık 26 kez değiştirir.

Kabuller (hepsi (T), `havalandirma_hesap.py` başında): 30 °C hava (ρ 1,16 kg/m³, cp 1005 J/kgK). Akım ve düşürücü verimi
`elektrik/netlist.json`’dan; LED tam beyaz 17,28 A, varsayılan sahne 10,52 A; LED gücünün % 70'i ısı, onun yarısı içeride kalır
(şerit kabuğa yapışık). GÜÇ KARTI `elektrik/kicad/isi.py` sonuçlarından. Motor kaybının yarısı yatağından alüminyum plakaya
gider; motor akımı ortalama 8 A seyir, 20 A sert sürüş, verim motor 0,85, ESC 0,96. Pil iç direnci 10 mΩ. ESC telemetrisi gelince
düzeltilecek. Bölge, havanın geçiş sırasıdır: burun → üst (kat üstü) → alt (şasi) → kuyruk.

| Kaynak | Bölge | Park, gösteri (LED tam beyaz) | Seyir (varsayılan sahne) | Sert sürüş | Şarj, 3 A (araç duruyor) |
|---|---|---:|---:|---:|---:|
| ZONE_F: LED düşürücüsü + mantık | burun | 3,0 | 2,1 | 2,1 | 0,7 |
| Burun LED’leri (içeri kalan pay) | burun | 7,5 | 4,6 | 4,6 | 0,0 |
| Direksiyon servosu ve fan motoru | burun | 0,8 | 2,9 | 5,1 | 0,2 |
| ANA KART: iki 5 V modül + mantık | ust | 6,7 | 4,6 | 4,6 | 1,2 |
| Pi 5 (USB’deki kameralar dahil) | ust | 8,0 | 10,0 | 12,0 | 4,0 |
| Pi şeridi: 5 V düşürücü + diyot | ust | 0,6 | 0,8 | 0,9 | 0,3 |
| Kaput LED’leri (içeri kalan pay) | ust | 6,0 | 3,7 | 3,7 | 0,0 |
| Yan LED’ler (içeri kalan pay) | ust | 7,7 | 4,7 | 4,7 | 0,0 |
| Park sensörleri (12) ve GNSS | ust | 2,8 | 2,8 | 2,8 | 0,0 |
| GÜÇ KARTI (bakır, sigorta, MOSFET, servo düşürücüsü) | alt | 1,0 | 1,6 | 4,5 | 0,4 |
| ESC (150 A sınıfı) | alt | 0,5 | 3,6 | 8,9 | 0,0 |
| Motor 4274 (içeri kalan pay) | alt | 0,0 | 6,7 | 16,7 | 0,0 |
| Pil (iç direnç) | alt | 1,1 | 2,3 | 7,7 | 0,1 |
| ZONE_R: LED düşürücüsü + mantık | kuyruk | 3,6 | 2,4 | 2,4 | 0,8 |
| Kuyruk ve yüzgeç LED’leri (içeri kalan pay) | kuyruk | 9,6 | 5,9 | 5,9 | 0,9 |
| **Toplam (W)** | | 58,8 | 58,5 | 86,3 | 8,6 |
| Kabuk + şasi plakasından pasif (W, ΔT 15 °C) | | 8,2 | 10,8 | 11,4 | 8,2 |
| **Havanın taşıması gereken (W)** | | 50,7 | 47,7 | 74,9 | 0,5 |
| **Gereken akış (m³/h)** | | 10,4 | 9,8 | 15,4 | 0,1 |
| Pasif kayıp sayılmazsa (m³/h) | | 12,1 | 12,0 | 17,8 | 1,8 |

Hesap: Q = P / (ρ · cp · ΔT). Örnek, seyir: 47,7 W / (1,16 × 1005 × 15) = 2,73 × 10⁻³ m³/s = **9,8 m³/h**.

## 4. Hava yolu direnci ve fan seçimi

Yol direnci Δp = Σ K · ½ρ(Q/A)². Alanlar modelden ölçülür; K katsayıları el kitabı mertebesinde tahmindir.
En dar yer filtredir (19 cm²): tünel kesiti başka büyüklüğe izin vermiyor.

| Hava yolu elemanı | Alan (cm²) | K | Hız (m/s) | Δp (Pa) |
|---|---:|---:|---:|---:|
| Giriş: burun paneli ağızları + labirent, ön salıncak açıklıkları | 37 | 3,0 | 0,76 | 1,00 |
| Filtre kaseti (naylon elek + 30 PPI sünger 5 mm) | 19 | 6,0 | 1,44 | 7,19 |
| Fan çerçevesi (50 mm) | 12 | 1,0 | 2,23 | 2,89 |
| Köprü kanalı (direkler arası) ve perde ağzı | 23 | 1,2 | 1,20 | 1,00 |
| T1 kirişi: kanal ağzının 5 mm önünde, kesitin %30’unu örter | 16 | 2,0 | 1,73 | 3,46 |
| Kat üstü geçiş, kat kenarından şasi bölmesine iniş | 26 | 1,5 | 1,09 | 1,03 |
| Çıkış: kuyruk panjuru + arka salıncak açıklıkları | 48 | 2,5 | 0,58 | 0,48 |
| **Toplam (10 m³/h'te)** | | | | **17,1** |

Araç hızı da basınç verir: giriş burun altında, çıkış kuyruk dibinde; basınç katsayısı farkı 0,5 alındı (ölçülmedi).
4 m/s'de 4,6 Pa, 7 m/s'de 14 Pa. Fan eğrisi doğrusal alındı (p = p_max · (1 − Q/Q_max)); gerçek eksenel fanın orta
bölgede çukuru olduğundan sonuçlar ± % 15 okunmalı.

| Fan | Adet | Serbest akış (m³/h) | En yüksek basınç (Pa) | dB(A) | W | Park, gösteri (LED tam beyaz): Q / ΔT | Seyir (varsayılan sahne): Q / ΔT | Sert sürüş: Q / ΔT | Şarj, 3 A (araç duruyor): Q / ΔT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sunon MF50151V1 50×15, 3S nominal 11,1 V | 1 | 26,7 | 48,8 | 31,0 | 0,75 | 12,4 m³/h · 12,9 °C | 13,1 m³/h · 11,8 °C | 14,6 m³/h · 15,7 °C | 12,4 m³/h · 1,9 °C |
| Aynı fan, boş pil 9,9 V | 1 | 23,8 | 38,8 | 28,0 | 0,60 | 11,1 m³/h · 14,3 °C | 11,9 m³/h · 12,8 °C | 13,5 m³/h · 16,8 °C | 11,1 m³/h · 2,1 °C |
| Aynı fan, %50 PWM (yaklaşık 6 V eşdeğeri) | 1 | 14,4 | 14,2 | 20,0 | 0,25 | 6,7 m³/h · 21,7 °C | 8,0 m³/h · 17,6 °C | 10,3 m³/h · 21,0 °C | 6,7 m³/h · 3,2 °C |
| Noctua NF-A4x10 5V PWM (40 mm, adaptörle tek) | 1 | 8,9 | 19,1 | 19,6 | 0,25 | 6,0 m³/h · 23,6 °C | 7,1 m³/h · 19,4 °C | 9,0 m³/h · 23,4 °C | 6,0 m³/h · 3,4 °C |

**Seçim: 1 × 50 × 50 × 15 mm, 12 V, 3 telli (Sunon MF50151V1-1000U-G99; A99 iki tellidir, devir ölçmez).** Nominal pilde seyir 11,8 °C, sert sürüş 15,7 °C
(hedefin biraz üstünde), park + tam beyaz 12,9 °C. Boş pilde (9,9 V) park 14,3, sert sürüş 16,8 °C. Tam devirde 33 dB(A): sessiz
değil, bu yüzden eğri çoğu zaman % 50'nin altında tutar; % 50'de seyir 17,6 °C'ye çıkar, yani sıcak günde fan duyulur.

İskeletin T1 kirişi köprü kanalının ağzından ≈ 5 mm sonra geçer ve kesitin % 30’unu örter. Bu satır tabloya yeni girdi; akışı ≈ % 7 azaltıyor.

Dürüst sınırlar:
- **Tek fan, yedek yok.** Fan durursa hava yalnız araç hızıyla geçer; bölge kartı LED tavanını % 40'a indirir ve
  uyarı verir.
- **5 V'tan beslenirse yetmez** (Q ve basınç düşer): X6 fan ucunda pil gerilimi (ya da 12 V) gerekir.
  40 mm 5 V fan (Noctua NF-A4x10) adaptör çerçevesiyle takılabilir ama seyirde 19,4 °C verir.
- Fan değerleri satıcı listesinden, 12 V içindir; başka gerilimler ölçekli.
- 20 mm kalın 40 mm çift fan ya da 60 mm fan sığmıyor (kule arkası ile gövde direkleri arası 19,5 mm; tünel 55 mm).

### Kabin içinde hava nereye gidiyor

`tools/hava_benzetim.py`, modeli 3 mm’lik küplere böler ve havayı bunların arasında akıtır (sert sürüş ısısı, 16,4 m³/h; kirişin direnci hesaba girince akış 14,6’ya indi, paylar değişmedi, ΔT’ler ≈ % 10 büyür). Paylar fanın verdiği
havanın yüzdesi; ΔT, fandan çıkan havaya göre, parçanın 3–9 mm çevresindeki hava. İlk üç sütun katın orta kesitinden arkaya geçen, sonraki ikisi
aşağı, ESC ve motora inen havadır; sütunlar toplanınca 100 etmez, çünkü hava yolda iner ve geri döner.

| Durum | Sağ yol | Ana kart üstü | Sol kenar | Ön kenardan aşağı | Pil ağzından aşağı | Kart çevresi ΔT | Pi ΔT | ESC ΔT | Motor ΔT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Perdesiz (bugünkü model) | % 29 | % 14 | % 2 | % 34 | % 14 | 18,0 °C | 33 °C | 9 °C | 54 °C |
| Boylamasına duvar, pil ağzı ile ana kart arası | % 26 | % 15 | % 2 | % 35 | % 17 | 17,6 °C | 34 °C | 9 °C | 54 °C |
| Enine duvar, sağ yolun yarısı | % 27 | % 15 | % 2 | % 35 | % 12 | 17,9 °C | 34 °C | 9 °C | 54 °C |
| İkisi birlikte | % 24 | % 15 | % 2 | % 36 | % 16 | 17,4 °C | 35 °C | 9 °C | 54 °C |
| Sağ yol tam kapalı (yapılamaz, sınır) | % 19 | % 17 | % 2 | % 38 | % 11 | 17,0 °C | 35 °C | 9 °C | 55 °C |
| Perdesiz, ön aks bölmesi çıkış sayılırsa | % 14 | % 9 | % 0 | % 52 | % 13 | 23,3 °C | 53 °C | 14 °C | 94 °C |

- **Perde neden yok:** Hava karta gitmek yerine katın ön kenarından aşağı kaçıyor. Yapılabilir en iyi perde kartın çevresini 0,6 °C soğutur, Pi’yi 1 °C ısıtır, ESC ve motoru değiştirmez. 2,5 mm’lik ızgarada da sonuç aynı: kart 0,7 °C, Pi 0,2 °C. ≈ 15 g ve bir yapıştırma işine değmez.
- **Kat üstündeki havanın** ≈ % 65’i sağdan (pil ağzı ve boş modül yeri), % 31’i ana kart üstünden, % 4’ü sol kenardan geçer.
- **Asıl kayıp önde, ve bu tablo onu az gösterir.** Şasi bölmesi katın altından ön aks bölmesine açıktır (≈ 65 cm²). Ön perde ile kat arasında ≈ 2 cm’lik boşluk var. Perdenin arkasında (burundan 156–190 mm) iki yan da ön teker yuvasına açık: davlumbazın iç duvarı orada bitiyor. Fan havası bu yollardan dışarı kaçar, fan da havasının çoğunu aynı bölmeden çeker; araç dururken ısınan hava geri dönebilir. Tablonun ilk beş satırı önü ve yanları kapalı sayar; son satır yalnız önü açar: havanın yarısı önden çıkar, motor çevresi 54 yerine 94 °C ısınır.
- **Kuru kat o modelde gerçekten kapalı değildi:** teker suyu ve tozu aynı yan açıklıktan kata ulaşabiliyordu. Alt ön bölme bunun için eklendi (§ 9).
- **5 V modüllerinin üstüne kapak koyma, ya da çok açık yap.** Panjurlu kapak denemesinde (38 × 54 mm, 20 mm yüksek, yanları yarı açık, 4,6 W, 14,6 m³/h) modülün çevresindeki hava 0,18’den 0,04 m/sn’ye düştü, ΔT 53’ten 133 °C’ye çıktı. Yarıklar 3 mm’lik kaba küplerle çizildi ve ısının tamamı modüllere verildi: sayı kötümserdir, yön açıktır. Kapağın iki ucu (öne ve arkaya bakan) açık kalmalı ya da yalnız üst süs olmalı; sonra yeniden hesaplanır.
- **Güven:** seçenekler arasındaki fark, tek tek sıcaklıklardan güvenilirdir. Pi değeri 3 mm’de 33, 2,5 mm’de 50 °C çıktı: Pi’nin kendi fanı ve soğutucusu hesapta yok, bu sayı mutlak okunmaz. İnce kablolar, sıcak havanın yükselmesi ve duvardan geçen ısı da yok.
- **Gerçek araçta bak:** kaputun altına ince kâğıt şeritler yapıştır, fanı tam aç; ön kenarda şeritler aşağı mı çekiliyor? Sonra araç dururken 10 dakika sonunda fan girişindeki havayı ölç: dışarıdan 5 °C’den sıcaksa geri dönüş var.

## 5. Sızdırmazlık

| Yer | Çözüm | Modelde | Neden |
|---|---|---|---|
| Gövde alt kenarı ↔ alt panel | Panel kenarı gövde kenarının altına biner, arada **1 mm düz TPU 95A conta**; içeride panelden yükselen **4 mm labirent dili** | `alt_conta`, panel dili | Yanal sıçrama düz derzden içeri yürümesin; sökülebilir |
| Alt panel ↔ şasi yan koruması | Panel iç kenarında TPU dudak | `alt_conta` | Şasi esner; sert derz çatlar, dudak takip eder |
| Alt panel ↔ iskelet | Eşik kirişlerindeki M3 gömme somunlara 3'er vida (iskelet arayüzü `esik_L/R_0..4`; 0, 2 ve 4 kullanılır); iç kenarda şasi yan korumasına 2'şer vida. Az vida temizlik içindir (`fiziki-ekler.md`, 7) | `alt_vida` | Panel gövdeye değil iskelete bağlı: gövde parçası sökülünce taban yerinde kalır |
| Ön perde ↔ davlumbaz iç duvarları | TPU dudak; perde üstü kaput contasına dayanır | `on_perde`, `hava_conta` | Islak ön aks bölmesini kuru kattan ayırır |
| Ön perde altı ↔ kat levhası ↔ davlumbaz | Alt ön bölme, 1–4 mm boşlukla durur; conta yok | `on_bolme`, `on_bolme_yan_L/R` | Sıçramayı ve hava kaçağını azaltır, **sızdırmaz değildir** (§ 9) |
| Ön perde kanadı ↔ iskeletteki sabit dil ↔ davlumbaz kanadı | Derzlere **sünger bant**; borunun altında ≈ 6 × 35 mm yarık kalır | `on_perde`, `frame_nodes`, `liner_FL/FR` | Perde ve davlumbaz üstten inerken direk kulağına ve boruya takılmasın diye bölündü; bant çekilmezse toz ve su buradan geçer |
| Tavan kablo şeritleri ↔ ön perde | Perdenin üst köşelerinde **yarık zarlı TPU rakor** | `rakor_tavan_L/R` | Omurga kabloları perdeyi sızdırmadan geçer |
| Kat çevresi ↔ iskelet rafı | **EPDM kapalı gözenek şerit 3 × 6 mm**, % 25–30 sıkışma | iskelet tarafında | Kuru katın yan ve arka contası |
| Üç kaput ve servis kapağı | Kapak çevresinde iskelette **oluk** + TPU dudak; oluk suyu teker yuvasına akıtır | iskelet / gövde tarafında | Gerçek araç kaput oluğu; conta tek başına bırakılmaz |
| Fiş ağızları | Kuru kattaki soketlerin ağzı aşağı ya da yana; şasideki XT60 / XT30 ve motor uçlarına dielektrik gres | kablo tarafında | Açık ağız su biriktirmesin |
| Aks geçişleri (şaft, salıncak, rot, amortisör) | Kapatılmaz; ıslak bölge | açık bölge, `alt_taban.acik_bolge` | Hareketli geçişe conta sürtünme ve aşınma demek |
| Hava girişi | Burun panelinde alttan iki ağız, üstünde kapalı kutu + sıçrama sacı (iki dönüş); iskeletin `burun_sol` / `burun_sag` boş hacimlerinde | `giris_labirenti_L/R`, `sensor_su_L/R` | Su yukarı düz çıkamaz; ıslanınca fan durur |
| Emiş ünitesi | Yerden 6 cm yukarıda, filtre yüzü öne (kule arkasına) bakar; üstü kaset kapağı + conta | `fan_govdesi`, `filtre_kaseti` | Sıçrama filtreye doğrudan ulaşmaz |
| Hava çıkışı | Kuyruk panelinde 8 enine yarık, önlerinde 35° kanat | `cikis_panjuru` | Önden gelen sıçrama kanada çarpar, hava arkadan çıkar |
| Drenaj | Panellerde 12 adet **Ø 4 mm delik, üstünde labirent şapka** | `alt_drenaj` | İçeri giren su ve yoğuşma kalmasın |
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
| T_güç | GÜÇ KARTI | NTC 10 k B3950, yapıştırma | ANA KART |
| T_ESC | ESC telemetrisi, yoksa soğutucuda NTC | NTC / telemetri | ANA KART |
| T_Pi | SoC | dahili | Pi |
| Su | giriş labirenti, sol ve sağ | iletkenlik pedi (iki uç), opsiyon | ANA KART (X8) |
| Fan devri | fanın takometre ucu | açık kolektör | ANA KART (X6) |

Fanı ANA KART sürer: pil hattından sigortalı besleme, alçak taraf MOSFET, 25 kHz PWM, takometre girişi. Üç telli fanın devri PWM sırasında okunamaz: ara hızda
2 saniyede bir 0,2 saniye tam güç verilir, devir yalnız o anda sayılır (gerçek fanla denenmedi). Eğri,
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
| `havalandirma` (katman `9_Havalandirma`) | `fan_govdesi`, `filtre_kaseti`, `fan_emis`, `hava_tipa`, `kopru_kanali`, `on_perde`, `hava_conta`, `rakor_tavan_L/R`, `on_bolme`, `on_bolme_yan_L/R` (`src/on_bolme.py`), `giris_labirenti_L/R`, `sensor_su_L/R`, `cikis_panjuru`, `sensor_T_giris`, `sensor_T_cikis` |

Ölçüler elle yazılmaz: panel çevreleri `govde.blend` ve `sasi.blend` üzerinde ışınla ölçülür, vida yerleri iskelet
arayüzünden gelir. Gövde ya da şasi değişince modül yeniden derlenir, paneller yeni kenara oturur.

`tools/alt_taban_test.py` (kopya `montaj.blend` üzerinde): tam direksiyon (−1 / 0 / +1) × süspansiyon (tam açılma /
orta / tam sıkışma) + çapraz pozlar, toplam 15 poz × 36 hareketli parça; sabit parçalarla kesişim; kablolarla
kesişim; en alt nokta. Sonuç `out/alt_taban_test.json`.

Hava hesabı ve kabin akışı:

```bash
cd blender/v3
python3 -B tools/hava_test.py                       # ısı dengesi, fan noktası, belge tabloları
Blender -b out/montaj.blend -P tools/hava_benzetim.py -- kabin.npz      # model → ızgara, ≈ 1,5 dk
python3 tools/hava_benzetim.py kabin.npz yok "deneme=-4.4,-4.2,17.2,32,9.8,13"      # ≈ 8 dk; kutu cm: x, s, z
```

## 9. Alt ön bölme

**Sorun:** Fan havası, işini bitirmeden ön aks bölmesine ve ön teker yuvalarına kaçıyordu. Üç açıklık vardı: ön perde ile kat levhasının arası (≈ 2 cm), şasi bölmesinin ön ağzı (≈ 65 cm²) ve perdenin arkasında iki yan.

**Parça:** üç PETG baskı, ≈ 18 g, 1,2 mm. Yatay raf ön perdenin altından kat levhasına uzanır. Dik sac burundan 166 mm’dedir. İki yan, davlumbazla aynı hatta durur. Kat levhasının **var olan iki ön vidasıyla** (artık M3x10) levhanın altına sıkışır. Gövdeyle birlikte kalkar, pil değişiminde sökülmez.

Raf ile levhanın ön kenarı arasında **8 mm’lik yarık bilerek açık**: oradan inen hava ESC’yi yalar. Yarık kapatılınca ESC çevresi 15 yerine 34 °C ısınıyor.

| Durum (sert sürüş ısısı) | Bölme | Önden kaçan hava | Kart ΔT | 5 V modülü ΔT | Pi ΔT | ESC ΔT | Motor ΔT |
|---|---|---:|---:|---:|---:|---:|---:|
| Araç duruyor | yok | % 72 | 20,5 °C | 45 °C | 56 °C | 15 °C | 90 °C |
| | raf ve sac, yanlar açık, ESC yarığı dar | % 72 | 17,1 °C | 39 °C | 38 °C | 34 °C | 90 °C |
| | **yapılan** | **% 25** | **16,7 °C** | **35 °C** | **33 °C** | **21 °C** | **62 °C** |
| 4 m/sn | yok | % 19 | 18,4 °C | 42 °C | 36 °C | 11 °C | 57 °C |
| | **yapılan** | **% 7** | **16,3 °C** | **33 °C** | **31 °C** | **18 °C** | **56 °C** |
| 4 m/sn, **fan bozuk** | yok | – | 24,8 °C | 63 °C | 43 °C | 22 °C | 67 °C |
| | **yapılan** | – | **32,1 °C** | **79 °C** | **71 °C** | **53 °C** | **112 °C** |

- **Okuma:** asıl kazanç araç dururkendir: motor çevresi ≈ 28, Pi ≈ 23, 5 V modülleri ≈ 10 °C serinler. Sürerken kazanç küçüktür. **Bedeli ESC:** çevresi 6–7 °C ısınır; T_ESC sınırı aynen geçerlidir.
- **Sızıntının sıcaklığı düşük** (dışarıdan 2–3 °C fazla): önden çıkan havanın çoğu parçalara uğramadan kaçan havadır. Sıcak havanın fana dönmesi bu yüzden küçük bir etki (T).
- **Fan:** kabin basıncı ≈ 6 Pa yükselir, debi ≈ 1 m³/h (% 8) azalır (T). Tablo iki durumda da 13,5 m³/h ile hesaplandı; bu düşüş yapılan satırların sıcaklığına ≈ % 8 ekler, sonuç değişmez.
- **Fan bozulursa bölme zararlıdır:** bölmesiz araçta önden giren rüzgâr soğutmanın yerini kısmen tutuyordu, artık giremiyor. Son iki satır ısı sert sürüşteyken bunun sınırıdır. **Bu yüzden motor ve ESC sıcaklık sensörü artık seçenek değil, şart** ([`koruma.md`](koruma.md) § 3): motor 80, ESC 70 °C’de gücü kısar, 95 ve 85 °C’de keser. Önerilen yerleri (motorun arka kapağı, burundan 422 mm; ESC gövdesi, 224 mm) bölmenin arkasında, ısının kaldığı yerdedir. **Bugün ikisi de takılı değil, koruma kapalı** (`takili: false`; yazılımın iki ucu hazır, yalnız benzetimde denendi). Sensörler çalışana kadar bölmeyi takma. “Orta fan dönmüyor” uyarısında (P-068) da sürüşü bitir. Araç ve fan ikisi de dururken bu model hesap yapamaz (sıcak havanın yükselmesi yok).
- **Kamera modülü** (kat altında, pilin arkasında) bu tabloda yok. Ayrı koşumda çevresi fanla 4, fan bozukken 8 °C ısındı; yonganın sınırı aşmaması için 10 mm soğutucu şart ([kablo düzeni](blender/v3/kablo-duzeni.md)).
- **Direksiyon ve şaft:** orta şaft ile servonun yuvaları alttan açık. Şafta 5,5 mm, direksiyon takımına 2,8 mm, ön tekere 7,6 mm kalır (`ek_hareket_test.py`, 25 konum). Esnek dudak bilerek yok: yırtılıp direksiyona dolanabilecek parça konmadı.
- **Su:** alt kenar şasi tabanından 4 mm yukarıda, su çıkar. Sol yanın arkasında X3L kablosu için boşluk var. Bölme sıçramayı azaltır; IPX4 bununla sağlanmış sayılmaz.
- **Gerçek araçta bak:** şasi esnerken sac şafta ya da servoya değiyor mu; servo ve alıcı kabloları sacın altından sıkışmadan geçiyor mu. Bu ikisi modelde yok.
- **Güven:** 3 mm ızgara, tek ızgara, ölçüm yok. Farkların yönüne güven, sayıları ± % 30 oku.
