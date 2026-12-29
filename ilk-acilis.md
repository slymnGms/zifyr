# İlk açılış: masadan ilk yerde sürüşe

Hazır modüllü ilk araca ilk kez elektrik verme ve sürme sırası. Bir adım “beklenen” sonucu vermeden sonrakine geçme.

**Durum (2026-12-23):** yazılım derlendi ve benzetimde sınandı; hiçbir adım gerçek donanımda yapılmadı. (T) = tahmin.

| Konu | Belge |
|---|---|
| Parça, güç yolu, akım, ilk sürüş alanı | [`ilk-deneme.md`](ilk-deneme.md) |
| ANA KART yerine geçen kartın pin tablosu | [`elektrik/ana-kart-sema.md` § 6](elektrik/ana-kart-sema.md#6-hazır-modüllerle-ilk-deneme) |
| CAN, LED ve gecikme denemeleri, ESP32 yükleme ayrıntısı | [`pi/bolge/masa-denemesi.md`](pi/bolge/masa-denemesi.md) |

## Güvenlik

- **Bu belgede acil durdurma XT90-S fişidir.** Çekince her şey söner. Paneldeki STOP motoru yazılımla keser; yazılım takılırsa işe yaramaz.
- Hangi fişin çekileceği araca göre değişir:

| Araç | Pili ayıran fiş | Yeri |
|---|---|---|
| Hazır modüllü ilk araç (**bu belge**), GÜÇ KARTI yok | **XT90-S**: pil (XT60) → 60 A sigorta → XT90-S | aracın üstünde, renkli kulplu |
| GÜÇ KARTI’lı bitmiş araç ([`elektrik/guc-ve-sarj.md`](elektrik/guc-ve-sarj.md)) | **pilin XT60’ı** (`J_BAT`). Bu araçta XT90-S yoktur | kaputun altında: önce STOP, sonra ana düğme 2 sn, en son fiş |

Bitmiş araçta fiş kaputun altında olduğu için bir hamlede çekilemez. Yazılım donarsa ana düğmeyi ≈ 5 sn basılı tutmak gücü donanımla keser; o düğme de burun kaputunun altındadır. **Bitmiş araçta dışarıdan çekilen bir acil ayırma yoktur**, bu açık bir karardır.

- **STOP ile Kapat ayrıdır.** STOP gazı kilitler, araç açık kalır. Kapat gösteriyi ve sürüşü kapatır; pili ayırmaz.
- Motor dönebilecek her adımda: araç sehpada, dört teker havada, el ve kablo tekerden uzak, XT90-S elinin altında.
- LiPo: yalnız başındayken, yanmaz zeminde. Şişmiş, ezilmiş, delinmiş ya da bir hücresi 3,0 V’un altına inmiş pili kullanma ve şarj etme. Şarjda LiPo çantası ve başında durmak şart.
- Hücre alarmı 3,5 V’a ayarlı ve denge fişinde. Araç pili **ölçmez**: panel “Pil ölçülmüyor” der, pilin bittiğini yalnız alarm söyler. Akım da ölçülmez: aşırı akımda gaz kendiliğinden kısılmaz, tek koruma 60 A sigortadır.
- Pil bağlıyken lehim, fiş ve tel işi yok. Pil araçta **şarj edilmez**.
- Duman, koku, ıslık ya da 60 °C’yi geçen parça: XT90-S’yi çek. Pil şişiyor ya da ısınıyorsa, yalnız güvenliyse açık havaya, yanıcı olmayan zemine al ve uzaklaş. Alev varsa pille uğraşma: uzaklaş, 112’yi ara.

## A. Masada, pil yok

### 1. Kartları yükle

Mac’te `pi/bolge` klasöründe, her seferinde yalnız bir kart takılıyken. Karta yazılım adını yaz.

```bash
~/.venvs/pio/bin/pio run -e zone_f_ilk -t upload
```

```bash
~/.venvs/pio/bin/pio run -e zone_m_ilk -t upload
```

```bash
~/.venvs/pio/bin/pio run -e zone_r_ilk -t upload
```

- **Beklenen:** her yükleme `SUCCESS` ile biter.
- **Olmazsa:** `BOOT`’u basılı tut, `RST`’ye bas bırak, `BOOT`’u bırak, yinele. Kablo veri taşıyor mu bak.

### 2. Masa denemesi

[Masa denemesinin](pi/bolge/masa-denemesi.md) 9 adımını yap. Motor, ESC, servo ve pil bağlı değil.

- **Beklenen:** üç kart `hazır`, `CANH`–`CANL` ≈ 60 Ω, kart sökülünce arıza kodu geliyor.
- **Olmazsa:** ≈ 40 Ω ise ana karttaki 120 Ω sökülmemiştir. Öbür belirtiler o belgenin sonunda.

### 3. Güç kolunu akım sınırlı kaynakla dene

Masa kaynağını **12,0 V, 0,5 A** sınıra ayarla ve pilin yerine bağla. Önce yalnız 5 V düşürücü bağlı olsun; Pi, ESC ve kartlar bağlı değil.

- **Beklenen:** akım 0,1 A’in altında, düşürücü çıkışı 5,0–5,2 V, artı ve eksi doğru.
- **Olmazsa:** kaynak sınıra dayanıyorsa kısa devre var: kapat, `P`–`GND` direncini ölç. Gerilim yanlışsa Pi’yi bağlama.

Sonra sınırı **3 A** yap ve Pi’yi bağla.

- **Beklenen:** Pi açılır, kaynaktan ≈ 0,4–1,3 A çeker (T).
- **Olmazsa:** Pi yeniden başlıyorsa `vcgencmd get_throttled` yaz; `0x0` değilse düşürücü ya da kablo yetmiyor.

### 4. İlk deneme kipini aç

Pi’de `pi/config.json` içinde yalnız bu değeri değiştir:

```json
"ilk_deneme": {"acik": true, "ileri": 0.12, "geri": 0.12, "kartlar": ["F", "M", "R"]}
```

Gaz en çok %12 olur (ayar ne olursa olsun %15’i geçmez), turbo kapanır, araç park sensörü olmadan sürülebilir. `can.offline_locks_drive` ve `park_sensors.timeout_locks_drive` ayarlarına **dokunma**.

Servisi durdur ve denetimi çalıştır:

```bash
sudo systemctl stop zifyr
```

```bash
python3 zifyr.py --check
```

- **Beklenen:** “İLK DENEME KİPİ” yazısı, üç kart ✓, park sensörleri “takılı değil”, `sürüş kilidi: yok`. Pil, eğim sensörü, park kamerası ve ölçülmemiş değerler için uyarı normaldir. Döngü turu 110 ms’nin altında.
- **Olmazsa:** `bölge kartı yanıt vermiyor`: o kartın beslemesi, `CANH` / `CANL`, yüklenen ortam. Döngü 110 ms’yi geçiyorsa `GPIO 14` ve `15`’in 4,7 kΩ dirençlerine bak.

## B. Sehpada, tekerler havada

**Motorun pinyonunu sök**; 8. adıma kadar takma.

### 5. ESC beslemesini ölç, sonra servoyu bağla

Servo ESC’nin BEC’inden beslenir. BEC 6,0 V ve 7,4 V’a ayarlanabilir; servonun sınırı **6,8 V**.

1. Servo **bağlı değilken** pili XT90-S ile tak, ESC düğmesine bas.
2. BEC’in kırmızı ve siyah telini ölç.

- **Beklenen:** 5,8–6,2 V.
- **Olmazsa:** ≈ 7,4 V ise servoyu **bağlama**; ESC kılavuzundaki BEC ayarını 6,0 V yap, yeniden ölç. 0 V ise ESC kapalıdır.

Pili çıkar, servoyu bağla. BEC’in kırmızı teli yalnız servoya gider; ESP32’ye, Pi’ye ve 5 V’a değmez.

ESC pil takılınca kendiliğinden açıldı mı? Not al: GÜÇ KARTI’ndaki düğme rölesinin gerekip gerekmediğini bu belirler.

### 6. Direksiyon

Servo kolunu takma. Pili tak, ESC’yi aç:

```bash
python3 zifyr.py --center-servo
```

- **Beklenen:** servo ortaya gider ve sessiz durur. Ctrl+C ile çık, kolu tekerler düzken tak.
- **Olmazsa:** `Kart sürüş çıkışını açmadı (…)` parantezde nedeni yazar. Servo vınlıyorsa hemen çık: mekanik sınıra dayanıyor.

İnce ayar; sonucu araç profiline (`araclar/zifyr.json`) yedek alarak yazar:

```bash
python3 zifyr.py --olc direksiyon
```

- **Beklenen:** tekerler düz, `k` yazınca `araclar/zifyr.json (yedek: …)` satırı.
- **Olmazsa:** 60 µs’den çok kaydırman gerekiyorsa kolu bir diş kaydır.

### 7. ESC’ye gazı öğret

Pinyon sökülü. Önce ESC kılavuzunun gaz öğretme bölümünü aç; düğme ve ışık sırası oradadır.

```bash
python3 zifyr.py --calibrate-esc
```

Betik nötr, tam ileri, tam geri değerlerini sırayla verir. Sonra ESC’nin çalışma kipini **“ileri / fren / geri”** yap.

- **Beklenen:** ESC her değeri kılavuzdaki gibi onaylar; betik bitince motor durur.
- **Olmazsa:** ışık ya da ses kılavuza uymuyorsa pili çıkar, baştan yap. Onaylanmamış ESC ile devam etme.

Sunucuyu başlat, telefondan `http://zifyr.local:8080` aç:

```bash
python3 zifyr.py
```

- **Beklenen:** “İlk deneme” yazar. **Sür**’e bas, gazı ver: motor yavaş döner; bırakınca durur; dönerken gazı geri çekince frenler.
- **Olmazsa:** “Gazı bırak, sonra yeniden bas” yazıyorsa bir an bırak. “Sürüş kilitli” yazıyorsa nedeni Tanılama → Arızalar’da. Yön tersse ESC kılavuzundaki motor yönü bölümüne bak; tel değiştirmeden önce pili çıkar.

### 8. Üç zorunlu durma sınaması

Kart sıfırlanınca ya da tel kopunca ESC’ye “nötr” değil, **hiç sinyal gitmez**. Motorun durması o anda ESC’nin sinyal kaybı korumasına kalır ve süresi bilinmiyor. Pili çıkar, pinyonu tak, dört tekeri havaya al. Sabit düşük gazda, telefonla videoya çekerek:

| # | Yap | Beklenen | Süre |
|---|---|---|---|
| 1 | Ana kartın `RST` düğmesine bas | motor durur, gaz bırakılıp basılana kadar dönmez | …… sn |
| 2 | Ana kart ile Pi arasındaki USB’yi çek | motor durur (yazılım 0,3 sn’de nötre alır) | …… sn |
| 3 | ESC’nin **sinyal** telini çek | motor durur | …… sn |

Her birini iki kez yap. Hazır bir araca takıyorsan aynı üç sınamayı, STOP ve telefon bağlantısıyla birlikte, panelde [Araç kurulumu](pi/araclar/README.md#araç-kurulumu-ekranı) yaptırır ve kaydeder; ESC beslemesi ve gaz öğretme (5 ve 7) yine buradan yapılır.

- **Olmazsa: araç yere inmez.** Önce ESC’nin sinyal kaybı ayarına bak. Düzelmezse bağımsız nötr üreteci gerekir ([`ana-kart-sema.md` § 6](elektrik/ana-kart-sema.md#6-hazır-modüllerle-ilk-deneme)).

Sonra şunları da dene; hepsinde motor durmalı:

| Yap | Beklenen |
|---|---|
| Telefonun Wi‑Fi’ını kapat | 0,5 sn’de durur. Geri gelince gaz basılıysa **kalkmaz** |
| Oyun kolunu gaz basılıyken kapat | en geç 2 sn’de durur |
| Ön ya da arka kartın beslemesini çek | ≈ 1 sn’de durur, panel “bölge kartı yok” der |
| STOP’a iki kez bas | durur, kilitli kalır; ancak **Sür** açar |
| XT90-S’yi çek | her şey söner |
| Acil durdurma düğmesine bas (yalnız baskılı iki kart ve X10 varsa) | motor boşa düşer, ESC söner, ekran “acil durdurma düğmesi basılı” der. Bırakınca **kalkmaz**; ancak **Sür** açar. Bir de X10’u çekerek dene |

## C. Yerde

### 9. İlk sürüş

Alan ve kişi koşulları [`ilk-deneme.md`](ilk-deneme.md#4-ilk-sürüş)’de. **Araç engel görmez**: durdurmak sana kalır.

1. Panelde Arızalar sekmesi yalnız park sensörünü ve pili eksik göstermeli.
2. Gazı ver, 5 m git, bırak. Üç kez.

- **Beklenen:** hesaba göre en çok ≈ 1,1 m/sn (13 diş, %12), yani yürüyüş hızı. Gazı bırakınca kendi yavaşlar.
- **Olmazsa:** belirgin hızlıysa dur; `ilk_deneme.ileri`’yi 0,08 yap ve pinyon ile dişli oranını denetle. Hiç kalkmıyorsa 0,15’e kadar çıkar.

3. 5 dk sürdükten sonra pili, motoru, ESC’yi ve fişleri ölç.

- **Beklenen:** hepsi elle tutulabilir.
- **Olmazsa:** 60 °C’yi geçen parça soğumadan ve nedeni bulunmadan sürme.

### 10. Ölç ve yaz

Ölçülene kadar araç güvenli değeri kullanır ve gaz %15’i geçmez. Her komut araç profilinin (`araclar/zifyr.json`) yedeğini alır, olmayacak değeri reddeder; sunucuyu yeniden başlatınca geçerli olur.

| Değer | Teker (hall) sensörü varsa | Yoksa |
|---|---|---|
| `v_full_mps`, tam gaz hızı | `python3 zifyr.py --olc hiz` | aşağıdaki hesap, sonra `--yaz v_full_mps=…` |
| `coast_mps2`, gazsız yavaşlama | `… --olc yavaslama` | hız² ÷ (2 × durma yolu), `--yaz coast_mps2=…` |
| `esc_brake_mps2`, tam fren | `… --olc fren` | hız² ÷ (2 × fren yolu) ÷ fren gücü, `--yaz esc_brake_mps2=…` |
| `steer_center_us` | 6. adımda yapıldı | aynı |
| `ring_limit_us`, `duzelt_m` | park sensörü takılınca `--olc cinlama`, `--olc mesafe` | gerekmez |

`--olc hiz` çalışırken aracı her zamanki gibi sürersin; komut yalnız izler ve üç örnekte yazar. Araç yerde sürülürken Mac’ten SSH ile bağlı kal ki örnekleri göresin.

**Elle hız:** 10 m’yi sabit gazda, hız oturduktan sonra ölç. İki ayrı gazla yap, çünkü ESC düşük gazda ölü bölgelidir ve tek ölçüm hızı **düşük** gösterir:

`tam gaz hızı = v₂ + (v₂ − v₁) ÷ (gaz₂ − gaz₁) × (1 − gaz₂)`

Örnek: %8’de 0,5 m/sn, %12’de 1,0 m/sn → 1,0 + 0,5 ÷ 0,04 × 0,88 = 12 m/sn. Gaz oranını bilmek için `ilk_deneme.ileri`’yi (config’te noktayla: `0.08`, `0.12`) sırayla değiştir, sunucuyu yeniden başlat, çubuğu sonuna kadar it.

- **Beklenen:** 13 dişte hesap ≈ 9,5 m/sn, 18 dişte ≈ 13,2 m/sn ([hesap](alisveris-listesi.md), 11,1 V’ta). Durma yollarında üç ölçümün **en kötüsünü** yaz.
- **Olmazsa:** sonuç hesabın altındaysa hesabı yaz (yüksek değer güvenli taraftır). Üç ölçüm birbirinden %15’ten çok ayrılıyorsa yeniden ölç.

### 11. İlk deneme kipinden çıkmak

`ilk_deneme.acik`’ı `false` yapmak için üçü de gerekir: 12 park sensörü ölçüyor, hız ve fren değerleri `olculdu` altında, pil ölçülüyor. Eksikken `false` yaparsan araç bozulmaz: park sensörü yoksa sürüş kilitlenir, öbürlerinde gaz %15’te kalır.

## Bitirince

1. Panelde **Kapat**, Pi’yi `sudo poweroff` ile kapat, ışığı sönünce XT90-S’yi çek.
2. Pili araçtan çıkar, hücreleri ölç: fark ≤ 0,03 V.
3. Bir günden uzun bekleyecekse 3,80–3,85 V/hücrede, LiPo çantasında, serin yerde sakla.
