# Python kumandası

> **Durum (25 Aralık 2026): benzetimde geçti, araçta denenmedi.**

Bilgisayarındaki kısa bir Python programı aracı sürer, sensörlerini okur, ışığını boyar. Kurulum yok: tek dosya, [`zifyr.py`](zifyr.py), Python 3.9+. Aynı program benzetimde ve araçta değişmeden çalışır.

## Başla

1. Benzetimi aç (`zifyr/simulasyon` içinde, `aiohttp` ister). Günlükte 6 haneli kod çıkar:

```bash
python3 calistir.py --alan engel --port 8104
```

2. Kodu bir kez gir (`zifyr/program` içinde). Araçta kod burun kaputunun altındaki düğmeyle açılır ([misafir.md](../misafir.md)):

```bash
python3 zifyr.py esles localhost:8104 123456
```

3. Çalıştır:

```bash
python3 ornekler/ilk_surus.py
```

Kendi programın:

```python
from zifyr import Arac

with Arac() as arac:
    while arac.on is None or arac.on > 0.60:   # önü 60 cm'den açıkken
        arac.sur(0.4)                          # gaz 0…1, direksiyon −1 sol … 1 sağ
    arac.dur()
```

## Komutlar

| Yaz | Olur |
|---|---|
| `arac.sur(gaz, direksiyon)` | bir adım (≈ 0,05 sn) sürer; döngü içinde çağır |
| `arac.sur(gaz, direksiyon, sure=2)` | 2 saniye sürer, gazı bırakır |
| `arac.dur()` / `arac.bekle(sn)` | durana dek / o kadar saniye bekler |
| `arac.stop()` / `arac.basla()` | STOP / yalnız kendi verdiğin STOP’u kaldırır |
| `arac.isik(on="#30ff60", arka=("#ff0000", "nefes"))` | bölgeyi boyar; `None` aracın kendi ışığına bırakır |
| `arac.hiz`, `yol`, `yon`, `egim`, `on`, `arka`, `pil` | son ölçüm; ölçülemiyorsa `None` |
| `arac.sensor("F2")`, `arac.sensor_durumu("F2")` | tek park sensörü (12 tane) |
| `arac.neden()` | araç neden gitmiyor |

Gaz kesilince araç hemen durmaz: 0,5 m/sn’den ≈ 25 cm daha kayar.

`on` içindeki `None` “1,5 m içinde görünen yok” demektir. Sensör bozuksa da `None` gelir; ayırmak için `sensor_durumu`.

## ROS 2 köprüsü

> **Durum (26 Aralık 2026): sahte düğümlerle sınandı, gerçek ROS 2 ile hiç çalıştırılmadı.**

[`ros_kopru.py`](ros_kopru.py) bilgisayarda çalışır ve araca bu kütüphaneyle, aynı giriş ve sınırlarla bağlanır. ROS 2’yi (rclpy) kendin kurarsın.

```bash
python3 ros_kopru.py
```

| Konu | Tür | |
|---|---|---|
| `cmd_vel` (alır) | `geometry_msgs/Twist` | `linear.x` m/sn, `angular.z` rad/sn. Hız tavanı ≈ 1,2 m/sn; araç yerinde dönemez |
| `stop`, `basla` (alır) | `std_msgs/Empty` | STOP; `basla` yalnız köprünün verdiği STOP’u kaldırır |
| `odom`, `/tf` | `nav_msgs/Odometry` | teker ve jiroskoptan yer kestirimi, zamanla kayar |
| `menzil/f1` … | `sensor_msgs/Range` | park sensörleri; `inf` boş, `-inf` çok yakın, `nan` bilinmiyor |
| `battery` | `sensor_msgs/BatteryState` | yalnız yüzde |
| `camera/image_raw/compressed` | `sensor_msgs/CompressedImage` | sahibi Eğitim → Bilgisayar’dan izin verince |
| `durum` | `std_msgs/String` | JSON: araç neden gitmiyor |

- `cmd_vel` 0,5 saniye susarsa gaz kesilir.
- Araç STOP ya da sahibi yüzünden durduysa, `cmd_vel` bir kez sıfırlanmadan ya da susmadan yeniden kalkmaz.

## Araçtaki sınırlar

Kurallar araçtadır (`pi/program.py`, `pi/yetki.py`); kütüphaneyi değiştirmek onları aşmaz.

- Program **kısıtlı bir misafirdir**: hızı en düşük kiptir (≈ 1,2 m/sn). Turbo, kip, asistan, güç, ayar, konum ve kayıtlar kapalıdır. Kamera kapalı başlar, sahibi Eğitim → Bilgisayar’dan açabilir.
- **Tek sürücü:** sen telefondan sürerken program direksiyonu alamaz. Misafirle aynı tek yeri kullanır.
- **STOP herkestedir ve üsttedir.** Program yalnız kendi STOP’unu kaldırır.
- **Takılan program aracı sürdürmez:** 0,5 saniye komut gelmezse araç yumuşakça durur. Bu yüzden kütüphane gazı arka planda yinelemez; `time.sleep` yerine `arac.bekle` kullan.
- Otomatik fren açıksa araç engele ≈ 25 cm kala kendisi durur; program daha yakına giremez.
- Işık yalnız bellektedir, program kapanınca eski hâline döner. Fren, sinyal ve uyarılar üsttedir; kapattığın ışığı yakamaz.
- Giriş 60 dakika sürer. Misafir sayfasındaki “Misafiri çıkar” ile hemen çıkarılır.
- Çocuk modu açıkken program bağlanamaz.

Giriş anahtarı `~/.zifyr-program.json` içinde durur (yalnız sen okursun). http şifresizdir: tanımadığın ağda kullanma.

## Görevler

Programını kendi ölçen küçük görevler: `simulasyon/gorevler.md`.

## Deneme

```bash
cd pi && python3 -m unittest tests.test_program tests.test_ros_kopru
```

## Eksikler

- Telefon panelinde “program bağla” düğmesi yok; kod araçtaki ekrandan okunur, program Misafir sayfasında misafir gibi görünür.
- https açık araçta çalışmaz.

Sürüş videosundaki titremeyi almak ve yüz kapatmak için [video_duzelt.md](video_duzelt.md).
