# Sahip girişi ve misafir daveti

> **Durum (23 Aralık 2026): benzetimde geçti, araçta denenmedi.** Araç henüz yapılmadı. Düğme, teşhis ekranı, gerçek fren ve telefonların Wi-Fi davranışı araçta sınanacak.

Kontrol yetkisi her zaman araçta doğrulanır. Telefon yalnız ister, araç karar verir. İnternet ve hesap gerekmez.

| Giriş | Davet | Misafir sürüşü | Sahibin sayfası |
|---|---|---|---|
| ![Eşleştirme kodu ekranı](assets/img/misafir/1_esles.jpg) | ![Kare kodlu davet](assets/img/misafir/2_davet.jpg) | ![Misafirin sürüş ekranı](assets/img/misafir/3_surus.jpg) | ![Kontrol geri alındı](assets/img/misafir/4_sahip.jpg) |

## Kullanım

**Telefonu eşleştir.** Burun kaputunun altındaki düğmeye 2 saniye bas: araç kilitlenir. 2 saniye daha bas: teşhis ekranında 6 haneli kod çıkar. Kodu telefona yaz. Kod 3 dakika geçerlidir ve bir kez kullanılır. Ön bölge kartı yoksa servis çalışırken:

```bash
ssh zifyr.local 'cd ~/zifyr && python3 zifyr.py --eslestir'
```

**Misafir davet et.** Araç ekranının sağ üstündeki kişi simgesine dokun; hız, süre ve kamera iznini seç. Misafirin telefonu önce aracın Wi-Fi ağına bağlanır, sonra kare kodu okutur. Davet 10 dakika içinde ve bir kez kullanılır. Süre, misafir “Sürüş ekranını aç”a basınca başlar.

**Geri al.** Sahibin STOP’u motoru keser ve kontrolü de geri alır. “Kontrolü geri al” kilitlemeden durdurur. “Sürüşü geri ver” deyince misafir önce gazı bırakmalıdır; basılı kalmış gaz aracı yürütmez. Aynı anda tek misafir olur.

**Yarışta izin.** Zifyr Yarış’ta aracını isteyen kişiye “İzin ver” dersen o kişi eşleşmeden, davet kodu olmadan misafir olur. Hızı seçtiğin mod ve yarışın hız sınırı belirler, kamerayı görür. Giriş; kişi aracı bırakınca, araç etkinlikten ayrılınca, sen “Sürüş iznini bitir” deyince ya da yarış sunucusu 10 dakika susunca kapanır. Aşağıdaki misafir sütunu onun için de geçerlidir.

**Telefon kaybolursa** Misafir sayfasında “Eşleşmiş telefonlar”dan çıkar. Bağlantısı hemen kapanır.

## Yetki matrisi

Tabloda olmayan her uç ve mesaj misafire ve girişsize kapalıdır. Kural `pi/yetki.py`, bağlantı `pi/misafir.py` içindedir.

| | Sahip | Misafir | Girişsiz |
|---|---|---|---|
| STOP (websocket ya da `POST /api/dur`) | ✓ | ✓ | ✓ |
| Sürüş | ✓ | kendi sınırıyla, sırası varsa | – |
| Turbo | ✓ | – | – |
| START (kilidi kaldır) | ✓ | yalnız kendi STOP’unu | – |
| Kamera (`/stream.mjpg`) | ✓ | sahip izin verdiyse | – |
| Hız, pil, engel uyarısı | ✓ | ✓ | – |
| Konum, sürüş izi, sensör ve kart ayrıntısı | ✓ | – | – |
| Mod, asistan, ışık, park, servis, şarj, arıza kodları | ✓ | – | – |
| Başlat / Kapat (güç) | ✓ | – | – |
| Davet, misafir çıkarma, telefon listesi | ✓ | – | – |
| İleride eklenecek uç ya da mesaj | ✓ | – | – |
| Eşleştirme kodu ve davet kullanma, oturumu kapatma | ✓ | ✓ | ✓ |

**Yardımcı** yalnız yavaşlatır, durdurur ve direksiyonu az düzeltir; hızı ve kimin sürdüğünü görür. Öbür her şey ona kapalıdır. **Çocuğa verilen telefon**, sahibin olsa bile çocuk modu bitene kadar misafir sütunundadır. Ayrıntı: [`cocuk-ve-ortak-surus.md`](cocuk-ve-ortak-surus.md).

**Bilgisayardaki Python programı** da misafirdir: araçtaki kodla girer, hep en düşük hızla sürer, park sensörlerini tek tek okur ve ışığı geçici olarak boyar. Kamera, konum ve ayarlar ona kapalıdır. Ayrıntı: [`program/README.md`](program/README.md).

Araçla Bluetooth’tan eşleşmiş oyun kolu ve araçtaki düğme sahip sayılır. Kol kıpırdadığı an misafirin sürüşü biter.

## Sürüş kuralları

- **Tek sürücü:** direksiyon bir bağlantıya verilir. Başkası ancak 1 saniye boşta kalınca ve araç durunca alır; sahip isterse hemen geri alır.
- **Hız sınırı:** misafirin tavanı mod sınırıyla birlikte uygulanır, küçük olan geçer. Geri viteste ve park modunda da geçerlidir. Asistan ve öbür sınırlar değişmedi.
- **Yumuşak duruş:** süre bitince, bağlantı kapanınca, 0,5 saniye komut gelmeyince ya da kontrol geri alınınca gaz kesilir, direksiyon olduğu yerde tutulur, ileri giderken hafif fren (%25) uygulanır. Geri giderken yalnız gaz kesilir. Asistan daha sert fren isterse o geçer.
- **STOP** yalnız motoru durdurur, aracı kapatmaz. Kimin bastığı tutulur; iki kişi aynı anda bassa da kilit açılmaz.

## Tehditler ve önlemler

| Tehdit | Önlem | Kalan risk |
|---|---|---|
| Eşleştirme kodunu denemek | Kod yalnız düğmeyle açılır; bütün adresler toplamı 5 yanlışta kapanır | Her açılışta en çok 5 / 1.000.000. Ağdaki biri hakları bitirip seni yeniden düğmeye bastırabilir |
| Daveti tahmin etmek | 192 bit rastgele anahtar, adres başına dakikada 10 deneme | Yok denecek kadar az |
| Davet bağlantısının sızması | Tek kullanım, 10 dakika, düşük yetki. Anahtar adresin `#` bölümünde: günlüğe düşmez, mesajlaşma önizlemesi daveti harcamaz | Misafirden önce açan biri ağa da bağlıysa sürer; sayfada görünür, tek dokunuşla çıkarılır |
| Oturum çerezinin çalınması | 256 bit, `HttpOnly`, `SameSite=Lax`; https’te `Secure` ve `__Host-`. Diskte yalnız SHA-256 özeti, dosya izni 0600 | **http’de aynı Wi-Fi’yi dinleyebilen biri sahibin çerezini alabilir** |
| Başka bir sitenin araca komut göndermesi | POST ve websocket’te `Origin` denetimi | STOP, `Origin` göndermeyen istemciden de kabul edilir (bilerek) |
| İstemciyi değiştirip sınırı aşmak | Sınır, süre, izin ve sürücü sırası her mesajda araçta denetlenir | – |
| Mesaj ya da görüntü seli | Misafire 1 KB mesaj, saniyede 60 mesaj, 3 bağlantı, 2 kamera akışı; STOP sınırdan muaf | Wi-Fi’nin kendisi boğulabilir; o zaman 0,5 saniyede durma kuralı çalışır |
| Ağdaki birinin sürekli STOP’a basması | Bilinçli tercih: durdurmak herkese açık, yürütmek değil | Sürüşü bozabilir. Ağ parolasını değiştir |
| Misafirin burun kaputunu açıp kendini eşleştirmesi | “Yeni telefon eşleşti” bildirimi ve telefon listesi | Araca dokunabilen kişi sahip olabilir |

## http ve https

Varsayılan kurulum http’dir ve şifresizdir. Korumayı aracın Wi-Fi parolası sağlar; WPA3 varsa onu seç, parolayı yalnız güvendiklerinle paylaş. `./install.sh --https` trafiği şifreler, ama sertifika araçta üretildiği için telefon ilk açılışta uyarı gösterir. Misafirin uyarıyı geçmesi gerekir ve geçerken sahte bir aracı ayırt edemez.

| | http | https |
|---|---|---|
| Dokunarak sürüş, STOP, aracın kamerasını izleme | ✓ | ✓ |
| Telefona bağlı oyun kolu, ekranı açık tutma, paylaş menüsü | tarayıcı izin vermez | ✓ |
| Telefonun **kendi** kamerasını sayfada kullanma | tarayıcı izin vermez | ✓ (şu an kullanılmıyor) |

Kare kodu telefonun kamera uygulaması okur; bunun için https gerekmez. Davet bağlantısı, sahibin o an açtığı adresle üretilir. Misafirin telefonu `zifyr.local` adını bulamazsa sayfayı aracın IP adresiyle açıp yeni davet üret.

## Kayıt ve saat

`pi/yetki.json` araç kimliğini ve sahip telefonlarının özetini tutar; depoya girmez. Dosya bozulursa kapı açılmaz, düğmeyle yeniden eşleşilir. Araçta internet olmadığı için süreler duvar saatiyle değil, açılıştan beri geçen süreyle ölçülür. Araç yeniden başlayınca misafir ve davet düşer, sahip oturumları kalır.

## İleride: ortak merkezde yarış (yapılmadı)

Her aracın kalıcı bir kimliği (`zfr-…`) var ve her oturum bir araca, bir role ve kendi sınırlarına (hız tavanı, süre, kamera) bağlı. Çerez adı da araç kimliğini taşır; bir merkez birden çok aracı aynı adresten sunarsa oturumlar karışmaz. Bir yarış merkezi, araca yeni bir rol olarak eklenir: `yetki.py` içindeki izin tablosuna örneğin “bütün araçları durdur, tavanı düşür, turu başlat” yazılır, sürüş hakkı yine sürücünün oturumunda kalır. Son karar araçta kalmalıdır: merkez susarsa araç kendi kuralıyla durur, merkez hiçbir aracın sahibinin sınırını yükseltemez. Merkezin araca kendini nasıl tanıtacağı (büyük olasılıkla karşılıklı TLS) o gün seçilecek.

## Deneme

```bash
python3 pi/zifyr.py --sim --no-camera
```

Kod günlükte yazar. Sahibi `localhost`, misafiri `127.0.0.1` adresinden aç: çerezler ayrı kalır. Ekran geliştirirken girişi atlamak için `--sim` yanına `--yetkisiz` ekle; yalnız bu bilgisayardan açılır ve gerçek araçta çalışmaz.

```bash
cd pi && python3 -m unittest tests.test_yetki tests.test_misafir_web
```

`test_misafir_web` için `aiohttp` gerekir, yoksa atlanır.
