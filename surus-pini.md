# Sürüş PIN'i

> **Durum (25 Aralık 2026): benzetimde geçti, araçta denenmedi.**

Telefonun açık kalsa bile araç, 4 haneli PIN girilmeden yürümez. Kod: `pi/surus_pin.py`, `pi/static/surus-pin*.js`, iPhone'da `SurusPini.swift`.

## Kullanım

1. Araç ekranının sağ üstündeki kişi simgesi → **Sürüş PIN'i**.
2. Süreyi seç (5, 15, 30 dakika), PIN'i yaz, **Sürüş PIN'ini aç**. Çocuk modunun PIN'i varsa aynısıdır; yoksa burada belirlenir.
3. Sürüş ekranında START'a ya da gaza basınca PIN sorulur. Doğru PIN'den sonra START kaldığı yerden sürer.

Yeniden ne zaman sorar: araç kapanınca, yeniden başlayınca, seçilen süre boş durunca ya da **Şimdi kilitle** deyince. Araç giderken hiç kilitlenmez.

## Kurallar

- **STOP hiçbir zaman PIN istemez.** Fren, ışıklar ve kamera da çalışır. PIN penceresi açıkken, motor açıksa pencerede de STOP vardır.
- **Gaz araçta kesilir.** Telefon, oyun kolu, misafir, yarış, Python programı ve kendi giden kipler aynı kilitten geçer; ekranı atlamak işe yaramaz.
- **PIN telefonu değil aracı açar.** Doğru PIN bir kez girilince, süre dolana kadar araca bağlı yetkili herkes sürebilir.
- **Basılı duran gaz** PIN girilince aracı yürütmez, önce bırakılır.
- **Ayar da PIN ister:** süreyi değiştirmek ve kapatmak PIN'le olur.
- **Yanlış PIN:** her 5 yanlışta bekleme uzar (1, 2, 5, 15 dakika). Sayaç çocuk moduyla ortaktır, aracı kapatıp açmak sıfırlamaz.
- **Çocuk modunda sorulmaz.** O mod zaten PIN'le açılır ve kendi hız ve süre sınırı vardır. Çocuğun telefonu bu uçlara ulaşamaz.
- PIN'in kendisi saklanmaz, tuzlu özeti durur. Günlüğe, telemetriye ve telefona yazılmaz.

## PIN unutulursa

Aynı sayfada **PIN'i unuttum**. Burun kaputunun altındaki düğmeye 2 saniye bas, sonra 2 saniye daha; ekrandaki 6 haneli kodu yaz. Araca SSH ile girebiliyorsan `python3 zifyr.py --eslestir` de kod açar. PIN silinir, çocuk modu ve sürüş PIN'i kapanır. Yeni PIN istersen yeniden belirlersin.

## Korumadığı şey

Araca elle ulaşan biri kaputu açıp kodu görebilir ve PIN'i sıfırlar. Bu PIN, açık kalan telefonu ve uzaktan kullanımı önler, hırsızlığı önlemez.

## Deneme

`python3 -m unittest tests.test_surus_pin`: gazı doğrudan yollama, kolla ve programla sürme, misafirin PIN denemesi, çocuk telefonu, kaba kuvvet, yeniden başlatma ve sıfırlama.
