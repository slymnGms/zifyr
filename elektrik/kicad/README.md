# GÜÇ KARTI: KiCad dosyaları

**Bu kartı henüz sipariş etme.** KiCad kural denetimi hatasız, ama kart üretilmedi, ölçülmedi ve bir devre kartı uzmanı bakmadı. Kart 3S LiPo pilin tam akımını taşır; hata yangın çıkarabilir.

Sipariş için kalan:

1. Devre kartı uzmanı ya da ikinci bir göz: güç yolu, LM74800 / LM74502, XT60 yönü.
2. Üretici onayı ([üretim notu](uretim/URETIM.md)): 4 kat 2 oz, 0,20 mm yol, dolgulu-kapaklı delik ve ± 0,05 mm pres geçme delik JLCPCB ile PCBWay’in yazdığı sınırların içinde (25 Aralık). Pres geçme ve dolgu siparişte ayrıca yazılır, yazılı onay beklenir. Renk de seçilir: **siyah maske, beyaz baskı**; seçilmezse yeşil gelir.
3. 470 µF polimerin stoğu ve pilin denge fişi (JST-XH) alırken bakılacak. 47 Ω’un, F0’ın ve RS1’in aşırı yük dayanımı veri sayfalarından yeterli.
4. Kart 1:1 kâğıda basılıp eldeki parçalar üstüne konacak: XT60, X0, F0, F1, F3, RS1.
5. 3D model yeni yerleşimle (RS1, F0, F3, K1) yeniden üretilecek; RS1 ile braket kolu arası bakılacak.

Isı yalnız hesaplandı: sürekli 30 A, 60 A en çok ≈ 20 sn. İlk kart ölçülmeden bu sınırların üstüne çıkılmaz.

## Uzman denetimi: ESC gücünün kesilmesi

28 Aralık 2026’da eklenen devre **yalnız hesaplandı**. Güvenlik bu devreye bağlı olduğu için sipariş öncesi bir elektronikçi şunlara tek tek bakmalı. Devre: [GÜÇ KARTI 2.4, 2.13–2.15](../guc-karti-sema.md#213-esc-gücü-yalnız-gaz-darbesi-varken-algılayıcı-ve-q17), [ANA KART X10](../ana-kart-sema.md#acil-durdurma-x10-ve-kilit), hesap [`kesme_hesap.py`](../kesme_hesap.py), arıza çizelgesi [`fiziki-ekler.md` § 1.1](../../fiziki-ekler.md#1-acil-durdurma).

- [ ] **D9 BAV99’un bacakları:** 1 anot (GND), 2 katot (`PULS_OK`), 3 orta (`PULS_B`). Alınan markanın çizimiyle karşılaştır; D10 PESD5V0S2BT ve D8 / D7 (ANA KART) için de.
- [ ] **Algılayıcı köşeleri:** kapı en az 1,98 V, Q17 için 1,62 V yeter mi? BSS138’in 1,5 V eşiği 1 mA’dedir; burada ≈ 0,1 mA geçer.
- [ ] **Sıcakta sızıntı:** 1 MΩ’luk düğümde 85 °C’de 0,4 µA varsayıldı (T). Kart kiri ve nem dahil gerçekçi mi; kart cilalanmalı mı?
- [ ] **ESC’nin gürültüsü:** ESC çalışırken `ESC_PWM` hattına binen gürültü, darbe yokken algılayıcıyı dolduracak kadar olabilir mi? 60 A’de osiloskopla bakılacak nokta: TP21.
- [ ] **Q2’nin yük altında kapanması:** ESC_P’deki 2980 µF yüzünden sıfır gerilimle kapandığı söyleniyor. ESC kapasitörü sökük ya da eskimişken de güvenli alanda mı? Pil tarafındaki ≈ 1 µH (T) enerjisi D1’e giriyor.
- [ ] **Ön dolum her sürüş açılışında** yineleniyor: 2 × 47 Ω ve PTC1 art arda 20 açılışta soğuyor mu?
- [ ] **ESC’nin BEC’i sürekli açılıp kapanıyor:** ESC üreticisi buna izin veriyor mu, ayarları bozuluyor mu?
- [ ] **Kilit (U9, U10, Q6):** açılışta U10’un ilk durumu belirsizdir. `ESTOP_F` 100 nF ile yavaş yükseldiği için `CLR̅` ≈ 1 ms düşük kalıp kilidi siliyor: 3,3 V’un gerçek yükseliş hızıyla yetiyor mu?
- [ ] **İki yol gerçekten bağımsız mı:** ortak nokta X10 fişi, düğmenin gövdesi, `V3_ANA` ve GND. Ortak tek arıza kaldı mı?
- [ ] **Kısa basış:** NC-B yapışık ve basış 0,5 sn’den kısa ise araç yeniden sürebilir. Kabul edilebilir mi?
- [ ] **Fren kaybı:** gücü kesmek motor frenini de bitirir. Yokuşta bırakılan araç yuvarlanır.
- [ ] **Şarj algısı:** 47 kΩ + BAS116, gerçek fişin temas direnci ≤ 7,8 kΩ iken kesin algılıyor. Kirli pimde bu sınır yeter mi?
- [ ] **TPS22945:** kısa devrede 40–160 ms’de bir yeniden deniyor; `V3_ANA`’daki 100–200 mA’lik, 5–20 ms’lik darbeler ESP32’yi etkiler mi? ANA KART’ta U12’nin çıkış kapasitörü yongadan 36 mm uzakta: akım sınırı kararlı kalıyor mu?

Kartın açıklaması, betiklerin çalışma sırası ve sipariş öncesi kalan işler: [guc-karti-sema.md](../guc-karti-sema.md), bölüm 6.2.2.
