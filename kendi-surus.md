# Kendi giden sürüş ve algı

Gezinti, rota tekrarı, yer bulup park etme, mesafe koruma ve konvoy, yasak bölgeler, hareketli engel uyarısı ve oda taslağı. Sürüş yardımcıları: yanıma gel, sallanarak kurtulma, dar geçit, zemin tanıma, yokuş uyarısı.
**Yalnız benzetimde denendi. Gerçek araçta hiç çalışmadı.** Aşağıdaki sayılar benzetimden gelir, araçta ölçülmedi.

Ekran: kamera görünümü → işaret düğmesi → **Kendi sürüş**. iPhone’da aynı görünümdeki kıvrık ok; orada gezinti, rota, park, yanıma gel ve sallanarak kurtulma var, kalanı web panelinde.

| Özellik | Kod | Aracı yürütür mü? | Oda işareti ister mi? |
|---|---|---|---|
| Gezinti | [`pi/gezinti.py`](pi/gezinti.py) | Evet, düğme basılıyken | Hayır |
| [Engelin yanından geçme](engelden-gecme.md) | [`pi/kacis.py`](pi/kacis.py) | Hayır; sen gaza basarken direksiyonu çevirir, gazı yalnız kısar | Hayır |
| Rota tekrarı | [`pi/rota.py`](pi/rota.py) | Evet, düğme basılıyken | Evet |
| Yer bul, park et; yön çevir | [`pi/yer_park.py`](pi/yer_park.py) | Evet, düğme basılıyken | Hayır |
| Mesafe koruma | [`pi/mesafe_koru.py`](pi/mesafe_koru.py) | Hız sabitlemenin gazını azaltır, direksiyon sende | Hayır |
| Konvoy | [`pi/konvoy.py`](pi/konvoy.py) | Hayır, yalnız yavaşlatır | Hayır |
| Yasak bölge, sanal duvar | [`pi/yasak.py`](pi/yasak.py) | Hayır, yalnız gazı kısar | Evet |
| Hareketli engel uyarısı | [`pi/hareketli.py`](pi/hareketli.py) | Hayır | Hayır |
| Oda taslağı | [`pi/oda_izi.py`](pi/oda_izi.py) | Hayır | Hayır, varsa daha düzgün çizer |
| Yanıma gel | [`pi/gel.py`](pi/gel.py) | Evet, düğme basılıyken | Hayır, işaret telefonun ekranında |
| Sallanarak kurtulma | [`pi/sallan.py`](pi/sallan.py) | Evet, düğme basılıyken | Hayır |
| Buradan sığar mıyım | [`pi/gecit.py`](pi/gecit.py) | Hayır | Hayır |
| Zemini tanıma | [`pi/zemin_tani.py`](pi/zemin_tani.py) | Hayır, sürüş karakteri önerir | Hayır |
| Yokuşta bırakma uyarısı | [`pi/yokus_birak.py`](pi/yokus_birak.py) | Hayır | Hayır |

Ortak kurallar [`pi/kip_ortak.py`](pi/kip_ortak.py), hepsini araca [`pi/asistan.py`](pi/asistan.py) bağlar, ekran [`pi/static/surus-asistan.js`](pi/static/surus-asistan.js) ve [`pi/static/surus-yardimci.js`](pi/static/surus-yardimci.js). Testler [`pi/tests/test_asistan.py`](pi/tests/test_asistan.py) ve [`pi/tests/test_surus2.py`](pi/tests/test_surus2.py). Kenarda durma: [`dusme-algilama.md`](dusme-algilama.md).

## Yürüyen kiplerin ortak kuralı

- Düğme basılı kaldıkça gider. Bırakınca, ekran kapanınca ya da bağlantı 0,4 sn susunca durur; yeniden gitmesi için yeniden basman gerekir.
- Basınca yarım saniye bekler. Direksiyona ya da gaza dokunursan sürüş sana geçer.
- STOP, sürüş kilidi, otomatik fren, düşme sensörü ve hız sınırı kipin üstündedir. Otomatik fren kapalıysa ya da bir park sensörü ölçmüyorsa açılmaz.
- Düşme sensörü takılı değilse her açılışta önce “Yakında kenar yok” onayı ister. **Merdiven ya da masa varsa onaylama.**

## Gezinti

En çok 1,3 km/sa. Önü 1,3 m’den yakınsa açık tarafa döner, sıkışınca durur ve söyler. Geri çıkmaz, geri çıkmayı sen yaparsın.
Sensörlerin gördüğü yüzeyleri son 4 metrelik yol boyunca aklında tutar; döneceği yanı ve anı ona göre seçer. Hız ve durma yalnız o anki sensörlere bakar.
Benzetimde 64 rastgele başlangıç, 60 sn:

| Oda | Süre bitene dek gezdi | Ortalama yol |
|---|---|---|
| Boş, 5 × 4 m | 27 / 32 | 17,6 m |
| Boş, 4 × 3,2 m | 13 / 16 | 17,0 m |
| 5 × 4 m, ortasında 50 cm’lik direk | 5 / 16 (hafızasız 3 / 16) | 9,4 m (hafızasız 5,2 m) |

Yarım kalan 19’un 9’u köşeye çok yakın başladı: geri çıkmadan, 74 cm dönüş yarıçapıyla çıkış yolu yok. Kalanı sensörlerin eğik yüzeyi geç görmesinden. Duvara 21 cm’den çok yaklaşmadı.
İnce sandalye ayağını, kumaşı ve yerdeki kabloyu ultrasonik sensör göremeyebilir.

## Rota tekrarı

1. Odayı öğret ([`isaretle-surus.md`](isaretle-surus.md)) ve aracın yerini bulmasını bekle.
2. **Rotayı öğretmeye başla**, yolu yavaşça ve hep ileri sür, **Bitir ve kaydet**. En çok 60 m.
3. Aracı rotanın başına koy, **Basılı tut, sürsün**.

En çok 1,4 km/sa. Yoldan 35 cm saparsa, yerini kaybederse ya da yolda yasak bölge varsa durur. Benzetimde yoldan en çok ≈ 9 cm saptı, bitişte ≈ 9 cm şaştı. Tek rota saklanır.

## Yer bul, park et

Aracı iki engelin yanından **25 cm açıkta, yavaşça ve düz** geçir; yan sensör boşluğu ölçer. Sonra **Paralel** ya da **Dik** seç, basılı tut. En çok 1 km/sa. Yol baştan hesaplanır: otomatik frenin keseceği bir yolsa hiç başlamaz, nedenini söyler.

| Benzetimde | En az yer |
|---|---|
| Paralel park | ≈ 1,5 m boşluk (1,4 m reddedildi) |
| Dik park | ≈ 0,95 m boşluk |
| Yön çevir | 2,2 m genişlik, 4 hareket. 1,5–1,8 m’de ≈ 105° dönüp “Dönüş bitmedi” der |

Aracın dönüş yarıçapı ≈ 74 cm olduğu için daha dar yere sığmaz.

## Mesafe koruma ve konvoy

Sürücü desteğidir, kendi giden kip değildir: hız sabitleme gibi parmak istemez, **direksiyon sendedir**. En çok 5 km/sa hızda açılır, çünkü sensör 1,5 m görür. Araya 60 cm artı yarım saniyelik yol bırakır; frene basmaz, gazı azaltır. Öndeki 2 sn durursa kendini kapatır. Otomatik fren devreye girerse sabitleme de kapanır.

**Konvoy** iki Zifyr içindir. Birinde kod oluştur, ötekine yaz; öndekinde **Önde**, arkadakinde **Arkada** seç. Öndeki hızını ve frenini aynı Wi-Fi’de duyurur (UDP 40417, imzalı). Gelen ileti yalnız yavaşlatabilir. İleti kesilirse araç sensörle sürer. Araç her açıldığında konvoy kapalı gelir.

| Benzetimde, 0,6 m/sn | En küçük ara |
|---|---|
| Takip ederken | 0,96 m |
| Öndeki durunca, yalnız sensör | 0,51 m |
| Öndeki durunca, konvoyla | 0,73 m |

## Yasak bölgeler

Oda haritasında alanın iki köşesine ya da duvarın iki ucuna dokun; istersen aracı köşeye sürüp **Aracın burnunu işaretle**. En çok 12 çizim. Burun alana girince gaz Hız 1 sınırına iner, ekran uyarır. İçerideyken yer kaybolursa hız düşük kalır.

**Güvenlik duvarı değildir.** Araç durmaz, yerini bilmiyorsa hiçbir şey yapmaz. Merdiven için düşme sensörünün yerine geçmez. Bölge çizili olduğu sürece işaret tanıma çalışır ve Pi’yi biraz daha yorar.

## Hareketli engel uyarısı

- **Araç dururken:** önden, yandan ya da arkadan geçeni söyler.
- **Araç yavaşken** (2,9 km/sa altı): yalnız arkadan yaklaşanı söyler. Yanından geçilen bir kutunun köşesi yürüyen birinden ayırt edilemediği için yanlar susar.
- Hızlıyken ve dönerken susar.

Benzetimde dur-kalk 60 denemede ve kutu yanından geçilen 24 denemede yanlış uyarı çıkmadı, arkadan yaklaşan 12 cismin 12’si söylendi. Gerçek sensör gürültüsüyle bu sayılar değişir.

## Oda taslağı

**Çizmeye başla**, duvarların yanından yavaşça sür. 1 m’den yakın yankılar 5 cm’lik karelere işlenir. Yankı koninin neresinden geldiğini söylemediği için çizgiler kalın ve eğri olur; ölçü almak için uygun değildir.

Ev planı kişisel veridir: yalnız araçta durur, yalnız sayfa açıkken ekrana gider, **Taslağı sil** ile iki kopyası da silinir.

Taslaktan odaya sığan pist çizdirmek için: Pist mimarı.

## Yanıma gel

Telefonu yerden 10–40 cm yükseklikte, ekranı araca dönük tut. Ekranda işaret açılır; düğmeyi basılı tuttukça araç en çok 1,3 km/sa ile gelir ve burnu **bir metre kala** durur.

- İşareti 0,5 sn göremezse, arada bir şey 50 cm’den yakınsa ya da düğmeyi bırakırsan durur. Geri gitmez, kendiliğinden yeniden başlamaz.
- Benzetimde ekrandaki 5,5 cm’lik işaret (No 3) ≈ 1,4–1,8 m’den okundu, yani araç zaten yakınken işe yarar. Telefon 50 cm’den yüksekteyse kamera görmez.
- Ekrandaki işaretin boyu telefona göre ≈ %10 şaşar, durma mesafesi de o kadar. Üç denemede bir metreden en çok 12 cm saptı.

## Sallanarak kurtulma

Takılan araca kısa ileri geri hamleler verir. En çok **6 hamle**, hamle en çok 1,2 sn, teker hiç dönmüyorsa ≈ 0,5 sn, akım en çok 25 A, gaz Hız 1 sınırında. Araç başladığı yerden 20 cm uzaklaşınca “Kurtuldu” der ve durur. Kurtulamazsa motor 20 sn dinlenir.

- Önde ve arkada 55 cm boş yer yoksa, bir yanda zemin bitiyorsa ya da bir sensör ölçmüyorsa **başlamaz**.
- Takılı teker ile kopmuş teker sensörü aynı görünür. Kip bu yüzden gövdenin hareketini de ivmeölçerden izler: teker duruyor görünürken gövde yürürse durur.
- Benzetimde tek yöne gazla çıkılamayan iki çukurdan 3 hamlede çıktı, daha derin birinden çıkamadı ve bunu söyledi. Çukurun fiziği tahmindir.

## Buradan sığar mıyım

Araç dururken görüntüde boşluğun iki kenarının **yere değdiği** yere dokun. Araç kendi genişliğiyle (42,6 cm) karşılaştırır: “Sığar” iki yanda 2’şer cm kalıyorsa, “Sığmaz” en iyi hesapla bile darsa. Arası “Emin değilim”.

- En iyi uzaklık ≈ 60 cm. 40 cm’den yakında kenarlar görüntüden çıkar.
- Benzetimde kamera, dokunuş ve sensör hatasıyla 2630 denemede yanlış “Sığar” ya da “Sığmaz” çıkmadı. 46 cm’lik boşlukta hep “Emin değilim” dedi.
- Yalnız genişliğe bakar, **yüksekliğe bakmaz**. Görüntüdeki çizgiler aracın yerdeki genişliğidir.

## Zemini tanıma

Titreşimden halı, parke ve asfaltı ayırır ve uygun sürüş karakterini önerir: halı → Halı, parke → Kaygan, asfalt → Normal. **Karakteri kendisi değiştirmez.**

- 1,8–10,8 km/sa arasında, düz giderken ölçer; karar ≈ 6–8 sn sürer.
- Baştaki izler tahmindir. **Zemini öğret** ile kendi zeminini 12 sn kadar sürerek öğret; iz araçta kalır.
- Islak ya da tozlu zemini anlayamaz. Bu yüzden Kaygan seçiliyken daha hızlı bir karakter önermez, Halı’dan Normal’e geçişi de yalnız iki zemini öğrettiysen önerir.
- Benzetimdeki titreşimi de biz yazdık: testin geçmesi gerçek zeminde tutacağını göstermez.

## Yokuşta bırakma uyarısı

3,5° ve daha dik eğimde 1 sn durunca kayma tehlikesini ve yönünü söyler. Teker gazsız dönmeye başlarsa “Araç yokuşta kayıyor” der ve 4,5 sn’de bir yineler. **Aracı tutmaz: park freni yok, tekere takoz koy.** Araç elle itilirken de “kayıyor” der. Uyarı araç açıkken ve telefon bağlıyken görünür.

## Araç gelince, sırayla

1. Tekerler havadayken: düğmeyi bırakınca, telefonu kilitleyince ve STOP’ta teker duruyor mu?
2. Jiroskop ve teker sayacı: 3 m düz ve bir tam daire sür, ekrandaki yer ne kadar şaşıyor?
3. Hareketli engel: boş odada dur, 5 dakikada kaç yanlış uyarı çıkıyor?
4. Gezinti: kenarsız, boş odada, elin STOP’ta. Yumuşak eşyayı görüyor mu?
5. Yasak bölge, sonra rota: önce 2 m düz yol.
6. Park: iki karton kutuyla, 2 m boşlukla başla. En düşük gazda motor dönüyor mu? Dönmüyorsa park hızı artırılmalı.
7. Mesafe koruma: önde elle çekilen bir kutuyla. Konvoy ikinci araç ister.
8. Yanıma gel: telefon yerde dayalı, önünde 2 m boşluk. Araç bir metrede duruyor mu? İşareti elinle kapat, duruyor mu?
9. Buradan sığar mıyım: iki kutuyla 38, 46 ve 55 cm’lik üç boşluk. Önce kamerayı işaretle ayarla.
10. Yokuş uyarısı: 5° eğimli tahtada, araç elinde. Kaç derecede kendiliğinden yürüyor?
11. Zemin: halı, parke ve asfaltı öğret, sonra karışık sür.
12. Sallanarak kurtulma en son: katlanmış halıda, elin STOP’ta. Motor ve ESC ne kadar ısınıyor?
