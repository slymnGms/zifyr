# Beyin kartı

Pi 5’in 40 pinli başlığına oturan tek kart: ESP32, 5 V düşürücü ve bütün araç fişleri üstünde. Pi ile arasında USB ya da güç kablosu yok.

**Durum (25 Aralık 2026):** devre yazıldı, kart yerleştirildi ve bütün yolları çizildi; KiCad denetimi 0 hata, 0 bağlanmamış bacak. **Hiçbir şey sipariş edilmedi, üretilmedi, ölçülmedi.** (T) hesap ya da tahmin, [?] doğrulanamadı.

![Kart Pi’nin üstünde](../takma/onizleme/08_beyin_kart_takili.jpg)

| | |
|---|---|
| Ölçü | 65 × 71 mm, 4 kat, 1,6 mm; dış bakır 1 oz, iç 0,5 oz |
| Yer | Pi’nin 16 mm üstünde; soğutucuya 2,1 mm kalır, fanın önünde Ø 25 mm delik var |
| Pil | **2S–4S LiPo, 6,6–16,8 V** |
| Pi’ye | **5 A** (sınır: başlık pinleri ve sigorta). 2S’in son %20’sinde sürekli 4 A say |
| Yazılım | `zone_m_beyin`, 921 600 baud: [beyin bağı](../pi/bolge/beyin-bagi.md) |
| Kutu | 78 × 91 × 40 mm: [takma seti](../takma/README.md) |

Dosyalar: devre [`beyin/beyin_devre.py`](beyin/beyin_devre.py), parça listesi [`beyin/beyin_devre.csv`](beyin/beyin_devre.csv), kart [`beyin/kicad/beyin.kicad_pcb`](beyin/kicad/beyin.kicad_pcb).

## 1. Neden bu düzen

| Düzen | Kutu (T) | Araçtaki alan | Sonuç |
|---|---|---|---|
| **Kart Pi’nin üstünde** | 78 × 91 × 40 mm, **284 cm³** | 71 cm² | **seçildi**: en az alan, dört direkle sıkışır, Pi’nin fişleri açık |
| Kart Pi’nin yanında, tek katta | 93 × 98 × 31 mm, 283 cm³ | 91 cm² | hacim aynı, alan %28 fazla; başlıktan karta yan bağlantı ister |
| Kart Pi’nin altında | – | – | başlık yukarı bakar; karta kablosuz ulaşmaz |

- **ESP32 çıplak modül** (ESP32-S3-MINI-1). Soketli geliştirme kartı 69 × 25 mm yer ister, kendi USB yongası da Pi’nin sürdüğü ucu sürebilir [?].
- **Düşürücü hazır modül** (Pololu 5571, 25 × 25 mm), pimleriyle lehimlenir. Bozulursa sökülür. Ayrık devre daha ucuz ama elde dizilmez.

## 2. Pi ile bağlantı

| Pi pini | Kartta | Not |
|---|---|---|
| 2, 4 | 5 V | ikisi birlikte |
| 6, 9, 14, 20, 25, 30, 34, 39 | GND | |
| 8 (GPIO 14) | ESP32 RX, GPIO 44 | 1 kΩ seri; ESP32 ucunda 10 kΩ yukarı |
| 10 (GPIO 15) | ESP32 TX, GPIO 43 | 1 kΩ seri |
| 16 (GPIO 23) | sıfırlama | 1 = sıfırla. BSS138, kapıda 100 kΩ aşağı |
| 18 (GPIO 24) | BOOT | 1 = basılı. Aynı devre |
| ötekiler | boş | 27, 28 (HAT kimliği) ve Pi’nin 3,3 V’u dahil |

Pi kapalı, açılıyor ya da pinleri boştaysa ESP32 ne sıfırlanır ne yükleme kipine girer. Seri 1 kΩ, bir taraf enerjisizken akımı 3,3 mA’in altında tutar; kısa hatta 921 600 baud’u bozmaz (T).

Kartta HAT kimlik belleği yok, bu yüzden resmî anlamda “HAT+” değildir [S1].

## 3. Güç

```
J_PIL → F1 5 A → Q1 (ters bağlantı) → D2 (darbe) → U1 düşürücü → Q2 + U2 (ideal diyot) → Pi 5 V pinleri
                                                                            ├→ U3 → 3,3 V (ESP32)
                                                                            └→ 0,5 A sigorta → J_EK
```

| Ne olursa | Ne korur |
|---|---|
| Artı ile eksi ters | Q1 açılmaz, akım geçmez |
| Kısa devre | F1, 5 A gecikmeli; yuvasında, elle değişir |
| Fişi takarken sıçrama | D2 SMBJ18A 29,2 V’ta keser; CE1 100 µF kablonun çınlamasını söndürür. Düşürücü 60 V’a dayanır |
| Pi’ye USB-C de takılırsa | Q2 kapanır, akım düşürücüye geri gitmez |

**USB-C kuralı: takma.** İdeal diyot kartı korur; Pi’nin kendi girişinin ters akımı durdurduğu doğrulanmadı [?]. Kutuda USB-C’nin penceresi bu yüzden kapalı. Masada USB-C ile çalışacaksan pili çıkar.

### Pi 5’in güç ayarı

Pinlerden beslenen Pi, adaptöre kaç amper verdiğini soramaz ve USB’yi toplam 600 mA’de tutar [S2]. Bir kez:

```bash
sudo rpi-eeprom-config --edit      # PSU_MAX_CURRENT=5000 satırını ekle
```

Bu değer USB sınırını 1,6 A’e çıkarır; ayrıca `usb_max_current_enable` gerekmez [S2]. Hat gerçekten 5 A verecek biçimde hesaplandı; **ölçülmedi**. İlk açılışta yükle ölçmeden yazma.

### Sayılar (hesap)

| Pi’nin çektiği | 3 A | 5 A |
|---|---|---|
| Toplam düşüm (diyot, kart, başlık) | ≈ 0,08 V | ≈ 0,13 V |
| Pi’de gerilim: normal / en kötü modül (−%3) | 4,92 / 4,77 V | 4,87 / 4,72 V |
| Başlıkta pin başına | 1,5 A | 2,5 A |
| Düşürücünün ısısı | 0,9 W | 1,5 W |
| Pilden: 6,6 V · 7,4 V · 11,1 V · 14,8 V | 2,4 · 2,2 · 1,5 · 1,1 A | 4,1 · 3,6 · 2,4 · 1,8 A |

- Kart bakırındaki düşüm gerçek çizimden çözüldü (`beyin/kicad/beyin_akim.json`): 5 V yolunda ≈ 5 mV, GND’de ≈ 6 mV.
- Pi düşük gerilim uyarısını ≈ 4,63 V’ta verir. En kötü hâlde ≈ 0,1 V pay kalır; Raspberry Pi 5 A için 5,1 V öneriyor [S1], modülümüz 5,0 V. **İlk ölçülecek şey budur.**
- Başlık: Samtec’in benzer soketi iki pin yüklüyken pin başına 6,3 A veriyor [S3]. Bizim uzun soketin (Adafruit 2223) akımı yayımlanmamış [?]; siparişten önce değeri yazılı bir soket seçilebilir, kart değişmez.
- F1 sürekli yükte %75 sayılır: ≈ 3,75 A. 2S bitmeye yakınken 5 V’tan sürekli ≈ 4,4 A demektir; kartın kendisi en çok 0,6 A alır.
- 5 V bütçesi: Pi ve USB’si, ESP32 (0,4 A), `J_EK` (0,5 A). **Servo ve lamba bu hatta bağlanmaz.**

## 4. Araç fişleri

Hepsi aynı kenarda. Soldan sağa:

| Fiş | Tür | Uçlar |
|---|---|---|
| `J_PIL` | JST VH 2, kilitli, 10 A | +, − (18 AWG) |
| `J_ESC` | üç telli servo fişi | GND, BEC, sinyal |
| `J_YON` | üç telli servo fişi | GND, BEC, sinyal |
| `J_LAMBA` | Nano-Fit 2×4, siyah, kilitli | besleme ×2, far, stop, sol, sağ, geri, GND |
| `J_EK` | Nano-Fit 2×4, doğal renk, kilitli | 5 V, GND, 3,3 V, SDA, SCL, GPS TX, GPS RX, teker |

- İki Nano-Fit’in anahtarı farklıdır, birbirine takılmaz.
- Servo gücü ESC’nin kendi 5–8,4 V’undan (BEC) gelir ve kartın 5 V’una hiçbir yerde değmez. BEC’i olmayan ESC’de servoya ayrı besleme gerekir.
- Servo fişinde kilit yok: kabloyu kutunun kulağındaki yarığa bağla.
- `J_EK`: ivme ölçer, GPS, teker hız sensörü. **Mesafe sensörü yok**; bu yazılım tek kartta lambayla birlikte kabul etmiyor.

### Lamba bölümü

Beş kanal, kanal başına ≤ 0,5 A, toplam ≤ 1 A. Lambanın artısı `J_LAMBA`’ya dışarıdan gelir; BEC’ten alınacaksa `JP1` lehimlenir (F2, 1 A korur). Lambasız araçta Q6–Q10, F2, `J_LAMBA` ve yanlarındaki dirençler dizilmez. Gerisi: [sade ışık](../pi/bolge/sade-isik.md).

## 5. Araç ne zaman hareket edemez

Gaz ve yön sinyali U6’dan geçer. U6 ancak iki şart birlikte sağlanınca açılır: ESP32 düzenli atış veriyor (U5 bekçisi, ≈ 0,22 sn (T)) **ve** GPIO 47 = 0.

| Durum | Gaz ve yön ucu |
|---|---|
| ESP32 sıfırlanıyor, yükleniyor ya da GPIO 47 boşta | 0 V |
| Yazılım takıldı, uçlar son hâlinde kaldı | 0 V |
| 3,3 V yok | 0 V |

Pi kapalıysa ESP32 çalışır, gazı yazılım nötrde tutar. Dokuz durum `beyin_devre.py`’de çözülür. Kırmızı `DURDU` ışığı ESP32’nin atışı kesilince yanar; açılışta da kısa süre yanar.

## 6. Düğmeler ve kurtarma

- **RST:** kapaktaki esneyen dil, kutu kapalıyken basılır. Durma sınaması bunu ister.
- **BOOT:** yanındaki küçük deliğe iğneyle.
- **`J_SERVIS`:** altı delik (3,3 V, GND, USB D−, USB D+, EN, IO0); fiş dizilmez. Seri hattan yüklenemezse ESP32’nin kendi USB’si buradan bağlanır. **USB kablosunun kırmızı telini (5 V) bağlama**; kart pilden beslenir.

## 7. Dizgi

91 öğenin çoğu 0603 ve üst yüzde; dizgi servisine uygun. ESP32’nin altındaki ped sıcak hava ya da fırın ister, havyayla olmaz.

**Senin lehimlediğin**

1. Düşürücü modül: 12 pim. Altında 2–3 mm boşluk kalsın, kapağa değmesin (toplam ≤ 11,5 mm).
2. 40 pinli uzun soket **kartın altına**; uçları üstten lehimlenir, sonra 3 mm’ye kesilir. Önce kartı direklerle Pi’ye oturt, sonra lehimle: soket dik dursun.
3. `J_PIL`, `J_ESC`, `J_YON`, `J_LAMBA`, `J_EK`.

**Pi’ye takmadan önce**

1. Akımı 0,5 A’e sınırlı kaynaktan 8 V ver. 2 ile 6 numaralı uç arasında 4,85–5,15 V gör.
2. Artı ile eksiyi ters ver: akım 0 olmalı.
3. 5 V’a 5 A yük bağla, 10 dakika sonra düşürücünün ve başlığın sıcaklığına bak.
4. Yazılımı yükle, üç durma sınamasını tekerler havada yap.

## 8. Ana araçta aynı kart olur mu

**Hayır.** [Ana araç araştırmasının](kablosuz-baglanti.md) istediği 13 cm²’lik şerit ayrı bir kart olmalı.

- Bu kart 46 cm² ve başlığın arkasına 15 mm taşar. Araçta orası dolu: gövde direği, kat direği, vida, park klipsi, fiş tarafında amortisör kulesi (3D modelde ölçüldü).
- Taşan kısmı kırıp atmak pil girişini ve sigortayı da götürür; ESP32’yi dizmemek yer kazandırmaz.
- Şeridin dar bacağı 16,5 mm; hazır düşürücü 25,4 mm.
- 2×3 fiş eklemek ≈ 1,4 cm² alır, kart yine sığmayacağı için eklenmedi.

Ortak kalan: Pi pinleri, 16 mm yükseklik, ideal diyot, sıfırlama ve seri hat devresi, üretim betikleri. Şerit bunlardan kendi çizgisiyle üretilir.

## 9. Doğrulanmadı

- Hiçbir gerilim, akım, sıcaklık, titreşim ölçülmedi. EMC, su ve toz koruması yok.
- BZX84C12’nin bacak sırası [?], uzun soketin pin akımı ve gerçek boyu [?], düşürücünün pimlerle toplam yüksekliği (T).
- Fiyatı bulunan parçaların toplamı ≈ 57 USD (düşürücü 47,95); 19 satırın fiyatı okunamadı. PCB, dizgi ve kargo yok.
- Fişlerin dişi tarafının kutu penceresinden geçişi (T).
- Düşürücünün üst akımı üreticinin oda sıcaklığı grafiğinden, ≈ 7,5 A [S4]; kapalı kutuda azalır.

## Yeniden üretmek

```bash
cd elektrik && python3 -B -W ignore -m unittest test_beyin_devre test_beyin_kart_pcb
python3 -B beyin/beyin_devre.py --yaz
cd beyin/kicad && python3 -B beyin_yer.py 60 && python3 -B beyin_yol.py 90 4 0 && python3 -B beyin_hepsi.py /…/KiCad.app/Contents
```

## Kaynaklar

- [S1] Raspberry Pi, HAT+ şartnamesi: [RP-008281](https://pip-assets.raspberrypi.com/categories/1215-raspberry-pi-hat/documents/RP-008281-DS-2-hat-plus-specification.pdf)
- [S2] Raspberry Pi 5’te USB güç: [RP-009856](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf)
- [S3] Samtec SSQ: [ana araç araştırmasındaki K5](kablosuz-baglanti.md)
- [S4] Pololu D42V55F5: [5571](https://www.pololu.com/product/5571); bakılan ötekiler [4091](https://www.pololu.com/product/4091), [2866](https://www.pololu.com/product/2866)
- 16 mm ara ve uzun soket: [AI HAT+ belgesi](https://www.raspberrypi.com/documentation/accessories/ai-hat-plus.html), [Adafruit 2223](https://www.adafruit.com/product/2223)
- Pinlerden besleme deneyimi, ikincil kaynak: [bret.dk](https://bret.dk/how-to-power-the-raspberry-pi-5/)
- Parça başına kaynak: `beyin/beyin_parca.py`
