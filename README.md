# Zifyr

**Karanlıkta esen 1:8 araç.** Adı “zifir” diye okunur: *zifiri* karanlık + *zephyr* (batı rüzgârı).

![Zifyr, ön üç çeyrek](assets/img/01_on_34-1600.jpg)

1:8 ölçekli, kumandalı, sürücüsüz görünümlü bir araç: 57,6 × 32,5 × 14,5 cm, ≈ 5,7 kg (T). Hazır bir 1:8 GT şasinin üstüne iç iskelet, onun üstüne 21 parça PETG gövde gelir. Gövde, yapay zekâyla ürettiğimiz konsept görsellerden yola çıkılarak Blender’da sıfırdan modellendi.

> **Durum (27 Aralık 2026): tasarım aşamasında, araç henüz yapılmadı.** Kartlar üretilmedi, kart yazılımı gerçek ESP32’de çalıştırılmadı, sürüş özellikleri yalnız benzetimde denendi. Fiyat, ağırlık, hız ve süre tahmindir. 3D model ve montaj çizimleri aynı sürümdür; bazı panellerin takılırken sürtündüğü yerler hâlâ düzeltiliyor. Kablolamada `elektrik/` belgelerini esas al.

**Fragman (72 sn):** [YouTube’da izle](https://www.youtube.com/watch?v=GqKNqWP9q4w). Blender ile çizildi; nasıl üretildiği [`blender/render/`](blender/render/README.md) içinde.

## Nasıl çalışır

| Bölüm | Görevi |
|---|---|
| **Raspberry Pi 5** | Oyun kolu, sürüş asistanı, iki kamera, ışık efektleri, telefondaki panel |
| **Ana kart (ESP32-S3)** | Pi’ye tek USB kablosuyla bağlanır. Direksiyon ve gaz sinyali, GPS, IMU, hız ve pil ölçümü, orta bölgenin ışık ve sensörleri |
| **ZONE_F, ZONE_R** | Ön ve arka bölge kartı: kendi modülünün ışık ve park sensörleri. Ana karta CAN hattıyla bağlı |
| **Güç kartı** | Şaside: ana sigorta, akım ölçümü, motor anahtarı, şarj sırasında motor kilidi |

Gövde ile şasi arasında tek bağlantı vardır: iskelet inerken kendiliğinden oturan **X0** fişi. Işıklar, sensörler ve kameralar panellerde değil, iskelete vidalanan modüllerdedir.

**Başlangıçta takılı:** 12 park sensörü, ön kamera ve park kamerası, GPS, IMU, tekerlek hız sensörü, 288 adreslenebilir LED, IR tabancası ve nişan LED’i, burun paneli, fan, manyetik şarj portu.

**Sonradan eklenebilir, şimdi kapalı:** hareketli yüzgeç, hava freni, burun kalkanı, şarj kapağı servosu, kapak algılayıcıları, sıcaklık/nem sensörü, su sensörü, ses. Anahtarları `pi/araclar/zifyr.json` içindeki `opsiyon` bölümündedir; maliyet ve sıra [`eklentiler.md`](eklentiler.md) dosyasında.

## Belgeler

| Dosya | İçerik |
|---|---|
| [`index.html`](index.html) | Proje sayfası: parça listesi, bağlantı şeması, kurulum, ilk sürüş kontrolü |
| [`3d.html`](3d.html) | 3D model: gövde, iç düzen, parça bilgileri, ışık denemesi ve istenince inen etiketler. Three.js internetten yüklenir |
| [`surus.html`](surus.html) | Tarayıcıda sürüş: telefondaki panel ve test alanı |
| [`misafir.md`](misafir.md) | Telefonu eşleştirme, misafir daveti, yetki matrisi ve güvenlik |
| [`cocuk-ve-ortak-surus.md`](cocuk-ve-ortak-surus.md) | Çocuk modu (hız, süre, PIN) ve yardımcıyla ortak sürüş |
| [`surus-pini.md`](surus-pini.md) | Sürüşten önce PIN: açık kalan telefonla araç yürümez |
| [`montaj.html`](montaj.html) | Adım adım montaj ve söküm; animasyonu `3d.html#montaj` |
| [`mimari-tur3.md`](mimari-tur3.md) | Geçerli mimari: modüller, fişler, montaj sırası, kabul ölçütleri |
| [`elektrik/`](elektrik/) | Fişler, kartlar, güç ve şarj; `denetim.py` bağlantıları denetler |
| [`surus-karakteri.md`](surus-karakteri.md) | Zemin ayarı, eco ve titreşimli kumanda |
| [`basma-tepkisi.md`](basma-tepkisi.md) | Düğmelerin basma tepkisi ve basılı tutma |
| [`kumanda-ve-ekran.md`](kumanda-ve-ekran.md) | Sürücü profilleri, telefondan sürücü tanıma, kol tuşları, güneşte okunan ekran, gecikme |
| [`surus-konforu.md`](surus-konforu.md) | Hız sabitleme, telefonu eğerek direksiyon, otomatik far, performans ölçümü, fotoğraf |
| [`surus-dinamigi.md`](surus-dinamigi.md) | Viraj sınırı, gazı bırakınca yavaşlama, slalom, enerji bütçesi, sürücü dengesi, sarsıntı haritası, metre başına enerji, g çemberi, kayma puanı, kalkış denemesi, kayma kontrolü, kendi karakterin, savrulma düzeltmesi, kite göre davranış |
| [`olcum-kaydi.md`](olcum-kaydi.md) | Bütün sürüşün ölçüm kaydı ve dosya biçimi, zemin tutuşu ölçümü, pil karnesi, titreşimden mekanik uyarı |
| [`park-sensorleri.md`](park-sensorleri.md) | 12 park sensörünün yeri, açısı ve ateşleme düzeni |
| [`konum-ve-hareket.md`](konum-ve-hareket.md) | Devrilme ve çarpma algılama, konum, sürüş sınırı, çevrimdışı harita |
| [`cekimler.md`](cekimler.md) | Az önceki anı saklama, zaman atlama, ışıkla yazı, bahçe günlüğü, altı bakış (yalnız benzetimde) |
| [`isaret-ve-takip.md`](isaret-ve-takip.md) | Basılı işaretler, tur sayacı, “beni takip et” ve çizgi takibi (yalnız benzetimde denendi) |
| [`tur-araclari.md`](tur-araclari.md) | Tur karşılaştırma, bölüm süreleri, kalkış ışığı, işaret avı (yalnız benzetimde denendi) |
| [`isaretle-surus.md`](isaretle-surus.md) | İşarete park, pist levhaları, odada konum, kamera ayarı, çıkış oku, aracın gördüğü (yalnız benzetimde denendi) |
| [`kendi-surus.md`](kendi-surus.md) | Gezinti, rota tekrarı, yer bulup park etme, mesafe koruma ve konvoy, yasak bölgeler, hareketli engel uyarısı, oda taslağı, yanıma gel, sallanarak kurtulma, dar geçit, zemin tanıma, yokuş uyarısı (yalnız benzetimde denendi) |
| [`geri-cikma.md`](geri-cikma.md) | Geldiği yoldan geri çıkma: kullanımı, sınırları, hata tablosu, ilk deneme (yalnız benzetimde denendi) |
| [`sanal-pist.md`](sanal-pist.md) | Kamerada sanal pist: levhaya bağlı kapı, ok ve engel (yalnız benzetimde denendi) |
| [`ev.md`](ev.md) | Home Assistant, dışarıdan nöbet izleme, canlı ikiz, kaydı benzetimde sürdürme, taranan evde sürme, kilit ekranı ve saat (hiçbiri gerçek araçta denenmedi) |
| [`havalandirma.md`](havalandirma.md) | Alt taban, sızdırmazlık ve hava akışı |
| [`kapaklar.md`](kapaklar.md) | Kapaklar ve servis erişimi |
| [`sanal-garaj.md`](sanal-garaj.md) | Stüdyo: parça seçeneklerinin hız, dönüş, ısı, süre karşılaştırması; kaplama deseni ve 1:1 kesim şablonu; ikizde fotoğraf kipi |
| [`kaplama.md`](kaplama.md) | Zifyr kapak ve kaplamaları: 60 A sigorta kapağı, pil ceketi, söküm kolu, çıkartmalar |
| [`fiziki-ekler.md`](fiziki-ekler.md) | Acil durdurma, tampon, stand, çanta, pil beşiği, römork, kızak, paçalık, tutamak, kamera camı, ikinci lastik, yedek parça kutusu |
| [`alisveris-listesi.md`](alisveris-listesi.md) | Sipariş sepetleri, stok, satıcıya sorulacaklar, gümrük |
| [`eksik-donanim.md`](eksik-donanim.md) | Eksik ya da önerilen parçalar: gerekçe, yer, bağlantı, fiyat ve görseller |
| [`beyin.md`](beyin.md) | Yeni faz: aynı beyin hazır araçlarda, seçmeli paketler |
| [`ilk-gun.md`](ilk-gun.md) | Gerçek parçayla ilk günler: ne ölçülür, geçme sınırı, kalırsa ne yapılır, kayıt tablosu |
| [`ilk-deneme.md`](ilk-deneme.md) | Hazır modüllerle ilk araç: parça, sıra, güvenlik |
| [`ilk-acilis.md`](ilk-acilis.md) | Yazılımı kurma, ilk açılış, ölçümler ve zorunlu sınamalar |
| [`bakim.md`](bakim.md) | Açılış kontrolü, kilometre, bakım işleri ve bakım modu |
| [`dusme-algilama.md`](dusme-algilama.md) | Merdiven ve masa kenarında durma: sensör, hesap, gereken donanım değişikliği |
| [`nobet-modu.md`](nobet-modu.md) | Park hâlinde dokunulunca fotoğraf: eşikler, tüketim, kayıt sınırı |
| [`engelden-gecme.md`](engelden-gecme.md) | Sürerken engelin yanından geçme: hız sınırı, nerede çalışmaz, benzetim sonuçları |
| [`dikiz-ayna.md`](dikiz-ayna.md) | Gömülü dikiz ayna, sol ve sağ yan aynalar, dönüşte büyüme, yaklaşanı haber verme |
| [`on-cift-kamera.md`](on-cift-kamera.md) | Önde çift kamera (FPV) incelemesi, bütün kameraların ortak bütçesi |
| [`fpv.md`](fpv.md) | FPV: aracın gözünden sürüş için ne gerekir, hangi sırayla |
| [`nesne-tanima.md`](nesne-tanima.md) | Ön kamerada kişi, hayvan, araç, bisiklet, top; canlı görünce hız tavanı; ölçülen doğruluk |
| [`kamera-temizligi.md`](kamera-temizligi.md) | Kirli kamera uyarısı ve arıza kodundan çözüme geçiş |
| [`goz-denemesi.md`](goz-denemesi.md) | Yazılımın ilk gerçek denemesi: hazır MN-78 araçta yalnız kamera, adım adım |
| [`kara-kutu.md`](kara-kutu.md) | Sürüş kaydı ve pil süresi uyarısı: ne saklanır, nereye yazılır, ayarlar |
| [`kayit-tekrar.md`](kayit-tekrar.md) | Kaydı 3D araçla izleme, hız ve g’li video, sürüş özeti, bilgisayara aktarma |
| [`fiyatlar.md`](fiyatlar.md) | Fiyat tahminleri ve kaynakları |
| [`sesli-uyarilar.md`](sesli-uyarilar.md) | Sesli uyarılar, yarış mühendisi, Siri ve kestirmeler, belgede arama, ağda bulma, ilk sürüş hatırlatması |
| [`arac-sesi.md`](arac-sesi.md) | Aracın kendi sesi: motor, korna, nöbet alarmı, araçtan konuşma; müziği dinleyen ışık |
| [`teshis.md`](teshis.md) | Araç sağlığı: yuvarlanma, park sensörü sınaması, hafıza kartı, güvenlik günlüğü, kurulum denetimi |
| [`tani.md`](tani.md) | Zifyr Tanı: ölçümleri 3B aracın üstünde gösteren tablet ekranı, kayıt ve karşılaştırma, araçsız web sürümü, iPad uygulaması |
| [`saglik-gecmisi.md`](saglik-gecmisi.md) | Sağlık geçmişi: soğutma, servo ve lastik eğilimi, pil etiketi, parça fotoğrafı, arıza raporu, kayıtlara soru sorma, viraj koçu |
| [`karakter-ve-defter.md`](karakter-ve-defter.md) | Viraj farı, karşılama ve uğurlama ışığı, gösterge görünümleri, çarpma sonrası kontrol, hayat defteri |
| [`operasyon.md`](operasyon.md) | Operasyon görevleri, ikinci telefonla mürettebat ve yalnız sensörlerle sonar görüşü |
| [`erisim.md`](erisim.md) | Yavaş tepki desteği, anahtarla ve baş hareketiyle sürüş, sesli komut, hazır rutinler |
| [`egitim.md`](egitim.md) | Blok kodlama, komut kartları, sürüş dersleri, arıza oyunu, sınıf modu, ROS 2 köprüsü |
| [`koruma.md`](koruma.md) | Zayıf bağlantı, unutulan araç, motor sıcaklığı, imzalı güncelleme, direksiyon, soğuk pil, saklama ve şarj haberi |
| [`kapisma.md`](kapisma.md) | İki araçlı oyunlar, yol kutuları (hedef, kapı, trafik ışığı) ve cepteki kablosuz STOP |
| [`pi/can_protokol.md`](pi/can_protokol.md) | Kartlar arası protokol, USB köprüsü, arıza kodları |
| [`blender/v3/README.md`](blender/v3/README.md) | Blender modeli ve üretim betikleri |
| [`aksesuarlar.md`](aksesuarlar.md) | Takoz, işaret ayakları ve kapı, tamir sehpası, vida tepsisi, kit askısı, telefon tutucu, taşıma kapakları |
| [`kablo-demeti.md`](kablo-demeti.md) | Eski kablo düzeni, yalnız kayıt |

`parts.js` parça listesidir; `index.html` ve `3d.html` ikisi de onu okur. `montaj.html` ve `assets/montaj.json` elle düzenlenmez, `tools/montaj_kilavuz.py` üretir.

## Bilgisayarda deneme

Araç gerekmez. Klasörü yerel bir sunucudan aç:

```bash
python3 -m http.server 3140
```

3D sayfa: `http://localhost:3140/3d.html`. Belirli bir yeri açmak için adresin sonuna `#govde`, `#ic`, `#montaj`, `#montaj-adim-N`, `#sokum-adim-N` ya da `#parca-<id>` ekle. Sürüş: `http://localhost:3140/surus.html`.

Araçtaki yazılımı donanımsız çalıştırmak için:

```bash
pip install aiohttp pyserial
```

```bash
python3 pi/zifyr.py --sim --no-camera
```

Panel `http://localhost:8080` adresinde açılır ve eşleştirme kodu ister; kod komutun günlüğünde yazar. Girişsiz denemek için komuta `--yetkisiz` ekle. Önünde sanal bir duvar vardır; gaz verince asistan yavaşlar, frenler ve durur.

## Araca kurulum

```bash
scp -r pi/ zifyr.local:~/zifyr
```

```bash
ssh zifyr.local 'cd ~/zifyr && ./install.sh --kart && sudo reboot'
```

Üç kartın yazılımı `pi/bolge/` klasöründedir (PlatformIO; `zone_f`, `zone_m`, `zone_r`). Pili bağlamadan önce [`ilk-acilis.md`](ilk-acilis.md) dosyasını oku; tekerler havadaki sınamalar geçmeden araç yere inmez.

Aşağıdaki komutlardan önce `sudo systemctl stop zifyr` çalıştır:

| Komut | Ne yapar |
|---|---|
| `python3 zifyr.py --check` | Ana kart, üç bölge, hücre gerilimleri, 12 park sensörü ve ışıkları sınar |
| `python3 zifyr.py --center-servo` | Servo kolunu takarken direksiyonu ortada tutar |
| `python3 zifyr.py --calibrate-esc` | ESC’ye nötr, tam ileri ve tam geriyi öğretir. Tekerlekler havada olmalı |

## Kontroller

| | Oyun kolu | Klavye |
|---|---|---|
| Gaz / geri | RT / LT | W / S |
| Direksiyon | sol çubuk | A / D |
| Turbo | RB, basılı tut | Shift, basılı tut |
| Mod | D-pad ↑ ↓ | 1 / 2 / 3 |
| Sürüş karakteri | D-pad ← → | 4 / 5 / 6 / 7 |
| Far | A | L |
| STOP (motor kilidi) | B | Boşluk |
| Hız sabitle | LB | K |
| Asistan | Y | Y |
| Kamera | X | C |
| Park | Select / Share | P |
| Başlat / durdur | Start / Options | Enter |
| Son saniyeleri sakla | – | R |

Kolun tuşları değiştirilebilir, tablo varsayılanı gösterir: [`kumanda-ve-ekran.md`](kumanda-ve-ekran.md).

Telefonda aynı işler ekrandaki çubuk ve düğmelerle yapılır. İleri güç Sakin modda (Hız 1) %15, Normal’de (Hız 2) %30, Spor’da (Hız 3) %55; geri vites hepsinde en çok %45. Sürüş karakteri (Normal, Eco, Kaygan, Halı) bu sınırların içinde tepkiyi ve asistanın fren mesafesini zemine göre ayarlar: [`surus-karakteri.md`](surus-karakteri.md).

## Sürüş asistanı

Asistan, direksiyon açısından aracın gideceği yolu hesaplar. Engel bu yolun üstündeyse tepki verir; yandaki kaldırım fren yaptırmaz.

1. **Yavaşla:** gaz tavanı, kalan mesafede yumuşakça durulabilecek hıza iner.
2. **Fren:** hız hâlâ fazlaysa fren kademeli artar.
3. **Dur:** engele 25 cm kala o yönde gaz kapanır, ters yön serbest kalır.

Park sensörleri 1,5 m görür. Bu yüzden asistan açıkken hız ≈ 13 km/sa ile sınırlıdır. Frenin gerçek gücünü kendi aracında ölçüp `assist.esc_brake_mps2` değerine yaz.

## Güvenlik

> **Lityum pil tehlikelidir.** Tasarım donanımda denenmedi. Yanlış bağlantı pili ve ESC’yi yakar, yangın çıkarabilir. Akım sınırlı kaynakla başla, şarjın başından ayrılma, ne yaptığını bilmiyorsan pili bağlama.

- Komut 0,5 sn gelmezse ya da kol koparsa araç durur. Pi ya da USB susarsa ana kart gazı 0,3 sn’de nötre alır, 0,6 sn’de sürüş çıkışını kapatır.
- Şarj fişi takılıyken motor gücü donanımdan kesiktir. Aracı kapatıp şarj et, başından ayrılma.
- Hücre 3,3 V’a inince güç Hız 1’e sınırlanır.
- Kapakların açık olduğu algılanmaz. Sürmeden önce hepsinin kapalı olduğuna bak.

## Işıklar

288 LED’in her biri ayrı yönetilir. Panelde **Işıklar** ekranından hazır mod, bölge başına renk ve efekt ya da tek tek piksel seçilir. Stop, geri vites, sinyal ve uyarı ışıkları bu ayarları geçer; yalnız ana anahtar hepsini kapatır. Seçimler `pi/leds_user.json` dosyasında saklanır. Pi susarsa kartlar 0,6 sn sonra güvenli desene geçer.

## Sorun giderme

- **`--check` ana kartı bulmuyor:** `leds.transport` `"can"` mi, `K_USB` veri kablosu mu (Pi şeridinin seri hattı hazır olana kadar veri bu kablodan gider), bak. Port otomatik bulunmazsa `can.bridge_port` değerine yaz.
- **Bir bölge görünmüyor:** ön için X1, arka için X2 fişine bak.
- **Gaz ya da direksiyon ters:** `pi/araclar/zifyr.json` içinde `esc_invert` ya da `steer_invert` değerini `true` yap.
- **Araç düz gitmiyor:** `steer_center_us` değerini 10’ar µs değiştir.
- **Kamera görüntüsü yok:** `v4l2-ctl --list-devices`. Birden çok kamera varsa `usb_device` değerini yaz.
- **Pi yeniden başlıyor:** `vcgencmd get_throttled` 0x0 değilse besleme yetersiz; Pi şeridinin çıkışını ve `K_BEYIN`’i ölç (eski kurulumda 5,2 V modülünü ve kablosunu).
- **Tarayıcı oyun kolunu görmüyor:** kol telefona bağlıysa sayfa `https` olmalı: `./install.sh --https`.

## Lisans ve katkı

Kod [MIT](LICENSE), model ve belgeler [CC BY-SA 4.0](LICENSE-TASARIM.md). Nasıl yardım edebileceğin [`CONTRIBUTING.md`](CONTRIBUTING.md) dosyasında.

Zifyr bağımsız bir hobi projesidir; hiçbir marka, film ya da oyunla bağlantısı yoktur.
