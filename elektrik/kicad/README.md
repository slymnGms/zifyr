# GÜÇ KARTI: KiCad dosyaları

**Bu kartı henüz sipariş etme.** KiCad kural denetimi hatasız, ama kart üretilmedi, ölçülmedi ve bir devre kartı uzmanı bakmadı. Kart 3S LiPo pilin tam akımını taşır; hata yangın çıkarabilir.

Sipariş için kalan:

1. Devre kartı uzmanı ya da ikinci bir göz: güç yolu, LM74800 / LM74502, XT60 yönü.
2. Üretici onayı ([üretim notu](uretim/URETIM.md)): 4 kat 2 oz, 0,20 mm yol, dolgulu-kapaklı delik ve ± 0,05 mm pres geçme delik JLCPCB ile PCBWay’in yazdığı sınırların içinde (25 Aralık). Pres geçme ve dolgu siparişte ayrıca yazılır, yazılı onay beklenir. Renk de seçilir: **siyah maske, beyaz baskı**; seçilmezse yeşil gelir.
3. 470 µF polimerin stoğu ve pilin denge fişi (JST-XH) alırken bakılacak. 47 Ω’un, F0’ın ve RS1’in aşırı yük dayanımı veri sayfalarından yeterli.
4. Kart 1:1 kâğıda basılıp eldeki parçalar üstüne konacak: XT60, X0, F0, F1, F3, RS1.
5. 3D model yeni yerleşimle (RS1, F0, F3, K1) yeniden üretilecek; RS1 ile braket kolu arası bakılacak.

Isı yalnız hesaplandı: sürekli 30 A, 60 A en çok ≈ 20 sn. İlk kart ölçülmeden bu sınırların üstüne çıkılmaz.

Kartın açıklaması, betiklerin çalışma sırası ve sipariş öncesi kalan işler: [guc-karti-sema.md](../guc-karti-sema.md), bölüm 6.2.2.
