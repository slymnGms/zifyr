# Işıkla anlatma ve ışık paketleri

Hepsi telefonda **Işıklar > Daha fazla** sayfasındadır. Hiçbiri gerçek araçta denenmedi; "tahmin" yazan sayılar ölçülünce düzeltilecek.

| Özellik | Ne yapar | Dosya |
|---|---|---|
| Kendi gidiyor ışığı | Geri çıkma, takip, çizgi takibi ve işarete parkta yan çizgi kesik kesik, yavaş nefesle turkuaz yanar | `pi/isik_anlam.py`, `pi/isik_merkez.py` |
| Pil düzeyi | Düğmeyle ya da duran araca parmakla vurunca arka bant pil kadar dolar, 4 sn sonra söner | aynı |
| Renge bağlı olmayan uyarılar | Her uyarının kendi biçimi ya da ritmi var; "Anlamları" sekmesi hepsini anlatır | aynı, `pi/bolge/src/efekt.h` |
| Araç adı | Telefon, davet, misafir ekranı, video ve burun ekranında görünür; gerçek plakaya benzeyen ad reddedilir | `pi/arac_adi.py` |
| Ruh hâli | Engelde durunca şaşkın, pil azalınca yorgun, en iyi turda mutlu; en çok 2 sn, en az 20 sn arayla | `pi/isik_ruh.py` |
| Işık paketleri | Beş hazır paket, en çok 12 kendi paketin; şarj ışığı da pakete girer | `pi/isik_paket.py` |
| Kamp lambası | Sıcak beyaz; biri yaklaşınca 30 sn parlar; pil %10, 20 ya da 30'a inince kapanır | `pi/kamp.py` |
| Müzikli gösteri | Telefondaki parçadan dizi çıkarır, zaman çizgisinde düzenlenir, sesle aynı anda oynar | `pi/isik_gosteri.py`, `pi/static/surus-gosteri.js`, `gosteri-cekirdek.js` |

## Öncelik

Arıza ve dörtlü, sonra fren ve sinyal, sonra "kendi gidiyor", sonra ruh hâli ve pil, en sonda gösteri ve kamp.

* Uyarı geldiği karede alttaki ışık çizilmez; ruh hâli, kamp ve gösteri uyarıda ya da araç yürüyünce biter, kendiliğinden geri gelmez.
* Burnun altındaki uyarı bölgesini paketler renk değiştirerek, gösteri ise hiç kullanamaz.
* Bütün ışıklar akım sınırından sonra çıkar; yeni özellikler bu sınırı değiştirmez.
* Kalkış ışığı (`pi/kalkis.py`) ve nöbet, bu sayfadaki ışıklardan sonra çizilir, yani onların üstündedir.

## Çakma sınırı

Hiçbir yeni ışık bir saniyede üçten çok parlak çakmaz (WCAG 2.3.1). Gösteride sınır iki yerde durur: dizi yüklenirken sık olaylar atılır,
oynarken araç kendi saatiyle yeniden sayar. Testler bunu çizilen karelerde ölçer. Önceden 5 Hz çakan burun uyarısı da 2,5 Hz oldu.

## Gösteri dizisi

`{"sure": ms, "olay": [[başlangıç ms, süre ms, bölge, tür, parlaklık %], ...]}`; bölge 0 ön bant, 1 kaput, 2 yan çizgi, 3 kuyruk, 4 arka bant;
tür `vur`, `sabit`, `akis`, `nefes`. Ses dosyası telefondan çıkmaz ve projeye müzik eklenmedi; "Hazır ritim" kodla üretilir.
Telefon aracın saatini ölçer, parçanın yerini iki saniyede bir bildirir. Telefon 5 sn susarsa gösteri söner. Bluetooth hoparlör gecikmesi
"Işık zamanı" ayarıyla elle kapatılır.

## Araç yapılınca bakılacaklar

1. Parmakla vurma eşiği (`isik_merkez.Dokunma`): tahmin. Kapı çarpması ve rüzgârda yanlış açılmamalı.
2. Kamp süresi: Pi ve kartlar 10 W sayıldı (tahmin). Akım ölçülünce `kamp.SABIT_W` düzeltilecek.
3. Kamp lambasının yaklaşan kişiyi görmesi: park sensörleri yere yakın, bacağı ne kadar gördükleri bilinmiyor.
4. Ses ve ışık farkı: gerçek Wi-Fi'da ve iPhone'da ölçülmedi.
5. Şarj girişi halkasının biçimleri ve gündüz okunurluğu.
