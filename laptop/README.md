# Masa bilgisayarı: yedek laptop

Masa denemesinde Pi 5’in yerine yedek laptop durur: Lenovo IdeaPad D330 (Celeron N4000, 4 GB bellek, 64 GB disk, Lubuntu 24.04). Pi 5 yalnız aşağıdaki iki iş için çıkarılır. **Araçta Pi 5 vardır; laptop onun yerini almaz.**

**Durum (28 Aralık 2026):** betikler Ubuntu 24.04 kabında denendi. Laptopta ve gerçek kartla denenmedi.

| İş | Laptop | Pi 5 |
|---|---|---|
| Sürüş ekranı, benzetim | ✓ | ✓ |
| ESP32’ye yazılım yükleme | ✓ | – |
| Köprü, CAN, ışık ve kopan kart ölçümleri | ✓ | ✓ |
| Gerçek kartlarla ekrandaki aracı sürme | ✓ | – |
| **Gaz gecikmesi ve “Pi susunca gaz kesilir”** ([8. deneme](../pi/bolge/masa-denemesi.md#8-gaz-komutundan-darbeye-gecikme)) | olmaz | **şart** |
| İşlemci yükü, dört kamera, aracın kendisi | olmaz | **şart** |

Laptopta geçen köprü ve hat ölçümü Pi’de bir kez yinelenir: Pi’nin USB’si ve hızı başkadır.

**USB girişleri:** [üreticinin sayfasına](https://psref.lenovo.com/syspool/Sys/PDF/IdeaPad/ideapad_D330_10IGM/ideapad_D330_10IGM_Spec.html) göre D330’da klavye bölümünde iki USB 2.0, ekran bölümünde bir USB-C var; USB-C şarj için de kullanılır. Yükleme ve ölçümde tek kart takılır, yeter. Gerçek kartlarla sürüş dört kablo ister: adaptörlü bir USB çoğaltıcı gerekir.

## Kurulum

1. Mac’te paketi yap, `zifyr-laptop.tar.gz` masaüstüne çıkar. USB bellekle laptopa taşı.

```bash
bash zifyr/laptop/paket.sh
```

2. Laptopta, paketin olduğu klasörde aç:

```bash
tar xzf zifyr-laptop.tar.gz -C ~
```

3. Kur. Laptopun parolasını sorar, internet ister, en az 4 GB boş yer arar.

```bash
~/zifyr/laptop/kur.sh
```

4. Oturumu kapatıp aç. USB izni ancak o zaman geçerli olur.

## Denetim paneli

Masaüstündeki **Zifyr** simgesi tam ekran bir panel açar. Açılışta bilgisayarı denetler (paketler, USB kartları, kamera, ağ, sıcaklık), sonra dört bölüm gelir:

- **Sürüş:** aracın 3B modeli; tekerlek, direksiyon, ışık ve park sensörleri canlı veriyle hareket eder. Yanında hız, gaz, pil ve son 60 saniyenin hız çizgisi durur.
- **Kartlar:** gövde saydamlaşır, seçilen kartın araçtaki yeri işaretlenir.
- **Ölçüm:** ölçüm komutları ve çıktısı.
- **Sistem:** işlemci, bellek, sıcaklık; oturum açılınca kendiliğinden gelme ayarı.

```bash
~/zifyr/laptop/zifyr.sh masaustu
```

| Tuş | İş |
|---|---|
| **Boşluk** | **STOP**, her ekranda (oyun kolunda B) |
| ↑ ↓, Enter | seç, çalıştır |
| ← → | seçeneği değiştir (alan, kart) |
| Tab ya da 1–4 | bölüm |
| L | iş günlüğünü büyüt |
| D | süren işi durdur; önce araca STOP yollar |
| Q | çık |

- **Buradan sür:** W A S D, oklar ya da oyun kolu. Tuş bırakılınca, pencere arkaya düşünce ya da panel kapanınca gaz kesilir.
- **Oyun kolu:** USB’den tak, panel açıkken bir tuşa bas; altta “Oyun kolu bağlandı” yazar. Sağ tetik gaz, sol tetik geri, sol çubuk direksiyon, B STOP. Yazı gelmezse Firefox’un kol iznine bak: `snap connections firefox | grep joystick`; boşsa `sudo snap connect firefox:joystick`. Gerçek kolla denenmedi.
- STOP yazılımdır, ağdan gider. Ulaşmazsa kırmızı yazar; gerçek kartlarda asıl kesme USB ve besleme kablosudur.
- İlk açılışta tarayıcı kendi karşılama penceresini gösterir ve tuşları tutar: okuyup geç, sonraki açılışlarda çıkmaz.
- Panel tarayıcıda çalışır ama yalnız bu bilgisayardan açılır. Tarayıcı yoksa ya da açılmazsa yazılı panel gelir; onu istersen `zifyr.sh masaustu --metin` (yazı boyu: `ZIFYR_PUNTO=15`).

## Komutlar


**Mac’teki oyunu sür:** bu bilgisayar araç olur. Kolu buraya tak, panelde **Mac’teki oyunu sür**ü başlat, altında çıkan komutu Mac’te `zifyr/oyun` klasöründe çalıştır. Oyunda “Araç bağlandı” yazınca sür; **Telefon bağla** ile telefonu da buraya bağla. Ayrıntı: oyun. İlk gazda araç yürümezse tetiği bırakıp yeniden bas: oyun bağlanınca motor sürücüsü 3 saniye boş gaz bekler, nedeni panelde yazar.

**Garajı yönet:** garaj bu bilgisayarda çalışır, tarayıcı kendisi açılır. Giriş kodu ve Mac’te yazılacak komut panelde görünür. Boşluk tuşu garajın STOP’udur. Laptopta denenmedi.

Kart gelmeden de çalışır: ekrandaki aracı sür. Komut, telefonda açılacak adresi yazar; telefon ve laptop aynı Wi-Fi’da olmalı.

```bash
~/zifyr/laptop/zifyr.sh sur
```

| Komut | İş |
|---|---|
| `zifyr.sh oyun` | bu bilgisayar araç olur, görüntü Mac’teki oyunda |
| `zifyr.sh garaj` | garajın yöneticisi, web ekranı ve yarış; Unity ve araçlar Mac’te (sabah denemesi) |
| `zifyr.sh kartlar` | takılı USB kartlarını gösterir |
| `zifyr.sh yukle zone_m_ilk` | takılı tek karta yazılım yükler; ilk seferde ≈ 1,2 GB iner |
| `zifyr.sh olc kopru` | [masa denemesi](../pi/bolge/masa-denemesi.md) ölçümleri: `kopru`, `izle`, `renk`, `yuk` |
| `zifyr.sh masa --bul` | gerçek kartlarla sürüş |

Motor, ESC, servo ve pil bu düzende **takılmaz**; bütün besleme USB’den gelir. Laptop çalışırken uyumaz ve kapağı kapanınca durmaz; `Ctrl + C` ile durdur.
