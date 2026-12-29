# Kendi giden sürüş ve algı

Gezinti, rota tekrarı, yer bulup park etme, mesafe koruma ve konvoy, yasak bölgeler, hareketli engel uyarısı ve oda taslağı. Sürüş yardımcıları: yanıma gel, sallanarak kurtulma, dar geçit, zemin tanıma, yokuş uyarısı.
**Yalnız benzetimde denendi. Gerçek araçta hiç çalışmadı.** Aşağıdaki sayılar benzetimden gelir, araçta ölçülmedi.

Ekran: kamera görünümü → işaret düğmesi → **Kendi sürüş**. iPhone’da aynı görünümdeki kıvrık ok; orada gezinti, rota, park, yanıma gel ve sallanarak kurtulma var, kalanı web panelinde. Dört gezinti iPhone’da da seçilir: ad ve cümle araçtan gelir, seçim araçta saklanır, giderken değişir. Basılı tutma aynıdır. Simülatörde ve benzetimdeki araçla denendi, **gerçek telefonda ve gerçek araçta denenmedi**.

iPhone’da gezinti sürüş ekranından da başlar: **Kendi gitsin** düğmesini basılı tut. Kurallar aynıdır. O sırada gaz ve direksiyon kolu soluklaşıp aracın yaptığını gösterir, yol çizgisi düz yolda da görünür; kola dokununca sürüş sana geçer. Araçsız denemede de çalışır, ama oradaki sürüş aracınkinin sadesidir.

| Özellik | Kod | Aracı yürütür mü? | Oda işareti ister mi? |
|---|---|---|---|
| Gezinti | [`pi/gezinti.py`](pi/gezinti.py) | Evet, düğme basılıyken | Hayır |
| [Engelin yanından geçme](engelden-gecme.md) | [`pi/kacis.py`](pi/kacis.py) | Hayır; sen gaza basarken direksiyonu çevirir, gazı yalnız kısar | Hayır |
| Rota tekrarı | [`pi/rota.py`](pi/rota.py) | Evet, düğme basılıyken | Evet |
| Yer bul, park et; yön çevir | [`pi/yer_park.py`](pi/yer_park.py) | Evet, düğme basılıyken | Hayır |
| Garaj modu | [`pi/garaj_yanas.py`](pi/garaj_yanas.py) | Evet, tek komutla; garajın izni kesilince durur | Yalnız yarış alanı yolunda |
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

Garaj modu ilk iki maddenin dışındadır: basılı tutulmaz, onun kalp atışı garajın iznidir.

- Düğme basılı kaldıkça gider. Bırakınca, ekran kapanınca ya da bağlantı 0,4 sn susunca durur; yeniden gitmesi için yeniden basman gerekir.
- Basınca yarım saniye bekler. Direksiyona ya da gaza dokunursan sürüş sana geçer.
- STOP, sürüş kilidi, otomatik fren, düşme sensörü ve hız sınırı kipin üstündedir. Otomatik fren kapalıysa ya da bir park sensörü ölçmüyorsa açılmaz.
- Düşme sensörü takılı değilse her açılışta önce “Yakında kenar yok” onayı ister. **Merdiven ya da masa varsa onaylama.**

## Gezinti

Önü 1,3 m’den yakınsa açık tarafa döner. Sıkışınca durur, **arkası boşsa kısa bir geri çıkar** ve başka yöne döner.
Sensörlerin gördüğü yüzeyleri son 4 metrelik yol boyunca aklında tutar; döneceği yanı ve anı ona göre seçer. Hız ve durma yalnız o anki sensörlere bakar.

### Dört gezinti

| Ad | `bicim` | Ne yapar | En çok |
|---|---|---|---|
| Kaşif (ilk seçili) | `kasif` | Gitmediği yere öncelik verir, odanın her yanına uğramaya çalışır | 1,3 km/sa |
| Sakin | `sakin` | En yavaş gezer; erken ve yumuşak döner | 0,8 km/sa |
| Devriye | `devriye` | Duvarı bir yanına alıp odanın çevresini dolaşır ve turları sayar | 1,3 km/sa |
| Oyuncu | `oyuncu` | Açık yerde kıvrılarak gider, ışıkları oynatır; ötekilerden hızlı değildir | 1,3 km/sa |

Aralarında yalnız yön, yavaşlık ve ışık değişir. Hız sınırı, otomatik fren, kenar koruması ve STOP dördünde de aynıdır.
Devriyede tur, aracın kendi çevresinde döndüğü açıdan sayılır: odaya göre ölçülmez, yaklaşıktır. Seçim araçta saklanır, sürerken de değişir.

### Geri çıkma

- En çok 80 cm, yürüyüşten yavaş (≈ 0,8 km/sa), dönüşten önce tam durarak. 1,2 m ilerleyemeden altı kez denerse vazgeçer ve söyler: “Aracı elle açık yöne çevir”.
- Dar yerde tek geri çıkış yetmez. Araç durur, sensörlerin son 4 metrede gördüğünden küçük bir harita kurar, birkaç ileri-geri hamleyi baştan hesaplar ([`pi/dar_yol.py`](pi/dar_yol.py)) ve sırayla yapar. Harita yalnız yolu seçer; durduran yine o anki sensörler ve otomatik frendir.
- Koşul: arka park sensörleri, **arka düşme sensörü** ve jiroskop ölçüyor olmalı. Biri yoksa eskisi gibi durur, nedenini söyler, geri çıkmayı sen yaparsın.
- Geri çıkarken zemin biterse, arkada engel çıkarsa ya da düğmeyi bırakırsan durur.

### Ölçüm

Benzetim, oda başına 16 rastgele başlangıç, 60 sn. “Tamam”: süre bitene dek gezdi. Tekrar: `/usr/bin/python3 -B tools/gezinti_olc.py`.

| Oda | Kaşif | Sakin | Devriye | Oyuncu |
|---|---|---|---|---|
| Boş, 5 × 4 m | 16 | 16 | 16 | 16 |
| Boş, 4 × 3,2 m | 16 | 16 | 16 | 16 |
| 5 × 4 m, ortasında 50 cm’lik direk | 16 | 16 | 16 | 16 |
| 90 cm’lik L geçit (eskiden 0) | **14** | **14** | **14** | **14** |
| … bunlardan 60 sn içinde köşeyi dönen | 11 | 9 | 11 | 11 |

Hiçbir yere değmedi: boş odalarda duvara en az 12 cm, direkli odada direğe ya da duvara en az 8 cm (eskiden 12 cm), L geçitte en az 10 cm kaldı. En yüksek hız 1,3 km/sa. Direkli odada ortalama yol 18 m (Sakin 13 m).

Arka düşme sensörü takılı değilken geri çıkmaz; Kaşif sırayla 4, 2, 6 ve 2 başlangıçta süreyi tamamladı, kalanında durup nedenini söyledi (en az pay 5 cm, L geçitte).

Ölçüm 27 Aralık’ta, dar yer hamleleri eklendikten sonra alındı; L geçit satırları 28 Aralık’ta yenilendi.

**90 cm’lik L geçit.** Önceden hiçbiri dönemiyordu ve burada “durma payıyla yer kalmıyor” yazıyordu; hesap bunu doğrulamadı. Önde ve arkada 25 cm’lik durma payı korunarak dönüş var; eksik olan hamleleri baştan hesaplamaktı. Pay, fren ve hız değişmedi.

- Duvarları tam bilen aramada, yanda 8 cm payla: 75 cm ve üstü geçitte yön değiştirmeden dönülebilir, 70 cm’de altı yön değişimi gerekir, yanda 10 cm istenirse 70 cm’de yol yoktur. 55 cm’de hiç yoktur. Araç duvarları tam bilmez, 90 cm’den dar geçit araçla ölçülmedi.
- Kapalı uçta çapraz duran araç da artık kalkar: hamleler düğmeye basınca, araç dururken aranır. 16 başlangıcın hepsi kalktı, 2’si yolda durup “Aracı elle açık yöne çevir” dedi.
- Hamleleri ararken araç birkaç saniye durur. Hesabın Raspberry Pi’deki süresi ölçülmedi.
İnce sandalye ayağını, kumaşı ve yerdeki kabloyu ultrasonik sensör göremeyebilir.

### İletiler

`/ws` üstünden, tarayıcı ve iPhone için aynı:

- Seç: `{"type":"asistan","is":"gezintiBicim","bicim":"sakin"}` → `asistanYanit`.
- Sür: `gezintiBas` (`onay`: kenar onayı), sonra saniyede 10 kez `tut`, bırakınca `birak`.
- Telemetri `asistan.gezinti`: `bicim`, `geri` (geri çıkıyor), `geriNeden` (neden geri çıkamaz ya da `null`), `yol` (m), `tur` (yalnız Devriye), `durum`, `neden`, `engel`. `bicimler` = `[[anahtar, ad, cümle], …]` yalnız `{"is":"izle","ne":"gezinti"}` tazeyken gelir; adları ve cümleleri buradan yaz.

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
