# Koruma: bağlantı, unutma, sıcaklık, güncelleme, direksiyon, pil

Araç henüz yapılmadı. Buradakiler **benzetimde ve sahte donanımla** geçti, araçta denenmedi. **(T)**: üretici değeri değil, seçilmiş başlangıç değeri. Araçta ölçülüp düzeltilecek.

Sürüşe karışan korumaların ortak kuralı: yalnız **kısarlar**. Hız ve gaz sınırları, 0,5 saniyelik kopma duruşu, STOP ve asistan olduğu gibi durur. Fren gücü hiçbir korumada azalmaz. Aynı anda birden çok sınır varsa en sıkısı geçerlidir. Ayarlar `pi/config.json` → `koruma`, bütün varsayılanlar `pi/koruma.py` → `AYAR`.

![Sürüş ekranında bağlantı, sıcaklık ve unutma uyarıları](assets/img/koruma/uyarilar.jpg)

Var olanlar yinelenmedi: akım sınırı (`akim_koruma`), pil gerilimi, pil ve Pi sıcaklığı, sessiz kol ve “önce gazı bırak” kuralı `pi/zifyr.py` içindedir. Güncelleme kilidi de o ortak kilit yolunu kullanır. Motor soğuyunca basılı gaz aracı fırlatmaz, önce bırakılır.

## 1. Bağlantı

Telefonla araç arasındaki gidiş dönüş süresi ve geciken komutlar sürekli ölçülür. Pi bir Wi-Fi ağına bağlıysa sinyali de okunur.

| Kademe | Gecikme (T) | Kayıp (T) | Ne olur |
|---|---|---|---|
| Uyarı | 150 ms üstü | %5 üstü | Yazı ve çubuk simgesi, hız aynı |
| Zayıf | 250 ms üstü | %15 üstü | Güç en çok %30 |
| Çok zayıf | 400 ms üstü | %30 üstü | Güç en çok %15 |
| Kopma | 0,5 sn komut yok | | Var olan duruş, değişmedi |

- Kötüleşme 0,4 sn, iyileşme 3 sn sürmeden kademe değişmez. Geri dönüş eşikleri daha düşüktür, bu yüzden sınırda titremez.
- Zayıf Wi-Fi sinyali tek başına yalnız uyarır. Pi kendi ağını kurduysa sinyal “ölçülmüyor” yazar.
- “Kayıp”, 400 ms içinde yanıtı gelmeyen yoklamaların payıdır. TCP’de paket kaybolmaz, gecikir.
- Başka telefon geçince öncekinin kötü bağlantısı ona yazılmaz. Araca bağlı Bluetooth kol telefonun bağlantısından etkilenmez.

## 2. Unutma

10 dakika kullanılmayan araç telefonda ve ışıkla uyarır, 2 dakika sonra kendini kapatır (T). “Açık tut” 30 dakika erteler. Şarjda, servis modunda, güncellemede ve sürüşte çalışmaz.

Sıra var olan yoldur: aracın kendi Kapat sırası → `systemctl poweroff` → `install.sh --kart` ile kurulan betik → GÜÇ KARTI pili 15 saniye sonra keser.

> **Güç kartı olmayan araçta yazılım pili kesemez.** Pi kapanır ama pil bağlı kalır ve boşalmaya devam eder. Pi’nin yeşil ışığı sönünce **pil fişini elle çek**. Ekran da bunu ister. Güç kartı takılınca `koruma.guc_karti: true` yap. Ayar açık olsa bile kart yanıt vermiyorsa ekran yine pil fişini ister.

Şarjı araç, güç kartının fiş bilgisinden ya da eksi pil akımından anlar. İkisi de olmayan araçta pili aracın dışında şarj et.

## 3. Motor ve ESC sıcaklığı

**Alt ön bölme takılacaksa bu iki sensör şarttır** ([`havalandirma.md`](havalandirma.md) § 9): fan bozulursa bölme önden giren rüzgârı da keser. Sensörler takılıp `takili: true` yapılmadan bölmeyi takma.

**Bugün ikisi de ölçülmüyor.** Ekranda “Ölçülmüyor” yazar, tahmin gösterilmez ve güç kısılmaz. Ölçülenler: üç bölge kartı, ana kartın yanındaki hava, pil ve Pi işlemcisi.

| | Kısmaya başlar | Durdurur | Yeniden açar | Kaynak |
|---|---|---|---|---|
| Motor kılıfı | 80 °C (T) | 95 °C | 75 °C (T) | [Hobbywing 4274SL G2 kılavuzu](https://support.hobbywingdirect.com/hc/en-us/article_attachments/21803443023763): kılıf 100 °C’nin altında kalmalı |
| ESC kılıfı | 70 °C (T) | 85 °C (T) | 65 °C (T) | [8BL150 G2 kılavuzu](https://cdn.shopify.com/s/files/1/0109/9702/files/QuicRun_WP_8BL150_G2_system_EN.pdf) aşırı ısı koruması der, sayı vermez |

Takılı sensör koparsa güç %30’a iner (T). Motor sıcaktan durmuşken koparsa 10 dakika kapalı kalır.

Kısa devre ve kopuk tel “soğuk” sayılmaz: ikisi de “ölçülmüyor” demektir. Ölçüm yongası susarsa ya da donarsa kart eski değeri yollamaz (0,5 sn), Pi de 1 sn’den eski paketi okumaz. Ölçüm 2 sn gelmeyince güç inmeye başlar.

### Parça ve bağlantı

Yazılımın iki ucu da hazır, benzetimde bütün zincir denendi. **Parça alınmadı, hiçbir sıcaklık gerçekten ölçülmedi.**

**Kartta bu iki sensöre ayrılmış uç yok.** ANA KART’ın iki sıcaklık girişi dolu: GPIO 9 kartın kendisi, GPIO 10 (`RT1`) üst katın havası. `RT1` motora ya da ESC’ye uzatılmaz: o girişte 75 °C sürüşü kilitler. Ama **`X6` fan fişinin dört ucu boş** ve gereken hattı taşıyor. Kart çizimi değişmeden bağlanır:

| Modül (ADS1115) | Nereye |
|---|---|
| VDD | `X6`-5 `V3_ANA` (3,3 V). **5 V verme** |
| GND | `X6`-3 |
| SDA / SCL | `X6`-6 / `X6`-7 |
| ADDR | modülün kendi VDD’sine: adres **0x49**. Boş ya da GND’de kalırsa 0x48 olur, pil ölçümüyle çakışır |
| A0 | motor NTC’si; öbür ucu GND. A0 ile VDD arasına 10 kΩ %1, A0 ile GND arasına 100 nF |
| A1 | ESC NTC’si, aynı düzen |

- **Parça:** 2 adet halkalı uçlu 10 kΩ NTC (B 3950, en az 125 °C), 1 ADS1115 modülü, 2 × 10 kΩ %1, 2 × 100 nF, 4 Nano-Fit uç.
- **Yer:** modül üst katta, `X6`’nın yanında. Uzun olan NTC telidir, I2C kısa kalır: şasideki bir tel kısa devre olursa yalnız o sensör düşer. Kat kalkınca ayrılsın diye iki NTC teline ara fiş konur. Modül katın sol şeridinde, iki M2 × 10 mm dikmede; iki NTC fişi modülün arka kenarında (motor 2’li, ESC 3’lü, yer değiştiremez). Yer ve tel yolu 3D modelde: `X6` telleri 8, ESC 15, motor 20 cm.
- **Uçlar:** biri motorun arka kapak vidasına, biri ESC’nin üstüne; modelde ESC gövdesindeki düz yerdedir, gerçek ESC gelince vidası seçilir. Teller faz kablolarından uzak geçer, çifti burulur.
- **Modüldeki SDA ve SCL çekme dirençleri (çoğunda 10 kΩ) sökülür:** hattın toplamı 1,5 kΩ’un altına inmesin (`elektrik/kartlar.md`).
- Giriş nem sensörü (SHT40) ileride istenirse aynı dört ucu paylaşır, adresi başka (0x44).
- **Daha temizi:** GÜÇ KARTI henüz basılmadı; ikinci ADS1115 o karta çizilirse modül ve `X6` telleri gerekmez. Yazılım aynı kalır. Çizim bu turda değiştirilmedi.

### Masada ilk deneme

Pil ve motor bağlı değil; ANA KART yalnız USB’den beslenir. Modülü fiş takılı değilken bağla.

1. Multimetreyle modülde VDD–GND arası kısa mı bak. ADDR ile VDD arası 0 Ω olmalı. `araclar/zifyr.json` → `koruma.isi.motor.takili` ve `esc.takili`: `true`.
2. NTC yerine **10 kΩ direnç** tak, kartı aç. `python3 zifyr.py --check` iki satırda da 25 °C ± 1 yazmalı.
3. Dirençleri sırayla değiştir:

| Direnç | Okunması gereken | Ne olur (motor / ESC) |
|---|---|---|
| 33 kΩ | ≈ 0 °C | bir şey yok |
| 1,5 kΩ | ≈ 75 °C | motor tam güç, ESC kısık |
| 1,2 kΩ | ≈ 82 °C | ikisi de kısık |
| 820 Ω | ≈ 94 °C | motor çok kısık, ESC durur |
| 680 Ω | ≈ 101 °C | ikisi de durur |

4. A0’ın telini çek, sonra A0’ı GND’ye değdir: ikisinde de “okunmuyor” yazmalı, öbür sensör okumayı sürdürmeli. “Ölçülüyor ama ayarı kapalı” yazıyorsa 1. adımdaki ayar unutulmuştur.
5. Modülün fişini çek (kart kapalıyken), aç: ikisi de “okunmuyor” der, kart çalışmayı sürdürür.
6. Gerçek NTC’leri tak. Oda sıcaklığında ikisi birbirine 1 °C’den yakın olmalı. Birini parmağınla ısıt: **doğru satır** yükselmeli.
7. Araçta, tekerler havada, düşük gazda sür; motor NTC’sinin telini çek: 2 saniye sonra güç %30’a inmeye başlamalı, ekranda “ölçülmüyor” yazmalı.
8. İlk sürüşte lazer ya da kızılötesi ölçerle motor kapağına bak, ekrandakiyle farkı yaz. Fark 5 °C’yi geçerse uç iyi değmiyordur.

**Yazılımın göremediği:** vidasından çıkıp havada sallanan sensör ortam sıcaklığını okur, sağlam görünür. Her bakımda uca elle bak. NTC yerine B 3988 olan parça takılırsa 80 °C’de ≈ 0,6 °C fazla okur, önemsiz.

## 4. Güncelleme

![Güncelleme sayfası: reddedilen paket, hazır paket, geri dönüş; sağda kapanan aracın ekranı](assets/img/koruma/guncelleme.jpg)

Tanılama → Arızalar → **Yazılım güncelleme**. Yalnız araç sahibine açıktır. Hiçbir şey kendiliğinden inmez ve kurulmaz.

Bir kez bilgisayardan (SSH):

```bash
./install.sh --iki-surum
```

`~/zifyr` altında iki yuva kurar (`a`, `b`). Sonraki her sürüm boş yuvaya yazılır, çalışan sürüme dokunulmaz. Kurulumdan sonra ayarların yeri `~/zifyr/<etkin yuva>/config.json` olur. Ölçüm ve denetim komutlarını da oradan çalıştır, yoksa değer eski klasöre yazılır: `python3 ~/zifyr/baslat.py --olc hiz`.

**Kurma koşulları:** araç duruyor, pil ölçülüyor ve en az %40 (T), şarj hatası yok, imza doğru, sürüm daha yeni, bağlı kartların yazılımı yeterli. Pil ölçülmüyorsa kurulmaz. Güç kartı olmayan ilk araçta pil ölçülmediği için telefondan güncelleme çalışmaz: `./install.sh --iki-surum` komutunu SSH ile yeniden çalıştır.

**Sınav:** yeni sürüm sürüş kilitliyken açılır. Donanım, sürüş döngüsü, panel ve araçta olması gereken kartlar 8 saniye üst üste iyi olmalı. 75 saniyede geçemezse eski sürüm açılır. Elektrik sınavda kesilirse en çok iki açılış hakkı vardır, sonra eskiye dönülür. Ayarlar ve kayıtlar yeni sürüme kopyalanır, geri dönüşte eskileri ezilmez.

**İnternet yoksa** `.zfr` dosyası telefondan seçilir. İnternetten bakmak için `koruma.guncelleme.adres` https adresi olmalı. Şimdi boş, yayımlanmış paket yok.

### İmza anahtarı

Paketler Ed25519 ile imzalanır. Anahtar üretilmedi ve depoda yok. Sen üreteceksin, OpenSSL 3 gerekir:

```bash
openssl genpkey -algorithm ed25519 -aes256 -out ~/zifyr-imza.pem
```

```bash
openssl pkey -in ~/zifyr-imza.pem -pubout -out ~/anahtar.pem
```

- **Gizli anahtar** (`zifyr-imza.pem`): parolalı kalsın. Depoya, buluta, Pi’ye ya da telefona koyma. Bir kopyasını çevrimdışı bir USB bellekte sakla, parolayı parola yöneticinde tut.
- **Açık anahtar** (`anahtar.pem`): araçta `~/zifyr/anahtar.pem`. Yalnız SSH ile konur, telefondan değişmez. Yoksa güncelleme kapalıdır.
- **Kaybolursa:** SSH ile yeni açık anahtarı koy. **Çalınırsa:** aynısını hemen yap, eski anahtarla imzalanan paketler o anda geçersiz olur.

Paket yapma, `pi/surum.json` artırılıp commit edildikten sonra:

```bash
python3 pi/tools/paket.py --anahtar ~/zifyr-imza.pem --cikti zifyr-0.5.0.zfr --not "Ne değişti"
```

### ESP32 kartları

Bu turda telefondan güncellenmezler. `surum.json` → `kart_en_az` değerinden (0.4.0) eski kart yazılımı var olan uyumsuzluk kilidine (U-035) girer ve sürüş açılmaz.

Plan: (1) ana kart, USB üstünden ESP32’nin iki OTA bölmesine yazar; (2) ön ve arka kart, ana kart üzerinden CAN ile; (3) imzayı Pi, özeti kart doğrular; (4) her kart kendi sınavını geçmezse önceki bölmeye döner; (5) kartlar tek tek güncellenir, bu sırada DRIVE_EN kapalı kalır.

## 5. Direksiyon

**Teker sıkışması algılanamaz.** Servonun akımı da konumu da ölçülmüyor: servo fişi üç telli (artı, eksi, darbe), pil akımı ölçümünde ise motor baskın. Tanılama bunu “Algılanmaz” diye yazar.

Ölçüm istemeyen koruma: araç **dururken** direksiyon aynı açıda 3 saniyeden (T) uzun tutulursa servo yarım saniyede ortaya bırakılır. Gaza ya da direksiyona dokununca istenen açı o anda geri gelir. Araç giderken hiç karışmaz, bu yüzden kaçınma manevrası kesilmez. Bedeli: giderken takılan tekeri korumaz. Ortaya dönerken de takılan teker servoyu zorlayabilir.

Elektrik tarafı zaten sınırlı: servo hattı 5,42 V, kilitli akım en çok ≈ 2,35 A, fiş sınırı 2,4 A (`elektrik/guc-karti-sema.md`). Sigorta servoyu değil teli korur.

**Sensör önerisi** (karar senin, elektrik dosyaları değişmedi): servonun artı hattına 20 mΩ şönt ve INA180A1 (20 kat). 2,35 A ≈ 0,94 V verir. Çıkış § 3’te önerilen ikinci ADS1115’in boş A2 kanalına gider. Kural (T): akım 0,3 saniye 1,5 A üstündeyse açı, akım düşene kadar geri çekilir.

Kartın yazılımı bu kanalı okumaya hazırdır (`koruma.servo_akimi`, kapalı). Takılınca akım geçmişi tutulur: [`saglik-gecmisi.md`](saglik-gecmisi.md) § 3. Yukarıdaki geri çekme kuralı yazılmadı.

## 6. Soğuk pil

![Soğuk pil uyarısı, şarj haberi sorusu, sınıra gelen şarj ve saklama uyarısı](assets/img/koruma/pil.jpg)

| Pil sıcaklığı | En çok güç (T) | Sıcaklığın kaynağı |
|---|---|---|
| 15 °C altı | %45 | [Gens ace & Tattu kış yazısı](https://www.genstattu.com/blog/precautions-for-quadcopter-batteries-in-winter): 15 °C altında iç direnç artar, gerilim hızlı düşer |
| 10 °C altı | %30 | [Tattu Plus 1.0 kılavuzu](https://cdn.shopify.com/s/files/1/0836/7770/8622/files/6_Tattu_Plus_1.0_Manual.pdf): çalışma sıcaklığı 10–60 °C |
| 5 °C altı | %15, “Sürmeden önce ısıt” | Aynı kılavuz: 5 °C altında önce ısıt, 20 °C en iyisi |

- Kaynaklar başka marka pillerin. Alınacak Profuse 3S 5400 mAh’in belgesi bulunamadı, bu yüzden sıcaklıklar da **(T)**. Pil gelince satıcının belgesiyle değiştir.
- Güç saniyede 20 puan iner, 10 puan açılır. Kademe ancak 2 °C ısınınca geri çıkar. 10 °C altında gaz da yavaş artar.
- **Donanım kesmesi:** GÜÇ KARTI pili ≈ 7,5 V’ta (7,1–7,8) keser ve araç sürerken kapanır. Gerilim 9,0 V’un altına çökerse, sıcaklık ne olursa olsun, gaz çeyrek saniyede kesilir. 9,9 V’un üstünde yavaşça açılır. Yazılım milisaniyelik bir çökmeye yetişemez: asıl koruma gücü baştan azaltmak ve gazı yavaş açmaktır.
- NTC ölçülmüyorsa sıcaklık uydurulmaz, güç de azalmaz. Ölçüm sürerken kesilirse son sınır kalır. GÜÇ KARTI olmayan ilk araçta pil sıcaklığı ve gerilimi ölçülmez, bu koruma çalışmaz.
- Soğukta şarj burada yok: 0 °C kuralı zaten GÜÇ KARTI’nda ve şarj ekranında.
- Pili oda sıcaklığında ısıt. Isıtıcıya, ateşe ya da sıcak suya koyma.

## 7. Saklama

Araç kapanırken pile bir kez bakılır. Hücre 3,9 V ve üstündeyse “Pil dolu bekliyor”, en zayıf hücre 3,6 V ve altındaysa “Pil boş bekliyor” yazar. Hedef ≈ 3,8 V. Aralık [Gens ace kılavuzundan](https://gensace.de/pages/lipo-battery-guide) (uzun saklama 3,6–3,9 V), hedef Tattu Plus kılavuzundan. Tattu Plus 5 günden uzun beklemede boşaltmayı ister. Burada `ilk-acilis.md`’deki daha sıkı “bir günden uzun” kuralı geçerli.

**Araç kapalıyken pili ölçemez** ve telefona haber gönderemez. Hatırlatma telefonun kendi takvimindedir: “Yarın hatırlat” 24 saat sonrasına bir takvim kaydı verir. O kayıt pilin o günkü hâlini bilmez.

- Pil ölçülmüyorsa ya da şarj fişi takılıysa uyarı çıkmaz.
- Unutulan araç kendini kapatırsa aynı bilgi kapanış ekranında yazar, takvim düğmesi çıkmaz: Pi kapandığı için dosyayı veremez.
- Kapanış anında o sayfa açık değilse uyarı görülmez.

## 8. Şarj bitince haber

Şarj ekranında, şarj sürerken **Bitince haber ver**. Şarj bitince, sınıra gelince ya da hata olunca sayfada uyarı çıkar, telefonun sesi açıksa öter, Android’de titrer. Bir kez haber verir ve kapanır.

> **Sayfa kapalıyken, ekran kilitliyken ya da bağlantı kopukken haber gelmez.** Haber, şarjın başında durmanın yerine geçmez. %55 ve %80 sınırında araç şarj cihazını durduramaz, fişi sen çekersin.

Telefonun kendi bildirimi yalnız `https` ile ve sertifikaya güvenen telefonda denenir. Tarayıcılar [güvenli bağlam ister](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API). İzin yalnız “Haber ver”e basınca sorulur. Olağan `http` adresinde izin hiç sorulmaz, sayfadaki uyarı kalır.

## 9. Sürerken susan sensör

Yalnız benzetimde denendi. Kural gazı hiçbir zaman artırmaz.

- **Gidiş yönündeki bütün mesafe sensörleri susarsa** araç yumuşak durur ve panel nedenini yazar. Gazı bırakıp yeniden basınca Garaj hızında gider. Tek sensör susarsa araç durmaz, yalnız Garaj hızına iner. Baştan kör olan yönde de durma yoktur, çünkü sürücü bunu zaten bilerek kalkar.
- **Gaz varken teker darbesi gelmezse** (hesapla 35 cm yol ve 0,3 saniye) hız sıfır değil “bilinmiyor” sayılır: engel asistanı gazdan kestirilen hızla frenler, araç Garaj hızına iner. Bir saniye sürerse `P-031` yazılır. Darbe gelince kendiliğinden kalkar.
- **Kalan boşluk:** tel, araç tam frene başlayacakken koparsa ilk 0,3 saniyede fren gücü eksik hesaplanır. Gaz kesikken kopan tel, yeniden gaz verilene kadar anlaşılmaz.
- Sıkışıp dönmeyen tekerde de `P-031` çıkar; ikisini araç ayıramaz, çözüm adımları ikisini de sorar.

## 10. Gerçek donanımla kapanacaklar

- Susan sensör: teker sensörünün fişi sürerken çekilir; araç boş alanda, önünde yumuşak engelle denenir.

- Direksiyon: ortaya bırakılan servonun akımı gerçekten düşüyor mu, 3 saniye rahatsız ediyor mu.
- Soğuk pil: `guc-karti-sema.md` bölüm 7, adım 5b ile birlikte. 5 °C’lik pille en düşük gerilimi yaz, güç paylarını ona göre düzelt.
- Saklama ve şarj haberi: gerçek iPhone ve Android’de takvim kaydı, ses ve bildirim.

- Bağlantı eşikleri ve hız tavanları: açık alanda uzaklaşarak.
- Kapanış: Pi’nin ışığı güç kesilmeden önce sönüyor mu; ilk araçta kapalı Pi pilden ne kadar çekiyor.
- Işıklı uyarının gündüz görünmesi.
- Motor ve ESC’nin gerçek ısınması; sensörün kılıfa göre farkı.
- Güncelleme sırasında gerçek elektrik kesintisi (SD kart), systemd ile yeniden açılma, Pi OS’teki OpenSSL sürümü.
- Eski kart yazılımıyla U-035 kilidi.

## 11. Dosyalar ve sınama

`pi/koruma.py` kurallar · `pi/duyu_kaybi.py` sürerken susan sensör · `pi/koruma_pil.py` direksiyon, soğuk pil, saklama · `pi/koruma_web.py` web uçları ve sağlık sınaması · `pi/baslat.py` başlatıcı · `pi/guncelleme.py` paket ve kurulum · `pi/tools/paket.py` paketleme · `pi/static/surus-koruma.js`, `pi/static/surus-haber.js`, `pi/static/bildirim-sw.js`, `pi/static/guncelleme.*` ekranlar.

```bash
cd pi && python3 -m unittest tests.test_koruma tests.test_koruma_pil tests.test_koruma_web tests.test_guncelleme tests.test_duyu_kaybi
```

Rol sistemi (`misafir.py`) takılı değilken sahibin kim olduğu bilinemez. Bu yüzden güncelleme gerçek araçta **kapalıdır**, yalnız `--sim` ile aynı bilgisayardan açılır.
