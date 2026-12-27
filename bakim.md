# Açılış kontrolü ve bakım modu

Araç daha yapılmadı. Buradaki her şey yalnız benzetimde ve testlerde geçti; gerçek kartlarla denenmesi gerekenler en alttadır.

## Açılış kontrolü

START’tan önce ve her START’ta kendiliğinden bakar, birkaç saniye sürer. Hiçbir çıkışı oynatmaz: motor dönmez, direksiyon kıpırdamaz.

- Her şey yolundaysa START ekranında tek sözcük vardır: “Hazır”. Ek dokunuş istemez.
- Sorun varsa tek satırda ne olduğu ve ne yapılacağı yazar: “Arka kart: yanıt vermiyor. X2 fişine bak”. Dokununca Tanılama açılır.
- Tam liste Bakım ekranının Sınama sekmesindedir.

| Sonuç | Anlamı |
|---|---|
| Tamam | Ölçüldü, iyi |
| Uyarı | Sorun var ama sürüşü engellemez |
| Sürüş kilitli | Var olan kilitlerden biri devrede (kart, CAN, şarj fişi, park sensörü, bakım modu) |
| Ölçülmez | Bunu ölçen sensör yok ya da kapalı. İyi sayılmaz: direksiyonun gerçek konumu, kapaklar |

Kontrol yeni bir sürüş kilidi eklemez.

## Kilometre ve kullanım

Toplam yol, yolculuk, sürüş süresi, açılış sayısı ve pil çevrimi (çekilen mAh / pil kapasitesi) saklanır.

- **Teker sensörü yoksa km sayılmaz**, “Ölçülmüyor” yazar. Gaz varken darbe gelmiyorsa da böyledir. Sensörsüz sürülen süre ayrıca tutulur ve toplamın yanında “en az” diye belirtilir.
- **Elektrik kesilirse** en çok son bir dakikalık sayım kaybolur. Kayıt iki dosyaya sırayla yazılır; biri yarım kalırsa öbürü okunur. Bozuk dosya silinmez, `.bozuk` adıyla kalır.
- **SD kart:** sürerken dakikada en çok bir kez, durunca bir kez yazılır.
- **Tarih:** Pi’nin saat pili yoktur. Bakım ekranı açılınca saat telefondan alınır; bilinmiyorsa kayda tarih yazılmaz.

Kayıtlar `pi/veri/` klasöründedir (benzetimde `pi/veri-benzetim/`), depoya girmez. Yeni kurulumda bu klasörü silme.

## Bakım işleri

| İş | Aralık (başlangıç önerisi) |
|---|---|
| Teker somunları | 5 km ya da 30 gün |
| Dişli boşluğu | 20 km ya da 4 saat |
| Filtre yıkama | 5 saat ya da 60 gün |
| Pil iç direnci | 10 çevrim ya da 90 gün |
| Vida sıkma | 15 km ya da 3 saat |
| Fren | 10 km ya da 60 gün |

Aralıklar ölçüme dayanmaz. `pi/config.json` içindeki `bakim` bölümünden ya da Bakım ekranından değişir. Hangisi önce dolarsa o geçerlidir; %80’i dolunca Tanılama’nın en üstünde bir satır çıkar.

“Yapıldı” deyince tarih ve km geçmişe yazılır. Geri alınan kayıt silinmez, “geri alındı” diye işaretlenir. Geçmiş CSV olarak iner.

## Bakım modu

Tanılama → Arızalar → Bakım. Araç dururken açılır. Açıkken gaz çıkışı hep nötrdür; sürüş ekranında ve araç ekranında yazar. Çıkınca bütün sürüş kilitleri aynen geri gelir ve tetik bir kez bırakılmadan gaz verilmez.

| Ayar | Sınır |
|---|---|
| Direksiyon ortası | 1400–1600 µs |
| Sol ve sağ uç | 150 µs ile `steer_range_us` arası; yalnız daraltılabilir |
| Teker çevresi | config değerinin ±%10’u |
| Park sensörü düzeltmesi | −5 ile +2 cm; engeli olduğundan uzak gösterme payı bilerek küçük |
| Eğim sıfırı | ±10°, yalnız gösterge |
| Bakım aralıkları | Her birim için kendi sınırı |

Her değişiklik önce fark olarak gösterilir, onayla uygulanır ve geri alınabilir. Yedek dosyası da aynı sınırlardan geçer. Hız sınırları, asistan ve sürüş kilitleri bu ekranda yoktur; yedek dosyasıyla da değişmez. Fabrika ayarı km’yi ve geçmişi silmez.

Sınama: direksiyon küçük açıyla, ışıklar bölge bölge, takılı eklenti servoları tek tek. Motor hiçbir sınamada dönmez. Teker çevresi, park düzeltmesi ve ışık sınaması bölge kartlarını ister (`leds.transport: "can"`; benzetimde teker çevresi hep açıktır).

## Kim girebilir

Yalnız sahip. Tek soru `pi/bakim_web.py` içindeki `sahip_mi()` işlevidir; misafir girişi (`app["kapi"]`) kuruluysa rolü ona sorar. Kurulu değilse ekran araçta **kapalıdır**, yalnız `--sim` ile ve bu bilgisayardan açılır. Burada ayrı parola yoktur.

```bash
python3 pi/zifyr.py --sim --no-camera --no-gamepad
```

Ekran: `http://localhost:8080/bakim`

Testler (`pi/` içinde):

```bash
python3 -m unittest tests.test_bakim
```

## Yalnız gerçek araçla kapanacaklar

- Direksiyonun ortası ve uçları; rot kolunun zorlanmadan durması.
- Teker çevresi ve hall sensörünün darbe sayısı: ölçülü 10 m’de km doğru mu.
- Park sensörü düzeltmesi: 50 cm’ye konan düz kutuyla.
- Eğim sensörünün gürültüsü; bir saniyelik ölçüm yetiyor mu.
- Işık ve servo sınamasının kartlardaki görünüşü.
- Fiş çekme denemesi: sürerken pil sökülünce SD karttaki kayıt okunuyor mu.
- INA226 ile pil çevrimi ve bütün bakım aralıkları.
- Kart ekranı hâlâ “SERVİS MODU” yazabilir: kart yazılımına (`pi/bolge/`) dokunulmadı.
