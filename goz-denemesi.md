# Göz denemesi: MN-78, bir saatte görüntü

Pi yalnız bakar: görüntü verir, kaydeder, işaret tanır. Aracı kendi kumandasıyla sürersin. Motora komut gitmez, aracın hiçbir kablosuna dokunulmaz.

**Durum (29 Aralık 2026):** parçalar alınmadı. Kurulum bir Linux kabında, sahte kamerayla denendi; **gerçek Pi’de, kamerada ve araçta hiçbir adım denenmedi.** (T) = tahmin.

Bir adım “beklenen” sonucu vermeden sonrakine geçme.

## 1. Hafıza kartı (Mac’te)

Kartın içindekiler silinir; önce içine bak.

1. [Raspberry Pi Imager](https://www.raspberrypi.com/software/)’ı aç. Cihaz: **Raspberry Pi 5**. Sistem: **Raspberry Pi OS Lite (64-bit)**.
2. Ayarlarda şunları yaz:
   - Bilgisayar adı: `zifyr`
   - Kullanıcı: `zifyr`, parolayı sen seç
   - Wi-Fi: evdeki ağın, ülke `TR`
   - SSH: açık, parolayla
3. Kartı yaz, Pi’ye tak.

## 2. Masada, adaptörle: kurulum

1. Pi’yi yalıtkan yere koy (tahta, karton). Soğutucun varsa tak. Kamerayı **mavi** USB girişine tak.
2. Pi’nin adaptörünü tak, 3 dakika bekle.
3. Mac’te, proje klasöründe kopyala:

```bash
rsync -a --exclude tests --exclude __pycache__ --exclude '/veri*/' --exclude 'yetki*.json*' pi/ zifyr@zifyr.local:zifyr/
```

4. Kur. Sonunda aracın Wi-Fi **parolasını** yazar, not al:

```bash
ssh -t zifyr@zifyr.local 'cd zifyr && ./install.sh --goz && sudo reboot'
```

- **Beklenen:** “Hazır” yazar, Pi yeniden başlar.
- **Olmazsa:** `zifyr.local` bulunmuyorsa modemin sayfasından Pi’nin adresini bul, onu yaz. Kurulum yarıda kalırsa aynı komutu yinele.

## 3. Masada, adaptörle: denetim

İki dakika bekle, sonra:

```bash
ssh -t zifyr@zifyr.local 'cd zifyr && python3 goz_denetim.py'
```

- **Beklenen:** son satır **HAZIR**.
- `✗` düzeltilmeli, `!` uyarıdır. Ne yapacağın altında yazar.

**Kamera satırı**

| Yazan | Anlamı |
|---|---|
| MJPEG veriyor | En iyisi |
| MJPEG vermiyor | Yazılım 640×480 sıkıştırılmamış görüntüyle açar. “Görüntü” satırı ✓ ise böyle kullan. Olay videosu daha az kareli olur |
| Kamera bulunamadı | Başka USB girişi dene. `lsusb` listesinde de yoksa kamera ya da kablosu bozuk |
| İkisini de vermiyor | Bu kamera olmaz; iade et |

Kameranın verdiği bütün boyutlar: `v4l2-ctl --list-formats-ext`

**Telefonda aç**

1. Telefon evdeki Wi-Fi’deyken `http://zifyr.local:8080` aç. Açılmazsa denetimin yazdığı sayılı adresi kullan.
2. Kod ister. Ekranda anlatılan kaput düğmesi bu araçta yok; kodu buradan al (3 dakika geçerli):

```bash
ssh zifyr@zifyr.local 'cd zifyr && python3 zifyr.py --eslestir'
```

3. Görüntü geldi mi? Fotoğraf çek, yanındaki yuvarlak düğmeyle son saniyeleri sakla.
4. [Takip işaretini](isaretler/takip-1.pdf) bas ya da başka ekranda aç, kameraya göster: “Takip işareti görünüyor” yazmalı.

## 4. Aracın kendi Wi-Fi’si

Dışarıda modem yok. Pi açıldıktan sonra 45 saniye bilinen ağ bulamazsa **Zifyr** adlı ağı kendisi açar. İnternet gerekmez.

1. Evde dene:

```bash
ssh -t zifyr@zifyr.local 'sudo zifyr-ag ac'
```

   Bağlantı kopar, bu normaldir.
2. Telefonda **Zifyr** ağına bağlan, parolayı yaz. “İnternet yok” derse **bağlı kal**.
3. `http://10.42.0.1:8080` aç. Yeni adres olduğu için telefon bir kez daha kod ister. Mac’i de Zifyr ağına bağla, kodu al:

```bash
ssh zifyr@10.42.0.1 'cd zifyr && python3 zifyr.py --eslestir'
```

4. Evdeki ağa dönmek için Pi’yi yeniden başlat.

Parolayı unutursan Pi’de `sudo zifyr-ag parola`. Parolayı kimseyle paylaşma; giriş kodu ayrıca korur.

## 5. Masada, powerbankle

1. Pi’yi kapat: `sudo poweroff`. Yeşil ışık sönünce adaptörü çek.
2. Powerbankin **USB-A** çıkışını 50 cm kabloyla Pi’ye bağla. Adaptörle powerbank aynı anda takılmaz.
3. On dakikalık denetim. Pi evdeki ağdayken:

```bash
ssh -t zifyr@zifyr.local 'cd zifyr && python3 goz_denetim.py --dakika 10'
```

- **Beklenen:** Güç ✓ (`0x0`), sıcaklık 80 °C’nin altında, Pi hiç yeniden başlamadı.
- Açılışta “güç kaynağı 5 A vermiyor” uyarısı normaldir: USB çıkışları 600 mA ile sınırlanır, tek kamera buna sığar (T).

**Güç sayısı** (`vcgencmd get_throttled`)

| Sayı | Anlamı | Yap |
|---|---|---|
| `0x0` | Sorun yok | Devam |
| `0x50000` | Açılıştan beri en az bir kez gerilim düştü | Araca takma |
| `0x50005` | Şu an düşük | Araca takma |
| `0x80000`, `0xe0000` gibi, içinde 1 ve 5 yok | Sıcaktan yavaşladı | Soğutucu, hava |

Sayı ancak yeniden başlatınca sıfırlanır.

**Powerbank yetmezse, sırayla dene**

1. Başka bir kısa ve kalın USB-A → USB-C kablo. En sık neden kablodur (T).
2. Powerbanki tam doldur.
3. Pi’yi yavaşlat: `/boot/firmware/config.txt` sonuna `arm_freq=1500` yaz, yeniden başlat.
4. Powerbankin Type-C çıkışı: ilanda 5 V 2,4 A yazıyor, USB-A’dan zayıf. Ancak son çare.
5. Bunlar yetmezse dur. 5 V’ta sürekli 3 A ya da üstünü veren başka kaynak gerekir.

Pi’yi aracın pilinden **besleme**.

## 6. Araca yerleştirme

Araç kapalı, pili çıkık.

1. **Yalıt.** Pi’yi plastik ya da karton kutuya koy; altı metale, vidaya, kabloya değmesin. Antistatik (gri ya da siyah) poşete sarma, iletebilir. Kutunun yanlarında ve üstünde hava deliği bırak. Kart açıktayken üstüne metal parça ve su gelmesin.
2. **Powerbank en ağır parça:** en alta, ortaya, iki aksın arasına. Cırt bandı çepeçevre dola; yalnız yapışkana güvenme.
3. **Pi** powerbankin üstüne ya da arkasına. Powerbank ile arasını kapatma: ikisi de ısınır.
4. **Kamera** önde, ileri ve biraz aşağı baksın. Lastik ve kaput görüntüye girmesin. Sallanmasın: titreme işareti okutmaz.
5. **Kabloyu** gövdeye bağla, USB fişine yük binmesin. Tekerlere, aksa ve kardan miline 2 cm’den çok yaklaşmasın.
6. **Denge.** Aracı ortasından iki parmakla kaldır: öne ya da yana yatıyorsa powerbanki kaydır. Eklenen yük ≈ 400 g (T), aracın dörtte biri: yavaş dön, yokuşta yan gitme.
7. Tekerleri elle sonuna kadar çevir, amortisörlere bas: hiçbir şey sürtmesin.

## 7. Araçta deneme

1. Önce Pi’yi aç, iki dakika bekle, telefonda görüntüyü gör. Sonra aracı aç.
2. Kuru, düz, boş yer. Çocuk, hayvan, trafik ve merdiven yok. İlk beş dakika yürüme hızının altında.
3. **Gözün araçta olsun**, telefonda değil: görüntü gecikir. Pi engel görünce aracı durdurmaz. Hareketli engelin yanından geçme.
4. İşareti bir metre öteye koy, yavaşça yaklaş.
5. Bitince aracı kapat, Pi açık kalsın. Mac’i Zifyr ağına bağla, gücü oku, sonra Pi’yi kapat (sayı kapanınca silinir):

```bash
ssh -t zifyr@10.42.0.1 'vcgencmd get_throttled; sudo poweroff'
```

6. Yeşil ışık sönünce powerbanki çek.

**Bil:** 10 dakika boyunca hiçbir telefon ekrana bakmazsa Pi 2 dakika sonra kendini kapatır (unutma koruması). Açmak için gücü çıkarıp tak. Kamera fişi oynarsa görüntü kendiliğinden dönmez: `sudo systemctl restart zifyr`.

## Başarı

| Ne | Ölçü |
|---|---|
| Görüntü | 10 dakika sürüşte telefonda kesilmedi, saniyede en az 18 kare |
| Güç | sürüşün sonunda `0x0`, Pi hiç kapanmadı |
| Sıcaklık | 80 °C’nin altında |
| Kayıt | sakladığın an telefonda açılıyor |
| İşaret | 1 metreden, yavaş giderken okundu |
| Takım | sürüşten sonra hiçbir parça kaymadı, kablo sürtmedi |

Altısı da tamamsa Göz bitti; sıradaki Sürüş adımıdır (ESP32). Biri eksikse yalnız onu düzeltip o bölümü yinele.

Sonra ölç, [`mn-78.json`](pi/araclar/mn-78.json) içine yaz: iki aks arası, boy, en, kameranın yüksekliği. Bugünkü sayılar satıcıdan ya da tahmin.
