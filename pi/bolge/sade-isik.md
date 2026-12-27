# Sade ışık çıkışı: tek kartlı araçta lamba

Hazır bir RC araçta şerit yerine en çok beş ayrı çıkış vardır: far, stop, sol sinyal, sağ sinyal, geri lambası. Hepsi isteğe bağlıdır. Kendi aracımız (üç kart, 288 LED) bunu kullanmaz ve davranışı değişmedi.

**Durum (2026-12-25):** yazıldı, derlendi, benzetimde sınandı. **Karta yüklenmedi, hiçbir lamba bağlanmadı.** Aşağıdaki devre hesapla yazıldı, kurulmadı.

## Önce ölç

Aracın kendi lambasını karta **doğrudan bağlama**. ESP32 pini 3,3 V’tur ve en çok birkaç LED’lik akım verir; lamba ya da araçtan gelen 6–12 V kartı bozar.

1. Araç kendi elektroniğiyle çalışırken lambanın iki ucundaki gerilimi ölç ve not et.
2. Multimetreyi lambaya **seri** bağla, akımı ölç. Bir kanal 0,5 A’i geçiyorsa dur, bu devre onun için hesaplanmadı.
3. Lambanın kendi direnci var mı bak. Çıplak LED’e dirençsiz gerilim verme. Direnç = (besleme − LED gerilimi) ÷ akım. Örnek: 5 V, 3 V’luk beyaz LED, 15 mA → 133 Ω, tak 150 Ω.
4. Lambaların ortak teli artı mı, eksi mi bul. Aşağıdaki devre **eksi ucu** açıp kapatır. Eksi uçları birleşik takımda lambalar ayrı ayrı yönetilemez: telleri ayır ya da artı uçtan anahtarlayan hazır sürücü modülü kullan.

## Sürücü katı (her kanal için bir tane)

```
 lamba beslemesi (+) ── sigorta 1 A ── lamba (+)
                                       lamba (−) ── D  MOSFET  S ── GND (ortak)
 ESP32 pini ── 220 Ω ──┬────────────────────────── G
                       └── 100 kΩ ── GND
```

| Parça | Adet | Neden |
|---|---|---|
| N kanal, mantık seviyeli MOSFET: AO3400A ya da IRLML6344 (SOT-23, geçiş kartıyla) | kanal başına 1 | İkisinin de belgesinde 2,5 V kapı geriliminde direnç değeri var. IRLZ44N’nin belgesi 4 V’tan başlar: 3,3 V’ta küçük lambayı çoğu zaman açar ama garantisi yoktur |
| 220 Ω direnç | kanal başına 1 | Kapı dolarken pinden geçen akımı 15 mA’de tutar |
| 100 kΩ direnç | kanal başına 1 | Kart açılırken pin boştadır; bu direnç lambayı sönük tutar |
| 1 A sigorta ve yuvası | 1 | Lamba telinde kısa devre olursa yalnız ışık gider |
| Tel, ısıyla daralan makaron, delikli kart | | |

Birden çok MOSFET’i olan hazır modül de olur; girişinin **3,3 V ile** açıldığı satıcı sayfasında yazmalı.

- **Ortak GND şart:** lamba beslemesinin eksisi, ESP32’nin `GND`’si ile birleşir. Birleşmezse MOSFET açılmaz.
- Lambayı ESP32’nin `3V3` ya da `5V` pininden ve **Pi’yi besleyen düşürücüden besleme**: HCW-P715 zaten %89 dolu. Aracın alıcı beslemesi (BEC) ya da ayrı bir düşürücü kullan. BEC servoyu da beslediği için lambaların toplam akımını ondan düş.
- Motor telleriyle lamba tellerini aynı demette taşıma.

## Pinler

| Lamba | Profildeki ad | Pin (DevKitC-1 yazısı) | Kısılır mı |
|---|---|---|---|
| Far | `far` | `GPIO 7` | evet |
| Stop ve park | `fren` | `GPIO 8` | evet |
| Sol sinyal | `sinyal_sol` | `GPIO 11` | aç-kapa |
| Sağ sinyal | `sinyal_sag` | `GPIO 13` | aç-kapa |
| Geri lambası | `geri` | `GPIO 16` | aç-kapa |

Değiştirmek için yalnız `7, 8, 9, 10, 11, 13, 16, 21` kullanılır. Ötekiler dolu ya da sakıncalıdır: açılış ayarı (`0, 3, 45, 46`), USB (`19, 20`), konsol, bazı modüllerde bellek (`35–37`), kart üstü LED (`38, 48`), CAN ve sürüş çıkışları. Kopya modülde pin yazılarını DevKitC-1 ile karşılaştır.

`7, 8, 9, 10` asıl `zone_m` yazılımında mesafe sensörü ve sıcaklık girişidir. Bu yüzden **lamba ile mesafe sensörü tek kartta birlikte çalışmaz**; profil ikisini birden kabul etmez.

## Kurulum

1. Profil: Araç kurulumu ekranında lambaları aç ya da `donanim.isik`’e yaz ([README](../araclar/README.md#lambalar)).
2. Kart yazılımı: `~/.venvs/pio/bin/pio run -e zone_m_tek -t upload`. `zone_m_ilk`’in aynısıdır, yalnız ışık çıkışı eklidir.
3. **Yazılım yüklendi: durma sınamalarını yeniden yap** ([ilk açılış](../../ilk-acilis.md)).
4. İlk denemede araç lambası yerine 330 Ω dirençli bir LED tak. Lambanın eksi ucunu MOSFET’e bağlamadan önce ESP32 pininde yabancı gerilim olmadığını ölç.
5. Panel → Bakım → Sınama → Işıklar: takılı lambalar sırayla 0,6 sn yanar. Sıra far, stop, sol, sağ, geri. Yanlış yanan varsa teli ya da pini düzelt.

## Ne zaman ne yanar

| Durum | Far | Stop | Sinyaller | Geri |
|---|---|---|---|---|
| Far açık | tam (düşük pilde kısık) | hafif, park lambası | | |
| Fren | | tam; sert frende önce üç kez çakar | | |
| Dönüş, dörtlü | | | yanıp söner | |
| Geri gidiş | | | | tam |
| Araç kilitli | sönük | sönük | yalnız dörtlü | sönük |
| **Pi ya da telefon bağlantısı koptu, Pi ışık komutu yollamıyor (0,6 sn)** | kısık | orta | ikisi birlikte yanıp söner | sönük |
| Acil durdurma | kısık | hızlı çakar | hızlı çakar | sönük |
| Nöbet | sönük | sönük | sönük | sönük |

Aç-kapa seçilen lamba kısılmaz: kısık istenince (park lambası gibi) söner, dörtte birden fazlası istenince tam yanar.

## Bilinmesi gerekenler

- **Kart lambanın yandığını göremez.** Yanmış ampul, kopuk tel ve bozuk MOSFET arıza kodu vermez; gözle bak.
- `U-038`: profil lamba istiyor ama kart kuramadı (eski yazılım ya da uygun olmayan pin). Lambalar yanmaz, sürüş kilitlenmez.
- Karta giden besleme kesilirse 100 kΩ dirençler lambaları söndürür: güç yokken uyarı ışığı da yoktur.
- Adreslenebilir kısa şerit bu sürümde yok: ayrı 5 V, seviye çevirici ve kendi piksel haritası ister.
