# Nöbet modu

> **Durum (24 Aralık 2026): benzetimde geçti, araçta denenmedi.** Eşikler tahmindir, tüketim hesaptır.

Park hâlindeki araca dokunulursa fotoğraf çeker, araçta saklar, sahibinin ekranında gösterir. Araç ekranındaki **Nöbet** düğmesinden elle açılır; açılışta kendiliğinden başlamaz. İnternet kullanmaz.

- **Motor dönmez.** Nöbet açıkken gaz ve direksiyon hiç hesaplanmaz, çıkış nötrdür. Kapanınca önce gazı bırakman gerekir.
- **Kamera görünür.** Çekebilen her uçta ortadaki iki LED sabit kırmızı yanar. Işık yanamıyorsa o kamera fotoğraf çekmez.
- **Yalnız sahibi görür.** Misafir nöbeti açamaz, kapatamaz, fotoğraflara erişemez.
- Telefon araca bağlı değilken haber gelmez; olaylar araçta bekler, bağlanınca düğmede sayısı yazar.

## Ne zaman olay sayılır

Açtıktan sonra uzaklaşman için 10 sn beklenir. Sonra:

| Olay | Eşik |
|---|---|
| Eğildi ya da kaldırıldı | duruşu 3°’den çok değişti |
| Sarsıldı | ivme 0,12 g’den çok sapma |
| Çevrildi | 12 °/sn’den hızlı dönme |
| İtildi | teker 0,05 m/sn’den hızlı döndü |
| Önünde hareket (kapalı gelir) | `kamera_hareket: true` ise görüntü değişimi |

Aynı kurcalama 20 sn içinde yeni olay açmaz. Olay başına kamera başına 3 fotoğraf çekilir. `konum-harita` dalının `kurcalama` olayı gelirse aynı yolla işlenir, iki kez yazılmaz.

## Kendini kapatması

Pil %30’un altına inince, pil ya da hareket ölçümü susunca, araç kapatılınca kapanır ve sebebini yazar. **Nöbet kapanınca Pi çalışmaya, pili tüketmeye devam eder**; aracı sen kapat. Unutursan unutma koruması (`koruma`), açıksa, süresi dolunca kapatır. Nöbet sürerken o koruma bekler.

## Kayıt sınırı

En çok 60 olay ve 100 MB; diskte 300 MB boş yer bırakılır. Dolunca en eskisi silinir. Yer: `~/.local/share/zifyr/nobet`. Ayarlar `config.json → nobet`, varsayılanlar `pi/nobet.py`.

## Tüketim (hesap)

| | Değer | Dayanak |
|---|---|---|
| Dururken elektronik | ≈ 0,9 A, 11,1 V’ta ≈ 10 W | projenin benzetim değeri; ölçülmedi |
| İçinde Pi 5 | ≈ 3 W boşta | yayımlanmış ölçümler [1][2]; kamera açıkken artar, kaynak bulamadım |
| Kamera ışığı | 4 LED × ≈ 11 mA × 5 V ≈ 0,2 W | LED başına kanal 20 mA varsayımı, %55 kırmızı |
| Pil | 5000 mAh; %100 → %30 arası 3,5 Ah | `battery_mah` |
| **Süre** | **3,5 / 0,9 ≈ 3,9 saat** | dolu pilden |

Nöbet bütün gece dayanmaz. Kısa molalar içindir.

## Benzetimde deneme

```js
__zifyr.arka.gonder({ type: 'nobetSim', ne: 'sarsinti' })   // egim | donus | sarsinti
```

`--kir-sahne` çizilmiş görüntü verir (Pillow ister). Testler: `pi/tests/test_nobet.py`, `pi/tests/test_algi_web.py`.

## Kaynaklar

1. https://www.raspberrypi.com/news/reducing-raspberry-pis-carbon-footprint-with-the-right-low-power-modes/
2. https://raspberry.tips/en/faq/raspberry-pi-power-consumption-update-2026-all-models-compared
