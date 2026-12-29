# Kamera modülü

Dört kamera Pi’ye değil küçük bir Linux modülüne takılır. Modülden Pi’ye tek ağ kablosu (`K_ETH`) gider. Aday: Orange Pi Zero 3.

**Durum (29 Aralık 2026):** iki tarafın yazılımı hazır; bu bilgisayarda iki ayrı süreçle ve dört sahte kamerayla denendi. **Modül alınmadı, gerçek kamera ve gerçek kabloyla denenmedi.** Tutmazsa yedek yol [kamera kartı](elektrik/kamera-karti-sema.md).

| Taraf | Dosya | İşi |
|---|---|---|
| Modül | `pi/kam_yayin.py` | Dört kamerayı MJPEG olarak yayınlar; her karede sıra numarası ve çekildiği an vardır |
| Pi | `pi/ag_kamera.py` | Yayını okur, iki saati eşler, geç gelen kareyi atar |

USB ve CSI kameralar eskisi gibi çalışır. Ağ kameraları yalnız `"camera": "ag"` yazılınca açılır.

## Görüntü bozulursa

- 0,5 saniyeden yaşlı kare kimseye verilmez. Yaş, karenin Pi’ye geldiği andan değil modülde okunduğu andan sayılır.
- Kopan kablo, donan kamera, aynı karenin yinelenmesi ve geciken hat aynı sonucu verir: yeni kare yoktur.
- **Kamera ekranından sürerken** yeni kare 0,5 saniye gelmezse gaz kesilir. Kural değişmedi ([koruma.md](koruma.md)). Araca bakarak sürerken araç durmaz.
- Yayın geri gelince görüntü kendiliğinden açılır.
- **Ölçülemeyen parça:** kameranın kendi içindeki gecikme bu yaşa girmez. Masada saat filme çekilerek ölçülür.

## Hat

Kapalı, iki uçlu ağ: modül `192.168.77.2`, Pi `192.168.77.1`, kapı 8090. Servis yalnız bu adreste dinler ve yalnız Pi’yi kabul eder. Yayında şifre yoktur; güvenlik hattın kapalı olmasına dayanır. Bu yüzden:

- Modülün Wi-Fi ve Bluetooth’u kapatılır.
- Pi’de IP yönlendirme kapalı kalır (`net.ipv4.ip_forward=0`): Zifyr’in Wi-Fi ağından modüle geçilemez.
- İki uçta da ağ geçidi yazılmaz.

## USB hatları

Orange Pi Zero 3’te bir USB-A soketi, 13 uçlu başlıkta **iki** USB 2.0 hattı ve bir USB-C soketi vardır ([CNX Software](https://www.cnx-software.com/2023/07/03/orange-pi-zero-3-allwinner-h618-sbc-ships-with-up-to-4gb-ram/)). Besleme kartındaki `J_KAMB` bu yüzden başlığa geçen bir fiş değil, 11 deliklik bir tel sırasıdır: iki kameranın hattı başlığa, biri USB-A’ya, biri USB-C’ye telle gider. USB-C’nin kamera için ana bilgisayar (host) gibi çalışması ve o sırada beslemenin başlıktan verilmesi denenmedi.

## Kurulum

Modülde (Debian ya da Armbian). Paket kurarken geçici olarak internete bağlanır, sonra Wi-Fi kapatılır:

```bash
sudo apt install ffmpeg v4l-utils python3
```

Ayar dosyası:

```bash
python3 kam_yayin.py --ornek > modul.json
```

`giris` alanlarına `ls /dev/v4l/by-path` çıktısındaki yolları yaz. Yol, kameranın takıldığı yuvayı gösterir; açılış sırası değişse de karışmaz.

Açılışta başlaması için `/etc/systemd/system/kam-yayin.service`:

```ini
[Unit]
Description=Zifyr kamera yayını
After=network-online.target
Wants=network-online.target

[Service]
User=kamera
SupplementaryGroups=video
WorkingDirectory=/opt/zifyr
ExecStart=/usr/bin/python3 /opt/zifyr/kam_yayin.py /opt/zifyr/modul.json
Restart=always
RestartSec=1
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes

[Install]
WantedBy=multi-user.target
```

Bu birim gerçek modülde çalıştırılmadı. Pi’de yerel ayara `"camera": "ag"` yazılır; adresler farklıysa `"ag_kamera": {"adres": "…", "port": 8090, "kendi": "…"}`. `python3 zifyr.py --check` modüle ulaşıldığını ve hangi kameranın eksik olduğunu yazar.

Kamerasız deneme, tek bilgisayarda:

```bash
python3 kam_yayin.py --sahte
```

## Masada denenecekler

Kart ısmarlanmadan önce. Önce hazır USB kablolarıyla, motor bağlı olmadan.

| # | Deneme | Geçer | Geçmezse |
|---|---|---|---|
| 1 | `lsusb -t`: dört kamera dört ayrı hatta mı | her biri ayrı “Bus” | aynı hattaki kameralar birbirini sıkıştırabilir; 2. deneme karar verir |
| 2 | Dördü birden, 10 dakika; `/durum` | dördü de akar, “No space left on device” yok | kare ve hız düşürülür; olmazsa başka modül ya da yedek kart |
| 3 | Kameranın MJPEG karesi olduğu gibi geçiyor mu | işlemci yükü düşük, görüntü bozulmaz | kamera değişir |
| 4 | Uçtan uca gecikme: saat filme çekilir, 20 karenin ortancası ([yöntem](on-cift-kamera.md#gecikme)) | ≤ 100 ms iyi, ≤ 150 ms olur | telefondan bakarak sürme |
| 5 | Kabloyu çek, tak; modülün elektriğini kes, ver | 0,5 saniyede görüntü ve gaz kesilir, sonra kendiliğinden döner | sürüşe geçilmez |
| 6 | Tek kamerayı çek, tak | öbür üçü akar | anahtar ya da besleme düzeltilir |
| 7 | Açılış süresi | ölç ve yaz; sınır yok | |
| 8 | Yonga ısısı, kapalı kutuda dört kamera açık, 30 dakika | ≤ 80 °C (T) | soğutucu büyür |
| 9 | Her kameranın akımı | ≤ 0,5 A | başka kamera |
| 10 | Zifyr’in Wi-Fi ağındaki telefondan `192.168.77.2:8090` | açılmaz | yönlendirme kapatılır |
