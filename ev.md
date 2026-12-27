# Ev, kilit ekranı, saat ve canlı ikiz

Aracı evdeki öbür şeylerle ve telefonun dışındaki ekranlarla buluşturan sekiz özellik. Hiçbiri gerçek araçta denenmedi.

## Home Assistant bağlantısı

Araç; pil yüzdesini, şarjı, nöbeti ve yeni nöbet olayı sayısını senin MQTT sunucuna yazar. Home Assistant aracı kendiliğinden bulur.

1. Home Assistant’ta MQTT eklentisini kur, araç için ayrı bir kullanıcı aç.
2. Panelde Misafir → Ev ve dışarıdan izleme → Home Assistant’ı aç, adresi ve kullanıcıyı yaz, “Durumu gönder”i aç, kaydet.

- Kapalı gelir. Yalnız ev ağındaki sunucuya bağlanır.
- Araç hiçbir konuya abone olmaz: Home Assistant’tan sürüş, kilit ya da STOP komutu alınmaz.
- Araç susarsa değerler 3 dakika sonra “kullanılamıyor” olur, eski değer canlı görünmez.
- Parola araçta yalnız sunucunun okuyabildiği `ev-bagi.json` dosyasında durur; ekrana, günlüğe ve arıza raporuna yazılmaz. “Bağlantıyı ve parolayı sil” ikisini de siler, araç bağlıysa Home Assistant’tan da kalkar.
- Algılayıcı adları Türkçedir.

Kod: `pi/ev_bagi.py`.

## Dışarıdan nöbet izleme

Evden uzaktayken nöbet olaylarını, fotoğraflarını ve pili görürsün. Araç **senin** WireGuard sunucuna bağlanır; arada başka bir hizmet yoktur.

1. Araçta bir kez: `./install.sh --disari`
2. Panelde Ev ve dışarıdan izleme → Dışarıdan nöbet izleme: sunucunun açık anahtarı ve adresi, aracın ve telefonun tüneldeki adresleri. Onay kutusunu işaretle, tüneli kur.
3. Ekranda çıkan aracın açık anahtarını kendi sunucuna ekle.
4. Erişim kodunu oluştur, not al, sonra izlemeyi aç. Dışarıda telefonda tüneli açıp `http://ARACIN-TÜNEL-ADRESİ:8181` adresine git.

- Kapalı gelir; onay olmadan kurulmaz. Tünel adresleri ev ağından ayrı bir aralıkta olmalı.
- **Sürüş dışarıdan yapılamaz.** İzleme ayrı bir sunucudur ve sürüş ucu yoktur. Asıl sunucu, tünelden gelen her isteği (sayfa, STOP, sürüş, dosya) en dış katta reddeder. Çekirdekteki kural da tünelden yalnız 8181 kapısını açık bırakır.
- Kameralar “kapat” düğmesiyle kapatıldıysa fotoğraf dışarı da gitmez. Canlı görüntü hiç yoktur.
- Tünelin gizli anahtarı `/etc/zifyr/tunel.key` içindedir, yalnız yönetici okur. Çalınan araçtan silmek için dışarıdaki sayfada “Araç çalındıysa → Anahtarı sil”. Araç çevrimdışıysa bu çalışmaz: anahtarı kendi sunucundan kaldır, o her durumda yeter.

Kod: `pi/disari.py`, `pi/tunel.py`.

## Canlı ikiz

Araç giderken bilgisayardaki ikizi aynı anda kımıldar; hız ya da dönüş modelden sürekli ayrışırsa söyler (“Beklenenden yavaş”, “Yana çekiyor”…).

Panelde Pit ekranı → İzleyici davet et → Bağlantıyı paylaş, sonra bilgisayarda:

    python3 simulasyon/canli_ikiz.py "BAĞLANTI"          # --unity: Unity dünyasında da
    python3 simulasyon/canli_ikiz.py --ornek             # araç olmadan dene

- Uyarı yalnız bilgidir. Bilgisayar araca izleyici olarak bağlanır, hiçbir komut yollayamaz.
- Fark 3 saniyeye yakın sürerse yazılır. Model `ayarla.py` ile gerçek araca ayarlanmadıysa fark modelden de gelebilir; ekran bunu yazar.
- İz teker hızı ve jiroskoptan çıkar, zamanla kayar.

## Kaydı benzetimde sürdürme

Kara kutu kaydındaki kazayı birkaç saniye öncesinden yeniden sürer: asistan açık olsaydı, sen fren yapsaydın yine çarpar mıydı?

    python3 simulasyon/surdur.py 000012-carpma.zkk
    python3 simulasyon/calistir.py --ev simulasyon/surdur-sonuc/000012-carpma/alan.json     # aynı yeri kendin sür

- Sonuç **tahmindir**, kanıt değildir; sayfa bunu yazar. Her soru 40 kez, tutunma, fren ve engel yeri biraz değiştirilerek denenir.
- Benzetim kayıttaki sürüşü tekrarlayamıyorsa sonuç vermez, “tahmin yapılamıyor” der.
- Mesafe sensörlerinin görmediği engeli benzetimdeki asistan da görmez.
- Çalışması için kayıtta teker hızı ve hareket sensörü ölçümü olmalı.

## Evini tarayıp sürme

LiDAR’lı iPhone’da Ev ve telefon → Evini tara ile oda taranır, plan AirDrop’la bilgisayara alınır, simülasyonda kendi odanda sürersin.

    python3 simulasyon/ev_alani.py al salon.json
    python3 simulasyon/calistir.py --ev salon            # --unity de olur
    python3 simulasyon/ev_alani.py sil salon

- **Ev planı kişisel veridir.** `simulasyon/evler/` içinde yalnız senin okuyabileceğin dosyada durur, git’e girmez, ağa çıkmaz.
- Dosyada yalnız duvar, kapı, açıklık ve eşya kutuları vardır; görüntü ve konum yoktur.
- Masa ve sandalyenin altı taramada görünmez: dört ayak olarak konur, ayakların yeri tahmindir.

## Kilit ekranı, saat ve aracın içi

Uygulamada karşılama sayfasındaki **Ev ve telefon** satırından açılır.

- **Kilit ekranı ve Dynamic Island:** şarj, nöbet ya da kalan sürüş süresi. Son güncelleme saati hep yazar; bilgi 2 dakika yenilenmezse “Eski bilgi” der. Uygulama kapalıyken kendiliğinden yenilenmez (arada bir sunucu yok): kilit ekranındaki Yenile’ye bas.
- **Saat:** pil, kilit, nöbet ve büyük STOP. Saatin STOP’u telefon üzerinden gider ve gecikebilir; telefondaki ve kumandadaki STOP’un yerine geçmez, saatte de yazar.
- **Aracın içini görme:** telefonu gerçek araca tutunca sensör alanı, arızalı parça ve akım yolu üstüne çizilir. Önce iki tampona dokunup hizalarsın; iki nokta arası araç boyundan 3 cm’den çok şaşarsa, araç kımıldarsa ya da telefon yerini yitirirse çizim kalkar. Yüksek akım ve pil bölümünde çizime güvenip kablo sökme.

## Ne denendi

| | Durum |
|---|---|
| Home Assistant, dışarıdan izleme | Bu bilgisayarda sahte sunucu ve sahte tünelle sınandı. Gerçek Home Assistant, gerçek WireGuard ve Raspberry Pi’de denenmedi |
| Canlı ikiz, kaydı sürdürme | Yalnız benzetimde ve uydurma kayıtla |
| Ev planını alana çevirme | Uydurma planlarla; gerçek tarama yok |
| Kilit ekranı, saat, aracın içi, oda tarama | Yazıldı, mantığı sınandı; telefonda ve saatte hiç denenmedi |
