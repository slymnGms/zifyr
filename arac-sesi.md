# Aracın sesi ve müzikle ışık

Aracın kendi hoparlöründen çıkan sesler ve müziği izleyen ışık. Hepsi **benzetimde** denendi: hoparlör ve amfi alınmadı, araç kurulmadı. Bütün sesler hesapla üretilir; ses dosyası indirilmez, oyun, marka, film ya da resmî siren sesi yoktur. V8 aynı hesapla telefonda, panelde ve Unity penceresinde de çalar.

Telefonun konuştuğu sesli uyarılar ayrıdır: [sesli-uyarilar.md](sesli-uyarilar.md).

## Ne nerede

| Özellik | Panel | iPhone |
|---|---|---|
| Motor sesi bu telefonda: sekiz motor | Araç → Ekran ve ses → Aracın sesi → **Bu telefon** | Sürüş → Daha fazla → **Ses** |
| Motor sesi araçta: aynı sekiz motor, türbin, dizel, elektrikli | aynı sayfa → **Motor** | aynı sayfa |
| Gaz verip dinlemek | aynı sayfa, düğmeye basılı tut | aynı sayfa |
| Lastik ve rüzgâr sesi, ayrı düzeyi | aynı sayfa | aynı sayfa |
| Vites sesi (gaza dokunmaz) | aynı sayfa | aynı sayfa |
| Yapay vites | aynı sayfa | aynı sayfa |
| Yavaş gidiş sesi | aynı sayfa | aynı sayfa |
| Korna | sürüş ekranı, H tuşu, oyun kolu | sürüş ekranı, oyun kolu, Ses sayfası |
| Kısa sesler (Selam, Neşeli, Şaşkın, Olmaz, Hazır) | Korna sekmesi | Ses sayfası |
| Nöbette alarm | Alarm sekmesi | Ses sayfası |
| Araçtan konuşma | yok: tarayıcı http’de mikrofon vermez | Ses sayfası |
| Müziği dinleyen ışık | Işıklar → Gösteri, yalnız durdurur | Işıklar |

Telefonun motor sesi araçta hoparlör olmadan da çalar. Hoparlör takılı değilse ötekiler çizilmez; Tanılama → Bu araç listesinde kapalı görünür. Müziği dinleyen ışık hoparlör istemez.

## Motorlar nasıl çalışır

Eski V8 sekiz turluk tek bir döngüydü: her tur birbirinin aynısıydı ve devir artınca aynı kayıt hızlanıyordu. Gazla tınısı neredeyse değişmiyordu. Yenisinde iki parça var:

**Devir modeli** (`pi/devir.py`). Gaz, hız ve kaymadan devir, vites ve motorun yükü çıkar. Rölanti hafif oynar. Kalkışta kavrama kayar, vites büyürken gaz kısacık kesilip devir düşer, küçülürken devir yükselir. Gaz bırakılınca motor freni devri indirir, sınırda ateşleme kesilir. Teker kayarsa devir de fırlar. Vites oranları aracın o anki hız kademesine göre ayarlanır: 4 km/sa kademesinde de vites duyulur, ama kısa vitesler atlanabilir. Ekrandaki devir sayısı sesin çaldığı devirdir.

**Ses** (`pi/v8_ses.py`). Her silindirin egzoz ve emme darbesi ayrı ayrı, krank açısına göre dizilir. Darbeler önceden hesaplanmış bir tablodan gelir (`pi/static/ses/motor.bin`, `pi/tools/motor_tablo.py` üretir). Her darbe bir öncekinden biraz farklıdır; yükle parlaklık, emme sesi ve sertlik artar. Gaz birden bırakılınca ölçülü patlamalar gelir. Lastik uğultusu ve rüzgâr hızla, lastik çığlığı kaymayla açılır.

| Karakter | Nasıl |
|---|---|
| V8 Klasik | Çapraz krank, düzensiz homurtu |
| V8 Sokak | Susturuculu, daha yumuşak ve kalın |
| V8 Yarış | Düz krank, tiz, 8.000 devrin üstüne çıkar |
| Sıralı 6 Turbo | Pürüzsüz, turbo ıslığı dolar; gaz kesilince basınç geri kaçar: tu tu tu |
| Sıralı 6 Çift Turbo | 8.200 devre çıkan çığlık; gaz kesilince valften pışt |
| Kompresörlü V8 | Kaba homurtu, üstünde devirle yükselen vınlama |
| V10 | İki sıra eşit olmayan aralıkla ateşler, tok ve sert |
| Boksör 4 Turbo | Kolları eşit olmayan egzoz: kesik kesik gurultu, kısa pışt |

Adlar motor türüdür. Marka, model ya da başkasının kaydı kullanılmaz; sesler bu motor türlerinin silindir düzeninden hesaplanır, belli bir aracın kopyası değildir.

**Turbo ve kompresör.** Turbonun basıncı yükte dolar, ıslık onunla tizleşir. “Tu tu tu” yalnız basınç doluyken gaz bırakılırsa gelir: 8–16 vuruş, gittikçe seyrek ve zayıf. Az gazda duyulmaz, vites büyürken bir iki vuruş gelir, yeniden gaz verince hemen kesilir. Kompresör turbo gibi dolmaz, vınlaması devirle birebir yükselir.

Türbin, dizel ve elektrikli eski döngülü yöntemle çalışır.

Küçük hoparlör 200 Hz’in altını veremez. Telefon ve araç hoparlörü için ayrı bir çıkış vardır: temel sesin üst katlarını güçlendirir, kulak bası bunlardan tamamlar. Kulaklıkta geniş çıkış kullanılır; iPhone bunu kendi seçer, panelde “Kulaklıkla dinliyorum” anahtarı vardır.

**Dört eş kod.** Aynı hesap Python, JavaScript, Swift ve C# olarak yazılıdır: `pi/devir.py` + `pi/v8_ses.py`, `pi/static/ses-motor.js`, `MotorSesi.swift`, `MotorSesi.cs`. Biri değişirse dördü de değişmelidir; `pi/tests/test_motor_ortak.py` çıkışlarını karşılaştırır.

## Nerede çalar

| Yer | Başlangıçta | Not |
|---|---|---|
| Zifyr ve Zifyr Yarış, iPhone | Araçta hoparlör yoksa açık, varsa kapalı | Sessiz anahtarı susturur. Çalan müziği kesmez. Uyarı okunurken ve mikrofon açıkken susar. Telefon görüşmesi bitince kendiliğinden döner |
| Panel | Kapalı | Tarayıcı sesi ancak bir dokunuştan sonra açar. Uyarı okunurken kısılır |
| Unity penceresi | Kapalı, **V** ile açılır | Telefon da çalıyorsa iki ses üst üste biner |
| Aracın hoparlörü | Hoparlör takılınca, sahip açarsa | Uyarılar öne geçer |

iPhone parçası tek başınadır: `TelefonSesi.ortak` yalnız gaz, hız ve kayma ister. Artırılmış gerçeklikteki sanal sürüş de aynı nesneyi besler: ses START ile başlar, STOP ile kesilir, ayarı Ses sayfasındadır.

## Hangi ses öne geçer

Üstteki alttakini kısar; toplam düzey hiçbir zaman 0,8’i geçmez.

1. STOP: motor, korna, kısa ses, konuşma ve alarm hemen kesilir, kısa bir “durdu” sesi çalar. Parmak kornada ya da konuşma düğmesinde kaldıysa bırakıp yeniden basmadan başlamaz.
2. Engel uyarısı ve park bipi. Ses düzeyi sıfıra indirilse de duyulur.
3. Nöbet alarmı
4. Yavaş gidiş sesi. Korna ve konuşma bunu kısmaz.
5. Konuşma, korna, kısa ses
6. Motor sesi

## Sınırlar

| Ne | Sınır |
|---|---|
| Korna | Sahip: basış başına 3 sn. Misafir: 1 sn, sonra 5 sn ara; sahip kapatabilir |
| Vites sesi | Yalnız sestir, gaza dokunmaz |
| Yapay vites | Gazı yalnız azaltır, artırmaz. Asistan, sabit hız ya da kayma koruması çalışırken gaza dokunmaz. Kapalı başlar |
| Yavaş gidiş sesi | Kimsenin duyacağı kesin değildir. Güvenlik önlemi yerine geçmez, çevreye yine sürücü bakar |
| Nöbet alarmı | 5, 10, 20 ya da 30 sn, sonra susar. Kapalı başlar. Düz bip sesidir |
| Konuşma | Tek yön, yalnız sahip, basış başına 30 sn, aynı anda tek telefon. Yalnız bellekte durur, çalınınca silinir |
| Müzikle ışık | Yalnız duran araçta. Saniyede üçten az çakar; sınır araçtadır, telefon aşamaz |

## Mikrofon

İzin yalnız düğmeye basınca, nedeniyle istenir. İki işi vardır:

- **Konuşma:** ses 60 milisaniyelik parçalarla doğrudan araca gider, telefonda da araçta da dosyaya yazılmaz.
- **Müzik:** ses telefondan çıkmaz. Telefon onu üç sayıya (bas, orta, tiz) ve “vuruş oldu” bilgisine çevirir, araca yalnız bunlar gider.

Ekrandan çıkınca, uygulama arkaya geçince ya da telefon çalınca mikrofon kapanır. Zifyr Yarış’ta mikrofon kodu ve izni yoktur.

## Benzetimde dinlemek

```bash
cd pi && python3 -B zifyr.py --sim --sim-ses
```

`--sim-ses` hoparlörü takılı sayar. Panelde **Aracın sesi → Sesi bu telefonda çal** açılınca aracın sesi tarayıcıdan duyulur. numpy yoksa ses kapalı kalır, araç yine çalışır.

Örnek dosyalar (42 WAV, yaklaşık 35 MB). `surus30-` ile başlayanlar her motorun aynı 30 saniyelik sürüşüdür: rölanti, kalkış, vites büyütme, gaz kesme, kayma, duruş.

```bash
python3 -B tools/ses_ornek.py ~/Desktop/zifyr-sesleri
```

## Ölçülenler

Hepsi 2026-12-26’da bu Mac’te, bilgisayar başka işlerle çok yüklüyken ölçüldü. Gecikme, gazın sese girdiği andan sesin rölantiden ayrıldığı ana kadardır.

| Yol | Gaz → ses | STOP → sessizlik |
|---|---|---|
| Araç: sentez, karıştırma ve boru (hoparlör yerine sahte `aplay`) | 34–86 ms, birkaç ölçüm | 47–69 ms |
| Yalnız ses hesabı, 256 örneklik blok | 19–23 ms | 3 ms |
| Yalnız ses hesabı, panelin 512 örneklik bloğu | 29–38 ms | 3 ms |

Panelde buna 23 ms’ye kadar blok beklemesi ve tarayıcının bildirdiği 16 ms çıkış eklenir; toplam hesapla 100 ms’nin altındadır, uçtan uca ölçülmedi. Telefondaki ses gazı ekrandan doğrudan alır, araçtan dönmesini beklemez. Araçtan çıkan seste Wi-Fi süresi ayrıca eklenir.

İşlem yükü bu Mac’te tek çekirdeğin payı olarak: C# % 0,6–1,6, JavaScript % 0,5–1,1, Swift % 0,04–0,14. Raspberry Pi 5’te ve gerçek iPhone’da ölçülmedi.

## Gerçek araçta

Parça: MAX98357A amfi modülü + 30 × 40 mm, 4 Ω hoparlör. Yerleri ve kabloları modelde hazır, parçalar alınmadı ([fiyat ve bağlantılar](eksik-donanim.md#ucuz-parçalar-yeri-hazır)).

- **Hoparlör** katın sağ şeridinde, koni yukarı, dört M2 × 11 mm dikmede. Yedek modül yerinin arkasındadır, o yer boş kalır.
- **Amfi** Pi’nin sağında, iki M2 vidada.
- **`K_SES`**, 8 cm: Pi şeridinin üstüne çıkan pim uçlarına lehimlenir, amfide 6’lı fiş.

| Amfi | Hat | Pi pimi |
|---|---|---|
| VIN | 5 V | 2 |
| GND | GND | 6 |
| BCLK | GPIO 18 | 12 |
| LRC | GPIO 19 | 35 |
| SD | GPIO 20 | 38 |
| DIN | GPIO 21 | 40 |

- **`K_SPK`**, 5 cm: amfiden hoparlöre. İki teli de toprağa değdirme, amfi köprü çıkışlıdır.
- Tepe akım 0,8 A, Pi’nin 5 V’undan. Akım hesabında sayıldı.

Takınca `pi/araclar/zifyr.json` → `ses: true`. Çıkış `aplay` iledir; açılamazsa Ses sayfası nedenini yazar.

Gerçek araç bekleyenler:

- Küçük hoparlörün bas sesi ne kadar verdiği, seslerin dışarıda ve motor gürültüsünde duyulup duyulmadığı, 0,8 tavanının hoparlörü zorlayıp zorlamadığı
- `aplay` ve ses kartının kendi gecikmesi, Raspberry Pi 5’teki işlem yükü
- V8 seslerinin kulağa nasıl geldiği: yalnız izge, düzey ve sayılarla denetlendi, ilk üç V8’i kullanıcı dinleyip beğendi, sonraki beş motor daha dinlenmedi
- Gerçek iPhone’da sessiz anahtarı, telefon görüşmesi, çalan müzik, kulaklık takıp çıkarma, pil ve gecikme
- Yapay vites kesintisinin araçta sarsıntı yapıp yapmadığı
- Gerçek iPhone mikrofonuyla konuşma ve müzik, hoparlörden mikrofona dönen ses
- Nöbette gerçek dokunuşla alarm

## Kod

`pi/arac_sesi.py` (kurallar ve iletiler), `pi/ses_uretim.py` (sentez ve karıştırma), `pi/devir.py`, `pi/v8_ses.py`, `pi/tools/motor_tablo.py` (sekiz performans motoru), `pi/vites.py`, `pi/muzik_isik.py`, `pi/static/surus-araba-ses.js`, `surus-motor-ses.js`, `ses-motor.js`; iPhone’da `TelefonSesi.swift`, `MotorSesi.swift`, `ArabaSesi.swift`, `Mikrofon.swift`, `MuzikCozucu.swift`; Unity’de `MotorSes.cs`, `MotorSesi.cs`. Testler: `pi/tests/test_devir.py`, `pi/tests/test_motor_ortak.py`, `pi/tests/test_arac_sesi.py`, `pi/tests/test_ses_uretim.py`, `simulasyon/tests/test_muzik_cozucu.py`.
