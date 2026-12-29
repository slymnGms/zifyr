# Pi şeridi

Ana aracın Pi 5’ine oturan küçük kart: 5 V düşürücü ve ESP32’ye giden seri hat üstünde. ANA KART’a tek kablo gider, `K_BEYIN`.

**Durum (25 Aralık 2026):** devre yazıldı, kart yerleştirildi ve yolları çizildi; KiCad denetimi 0 hata, 0 bağlanmamış bacak. ANA KART’a fişi eklendi. **Aracın olağan kurulumu artık bu**; eski üç kablo seçilebilir durur. **Hiçbir şey sipariş edilmedi, üretilmedi, ölçülmedi.** Bu sayfadaki bütün gerilim, akım ve sıcaklıklar hesaptır. (T) tahmin, [?] doğrulanamadı.

![Pi şeridi, üstten](serit/kicad/serit_kart.png)

| | |
|---|---|
| Ölçü | L: 65 × 13 mm bant + 29,5 × 17 mm ayak, ≈ 13,5 cm²; 4 kat, 1,6 mm, dış bakır 2 oz, iç 1 oz |
| Yer | Pi’nin 16 mm üstünde, 40 pinli başlıkta; fanın üstü açık |
| Giriş | `VBAT_PI`, 9,9–12,6 V, ANA KART’taki F8 (5 A) üzerinden |
| Pi’ye | 5,1 V, **4 A sürekli** (hesap 5 A’e kadar yapıldı) |
| Yerine geçtiği | `K_PI`, `K_USBC`, `K_USB` ve hazır 5 V modülü (63 × 27 mm) |
| **Seri veri için şart** | ESP32 modülünden R7 sökülür ([1. bölüm](#1-önce-çözülmesi-gereken-gpio-44)) ve Pi yazılımı tamamlanır. O güne kadar veri `K_USB` ile gidebilir; besleme yine şeritten. `K_USBC` şeritle birlikte takılmaz |
| Yazılım | ESP32 ortamı `zone_m_serit` hazır; Pi tarafı eksik ([5. bölüm](#5-yazılım)) |

**İki kurulum da mümkün.** ANA KART’ta hem eski `K_PI` hem `K_BEYIN` durur; hangisinin kablosu takılırsa o çalışır. Şerit gecikirse ya da seri hat denemede kalırsa eski yol değişmeden çalışır.

Dosyalar: devre [`serit/serit_devre.py`](serit/serit_devre.py), parça listesi [`serit/serit_devre.csv`](serit/serit_devre.csv), kart [`serit/kicad/serit.kicad_pcb`](serit/kicad/serit.kicad_pcb). Karar ve elenen yollar: [kablosuz-baglanti.md](kablosuz-baglanti.md).

## 1. Önce çözülmesi gereken: GPIO 44

**ANA KART’taki hazır ESP32 modülünde bir direnç sökülmeden seri hat çalışmaz.**

Espressif’in kendi şemasında [P1, sayfa 2] modülün USB-seri yongası (CP2102N) GPIO 44’ü **0 Ω’luk R7** ile, GPIO 43’ü 0 Ω’luk R9 ile bağlı tutar. Yonga modülün 3,3 V’undan beslenir; USB takılı olmasa da GPIO 44’ü yüksekte sürer.

| Yol | Sonuç |
|---|---|
| Seri direnç | Çakışmayı zararsız yapar (≤ 3,3 mA) ama hat okunmaz: uç ≈ 3,1 V’ta kalır (hesap) |
| ANA KART’ta lehim köprüsü | İşe yaramaz: yonga modülün içinde, köprünün öbür tarafında |
| Başka pin | Yeri belli ve boş pin yok; Pi sözleşmesi de 43 / 44 istiyor |
| **Modülden R7’yi sökmek** | **Seçildi.** Tek küçük parça, havyayla çıkar |

- R7 sökülünce modülün **“UART” yazılı** USB soketinden yükleme yapılamaz. **“USB” yazılı** soket (GPIO 19 / 20) etkilenmez: eski `K_USB` yolu ve ilk yükleme oradan sürer.
- Bu yüzden R7’yi sökmek eski yolu bozmaz; söküp eski kabloyla da kullanabilirsin.
- **Elindeki modül kopyaysa direncin adı farklı olabilir.** Önce ölç: modül akımsızken GPIO 44 ucu ile CP2102N’in 26. bacağı arası ≈ 0 Ω ise sökülecek direnç o yoldadır.
- Kart yine korumalı: modül değişir de R7 unutulursa hiçbir şey yanmaz; ekranda “Ana kart Pi’yi duymuyor” yazar ve sürüş kilitli kalır.

## 2. Pinler

`K_BEYIN` iki ucunda da aynı soket (Nano-Fit 2×3, siyah) ve aynı numara:

| Pin | Hat | Yön | Tel | ESP32 ucu |
|---|---|---|---|---|
| 1 | `VBAT_PI`, 12 V | ANA KART → şerit | 20 AWG | – |
| 2 | `KB_TX`: Pi’nin yolladığı | → ANA KART | 26 AWG | GPIO 44 (RX) |
| 3 | `KB_RX`: Pi’nin aldığı | → şerit | 26 AWG | GPIO 43 (TX) |
| 4 | GND | dönüş | 20 AWG | – |
| 5 | `KB_RST` | → ANA KART | 26 AWG | EN |
| 6 | `KB_BOOT` | → ANA KART | 26 AWG | GPIO 0 |

Pi tarafı [beyin kartıyla](beyin-karti-sema.md) aynı: 5 V 2 ve 4, GND sekiz pin, seri hat 8 / 10, sıfırlama 16 (GPIO 23), BOOT 18 (GPIO 24). 1 = basılı; açık savaklı transistör şeritte, kapısı 100 kΩ ile aşağıda. Pi kapalı ya da açılırken ESP32 ne sıfırlanır ne yükleme kipine girer.

**Seri dirençler:** her sinyalde ANA KART’ta 1 kΩ, seri hatta şeritte bir 1 kΩ daha; GPIO 44’te 10 kΩ yukarı.

| Durum | Hesap |
|---|---|
| ESP32’nin gördüğü en yüksek “0” | RX 0,56 V, EN / BOOT 0,30 V; sınır 0,82 V |
| Taraflardan biri akımsızken sızan | 1,6 mA |
| 12 V teli bir sinyale değerse | 9,3 mA |
| Dirençlerin yavaşlattığı kenar | 0,12 µs; bir bit 1,09 µs |

## 3. Güç

```
F8 5 A (ANA KART) → K_BEYIN → D1 (darbe) → U1 LM61480 → Q1 + U2 (ideal diyot) → Pi 2 ve 4 → D2 (darbe)
```

| Ne olursa | Ne olur |
|---|---|
| Kısa devre | F8 atar; yeri değişmedi |
| 12 V ters gelirse | D1 iletir, F8 atar. İki uçtaki soket anahtarlı: yalnız kablo yanlış sıkılırsa olur |
| Pi’ye USB-C de takılırsa | Q1 kapanır, akım düşürücüye geri gitmez |
| Düşürücü kısa devre olur, 12 V çıkışa geçerse | D2 iletir, F8 atar (T). **Pi’nin kurtulacağına güvenme:** F8 atana kadar hat ≈ 7 V’ta kalır, D2 de sürekli akım için yapılmamıştır |
| `K_BEYIN` koparsa | Pi hem gücünü hem hattı yitirir; ESP32 gazı nötre alır, sonra çıkışı kapatır. Süreler yazılımdaki sınırlardır, değişmedi |

**USB-C kuralı: takma.** Şerit korunur ama Pi’nin kendi girişi doğrulanmadı [?]. Pi’nin güç ayarı da beyin kartındakiyle aynıdır: [Pi 5’in güç ayarı](beyin-karti-sema.md#pi-5in-güç-ayarı). Yapılmazsa USB toplam 600 mA’de kalır ve iki kamera yetmez.

### Sayılar (hesap)

| Pi’nin çektiği | 4 A | 5 A |
|---|---|---|
| Başlıkta 5 V pini başına | 2,0 A | 2,5 A |
| Düşürücüden Pi’ye toplam düşüm | 107 mV | 130 mV |
| – ideal diyot · başlık · kart bakırı payı | 42 · 50 · 15 mV | 52 · 63 · 15 mV |
| Pi’de gerilim: normal / en kötü | 5,01 / 4,93 V | 4,99 / 4,91 V |
| 12 V’tan çekilen: 9,9 V · 12,6 V | 2,2 · 1,7 A | 2,8 · 2,2 A |
| Düşürücünün ısısı (yonga + bobin) | 1,3 W | 1,6 W |
| İdeal diyodun ısısı | 0,2 W | 0,3 W |
| Yonganın iç sıcaklığı, çevre 45 °C | 68–100 °C | 72–110 °C |

- Pi düşük gerilim uyarısını ≈ 4,63 V’ta verir: en kötüde 0,28 V pay kalır.
- Kart bakırına 15 mV ayrıldı; gerçek çizimden çözülen 5 A’de ≈ 6 mV ([`serit_akim.json`](serit/kicad/serit_akim.json)). Verim %94 (T).
- Yonga sıcaklığı iki ısı direnciyle verildi: TI’ın deneme kartı 21,6 °C/W, standart kart 51,3 °C/W [P2]. Bizim kart ikisinin arasındadır (T); sınır 150 °C. Düşürücünün ısısı artık Pi’nin üstünde: **ölçülecek ilk şey budur.**
- Pin akımı: Samtec’in benzer soketi pin başına 6,3 A veriyor [P3]. Netlist denetimi 3 A alıyor ve %80’inden fazlasına izin vermiyor: 2,4 A. **Bu yüzden Pi’ye sürekli 4 A de, 5 A değil.**
- D2 (SMBJ5.0A) 5,0 V’luk, hat 5,1 V: sınırında çalışır, birkaç yüz µA sızdırabilir (T). 6 V’luğu 12 V arızasını daha geç keser; bu seçildi.
- Çıkışta sıvı elektrolit yok: 150 µF polimer tantal [P4], 3,1 mm.

## 4. ANA KART

![ANA KART](ana/kicad/kart.png)

- Eklenen altı parça: `K_BEYIN` (105314-1206), dört 1 kΩ (R164–R167), bir 10 kΩ (R168). Fiş arka kenarda, `K_PI` ile X5 arasında.
- **Hiçbir parça taşınmadı, dış hat değişmedi.** Yolların hepsi betikle yeniden çizildi.
- KiCad denetimi 0 hata, 0 bağlanmamış bacak. Bacaklar `ana_devre.net.json` ile aynı ağda.
- `K_BEYIN` yolu 12 V’ta 5 mV, GND’de 5 mV düşürür. `VBAT` düşümü 41 → 45 mV, en dar yerindeki yoğunluk 5,3 → 5,0 A/mm. Sürüş izni zincirinin dört yolu eski yerinde, deliksiz.
- Eski yol: `K_PI` + hazır 5 V modülü + `K_USBC` + `K_USB`. Şeritli araçta `K_PI` boş bırakılır; dizilmesi zarar vermez.
- **İki kabloyu birden takma.** `K_PI` ve `K_BEYIN` aynı 12 V’tan beslenir, birbirine zarar vermez; ama `K_USBC` de takılıysa Pi iki kaynaktan beslenir.
- ZONE_R’deki X4L fişi de siyah 2×3’tür. Kablosu ANA KART’a yetişmez; yine de `K_BEYIN` etiketlenmeli.

## 5. Yazılım

**Yazıldı, bilgisayarda sınandı. Gerçek Pi’de ve gerçek kartta denenmedi.** Kurulum, yükleme ve USB’ye dönüş: [seri hat](../pi/bolge/beyin-bagi.md).

| Taraf | Durum |
|---|---|
| ESP32 | Ortam `zone_m_serit`: `zone_m`’in aynısı (üç kart, bütün sensörler), Pi hattı UART0’da. `zone_m_beyin` kullanılamaz: sensörleri kapatır ve ışık pinlerini değiştirir |
| Araç profili | `can` bölümüne `"hat": "uart"`. Satır yoksa hat `K_USB`’dir. Örnek: [`ornek-serit.json`](../pi/araclar/ornek-serit.json) |
| Yükleyici | `kart_yukle.py` yazılımı profile göre seçer. Beyin kartının paketi ana araca, ana aracınki beyin kartına yüklenmez. Araç kilitli ve durgun değilse hiç yüklemez |
| Ekran | Kopma nedeni, arıza çözümü ve durma sınaması `K_BEYIN`’e göre yazar, Türkçe ve İngilizce |

**R7 sökülmediyse** (1. bölüm) kart Pi’ye konuşmayı sürdürür, çünkü yalnız GPIO 44 tutuludur (şemaya göre, denenmedi). Kart ilk bakışta bağlı görünür ama hiçbir komutu almaz. Yazılım bunu ayırır: ekranda “Ana kart Pi’yi duymuyor” çıkar, sürüş kilitli kalır, yükleyici R7’yi adıyla söyler.

**Hat yetiyor mu:** en ağır yükte hat %48 dolu, sürüş komutu en çok 1,4 ms bekler (hedef 5 ms). Işık verisi araya parça parça girer; düzeltmeden önce bekleme 24 ms’ye çıkıyordu. Bu bir benzetim ölçümüdür, hattaki parazit ve Pi’nin yükü içinde yoktur.

**Kartta ilk denenecekler,** motor sürücüsünün güç fişi ayrıkken:

1. `python3 zifyr.py --check`: kart bağlı ve Pi’yi duyuyor.
2. `kart_yukle.py` ile olağan yükleme, sonra yarıda Ctrl+C. Yükleme sürerken `PWR_KILL_N` gücü kesmemeli: ESP32 o sırada bu pini sürmez.
3. `python3 tools/masa_olcum.py kopru`: bozuk paket sayısı 0 kalmalı.
4. `python3 tools/masa_olcum.py gecikme --gpio 5 --yuk`: komut gecikmesi, 300 ms’de nötr, 600 ms’de kapanma.

Bunlar geçene kadar `K_USB` yolu elde kalsın.

## 6. Kablo ve model

![Şerit Pi’nin üstünde, kablo ANA KART’a](serit/serit_arac.jpg)

Model, kılavuz, etiketler ve kablo kutusu şeritli kurulumu gösterir. Eski kurulum: `BAT_YAPI=eski`. İkisinde de kablo denetimi 0 çarpışma.

| | Eski | Şeritle |
|---|---|---|
| Pi’nin güç ve veri kablosu | 3 adet, 27,9 cm | 1 adet, **9,4 cm** |
| En dar büküm | – | 12,4 mm; sınır 12 |

Modelde ölçülen en yakın yerler (parçaların modeldeki ölçüsüyle; tolerans ve titreşim payı ayrı):

| Yer | Aralık |
|---|---|
| Şerit – gövde direği | 3,5 mm |
| Şerit – takip etiketinin yuvası | 5,2 mm |
| Şerit – güverte kapağı | 16,6 mm |
| `K_BEYIN` – etiket yuvası (fiş · kablo) | 6,3 · 9,3 mm |
| `K_BEYIN` fişi – X5 fişi | 1,2 mm |
| `K_BEYIN` – acil durdurma düğmesi (fiş · kablo) | 2,4 · 2,4 mm |

- **Acil durdurma düğmesi çeyrek tur dönük takılır.** Düğmenin lehim uçları ilk hesapta kablonun içine giriyordu. Düğme yuvarlak (M16): döndürünce uçlar kablonun yanından geçer, başka bir şey değişmez. Kilitlenme yönü ve kabloları aynı kalır.
- Modelin kablo denetimi bunu ilk seferde görmedi: engel listesinde düğme ve etiket yuvası (`ekler`) yoktu. 25 Aralık’ta eklendi; bütün kablolarla 0 çarpışma.
- Düğme takılıyken `K_BEYIN` fişi ANA KART’tan sonuna kadar çekilemez; `K_PI` da öyleydi. Fiş tezgâhta, kat araçtan ayrıyken takılır.
- Şerit Pi’nin üstünde dururken fanın üstü açık kalır.

## 7. Bedel

| | USD |
|---|---|
| Şeridin fiyatı bilinen parçaları | 14,3 |
| Fiyatı okunamayan 9 satır (soketler, D1, D2, Q1–Q3, CE1, C1 / C3, LED), PCB ve dizgi | [?] |
| Kalkan modül ve kablolar | ≈ 10–13 (T) |

Araştırmadaki tahmin araç başına ≈ +10 USD’ydi; bunu çürüten ya da doğrulayan fiyat bulunmadı.

## 8. Dizgi

Düşürücünün pedleri gövdenin altında: **havyayla olmaz**, dizgi servisi ya da sıcak hava ister. Elle takılan iki parça:

1. 40 pinli yüksek soket, **kartın altına**. Önce kartı 16 mm ara parçalarla Pi’ye oturt, sonra üstten lehimle: soket dik dursun. Üstte kalan ucu 2 mm’ye kes.
2. `K_BEYIN`. Altta kalan lehim ucu ≤ 1 mm: soğutucuya ≈ 2 mm var.

**Pi’ye takmadan önce:** 0,5 A sınırlı kaynaktan 11 V ver, 2 ile 6 numaralı uç arasında 5,0–5,2 V gör. Sonra 4 A yükle 30 dakika çalıştır; yonga ve başlık sıcaklığını ölç (başlık ≤ 20 °C ısınmalı).

## 9. Açık kalanlar

- Hiçbir gerilim, akım, sıcaklık ya da seri hat hatası ölçülmedi. LM61480 bloğu ZONE kartlarında da daha üretilmedi: önce orada denenmesi iyi olur.
- 16 mm soketin üreticisi, numarası ve pin akımı [?]. Raspberry Pi’nin M.2 HAT+ kutusundan çıkan türdendir; [kendi sayfası](https://www.raspberrypi.com/products/m2-hat-plus/) yalnız “16mm stacking header” der (27 Aralık 2026’da bakıldı). Akımı yazılı bir benzeri: [Pololu 2749](https://www.pololu.com/product/2749), 3 A.
- Modülün R7’si: elindeki modülde yeri görülmeden sökme.
- Pi tarafı yazılımı ([5. bölüm](#5-yazılım)).
- Eski kuruluma dönmek için `netlist.json` → `yapilar.pi_seridi.acik` `false` yapılır; tablolar, model, etiketler ve kablo kutusu yeniden üretilir.

## Yeniden üretmek

```bash
cd elektrik && python3 -B -W ignore -m unittest test_serit_devre test_serit_kart_pcb test_denetim test_ana_devre
python3 denetim.py                                   # aracın elektrik denetimi; eski kurulum: --yapi eski
python3 -B serit/serit_devre.py --yaz
cd serit/kicad && python3 -B serit_yer.py 40 && python3 -B serit_yol.py 60 6 0 && python3 -B serit_hepsi.py /…/KiCad.app/Contents
cd blender/v3 && Blender -b -P build.py -- --no-render       # eski kurulum: BAT_YAPI=eski BAT_OUT=<klasör> BAT_PREVIEW=<klasör>
```

## Kaynaklar

- [P1] Espressif, ESP32-S3-DevKitC-1 v1.1 şeması (22.04.2022), sayfa 2: [PDF](https://dl.espressif.com/dl/schematics/SCH_ESP32-S3-DevKitC-1_V1.1_20220413.pdf); açıldı ve okundu
- [P2] TI LM61480: [ürün sayfası](https://www.ti.com/product/LM61480); ısı dirençleri veri sayfasının arama alıntısından
- [P3] Samtec SSQ: [RS 180-1063](https://au.rs-online.com/web/p/pcb-sockets/1801063)
- [P4] KEMET T520D157M006ATE025: [DigiKey](https://www.digikey.cn/en/products/detail/kemet/T520D157M006ATE025/818895)
- Pi 5’in pinlerden beslenmesi, USB sınırı ve 16 mm ara: [kablosuz-baglanti.md](kablosuz-baglanti.md) K1, K3, K6
- Parça başına kaynak: `serit/serit_parca.py`
