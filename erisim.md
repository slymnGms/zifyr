# Erişilebilir sürüş ve sesli komut

Yavaş tepki desteği, anahtarla sürüş, baş hareketiyle sürüş, sesli komut, serbest cümle ve hazır rutinler.
**Yalnız benzetimde denendi. Gerçek araçta, gerçek anahtarla ve gerçek yüzle hiç denenmedi.** Sayılar tahmindir.

| Özellik | Araçta | Telefonda |
|---|---|---|
| Yavaş tepki desteği | [`pi/tepki.py`](pi/tepki.py): hız tavanı, erken uyarı, erken fren | Tepki oyunu, düğme bekleme süresi |
| Anahtarla sürüş | [`pi/anahtar.py`](pi/anahtar.py) | Yön tarama, bir ya da iki anahtar |
| Baş hareketiyle sürüş | [`pi/anahtar.py`](pi/anahtar.py) | Yalnız iPhone uygulaması: ön kamera |
| Sesli komut, serbest cümle | [`pi/komut.py`](pi/komut.py), sözler [`pi/komut_sozluk.json`](pi/komut_sozluk.json) | Konuşmayı yazıya dökme: yalnız iPhone |
| Hazır rutinler | [`pi/rutin.py`](pi/rutin.py) | Seçim, Siri ve Kestirmeler |

Hepsini araca [`pi/erisim.py`](pi/erisim.py) bağlar. Web ekranı `/erisim` sayfasıdır ([`pi/static/erisim.js`](pi/static/erisim.js)): Bakım → Erişim; iPhone’da Tanılama → Erişim aynı sayfayı açar. Sesli komut ve baş hareketi iPhone’da sürüş ekranı → Daha fazla → Ayarlar → Erişim’dedir (`Erisim.swift`). Testler: [`pi/tests/test_erisim.py`](pi/tests/test_erisim.py), [`pi/tests/test_erisim_web.py`](pi/tests/test_erisim_web.py).

## Basılı tutunca giden iki kip

Araç yalnız düğme basılıyken gider, en çok 1,8 km/sa (dönüşte ve geride 1,3). Gaz ayrıca Hız 1 sınırını aşmaz. Şunların hepsini **araç** denetler, telefona güvenmez:

| Ne olursa | Araç ne yapar |
|---|---|
| Anahtar bırakıldı | Gaz hemen kesilir |
| Telefon 0,4 sn sustu ya da bağlantı koptu | Durur |
| En uzun basış doldu (5, 10 ya da 20 sn; ilk ayar 10) | Durur. Anahtarın bırakıldığını görmeden yeniden gitmez: takılı kalan anahtar aracı yürütemez |
| Yüz 0,4 sn görünmedi (baş hareketi) | Durur |
| Baş 45°’den çok döndü (baş hareketi) | Durur: sürücü başka yere bakıyor sayılır |
| Yolda engel | Otomatik fren durdurur, kip kapanır |

- STOP hep ayrı durur; bu iki kip kilidi açamaz, aracı başlatamaz.
- Otomatik fren kapalıysa, bir park sensörü ya da teker hızı ölçmüyorsa, araç misafirdeyse açılmaz.
- Düşme sensörü takılı değilse ekran her açılışta “Yakında kenar yok” onayı ister. **Merdiven ya da masa varsa onaylama.**
- Kip açılması için araç sürüş ekranında START ile açılmış olmalı.
- Bırakınca araç frenlemez, gaz kesilir: benzetimde 35 cm’den kısa yolda durdu.

**Anahtar.** Bir anahtarla: yönler (ileri, sol, sağ, geri) sırayla yanar, istediğin yanınca basılı tut. İki anahtarla: biri yönü değiştirir, öbürü sürer. Klavye gibi davranan her Bluetooth anahtar olur: tek anahtarda boşluk ya da Enter, iki anahtarda Enter yönü değiştirir, boşluk sürer. Esc STOP’tur.

**Baş.** Ortada 7° boşluk var, 28°’de direksiyon tam döner. Araca bakmak için başını çevirirsen direksiyon da döner; bu yüzden kip yavaştır ve düz bakmadan kalkmaz. Görüntü telefonda işlenir, araca yalnız açı gider, hiçbir yere yazılmaz.
Her açılışta telefon önce düz bakışını ölçer. Kameranın hangi yönü artı saydığı telefonda denenmediği için ilk seferde “başını sağa çevir” der ve yönü oradan öğrenir; telefonda yalnız bu yön saklanır.

## Yavaş tepki desteği

Oyun beş kez “ışık yanınca dokun” der ve ortanca süreden bir kademe önerir. **Sağlık değerlendirmesi değildir.** Ölçülen süre telefonda kalır; araca yalnız senin seçtiğin kademe gider ve araçta saklanır.

| Kademe | Ortanca süre | Hız tavanı | Uyarı | Asistanın saydığı tepki | Düğme beklemesi |
|---|---|---|---|---|---|
| Kapalı | 0,4 sn’ye kadar | yok | aynı | aynı | yok |
| Hafif | 0,6 sn’ye kadar | 8,6 km/sa | 10 cm erken | +0,15 sn | 0,1 sn |
| Orta düzey | 0,9 sn’ye kadar | 5,8 km/sa | 20 cm erken | +0,3 sn | 0,2 sn |
| Güçlü | daha uzun | 3,6 km/sa | 30 cm erken | +0,5 sn | 0,35 sn |

Destek yalnız kısar, fren hiç kısılmaz. Kademe araç dururken gevşetilir.

## Sesli komut ve serbest cümle

- Sesle araç yürütülmez, kilit açılmaz, hız artmaz. Hareketle ilgili tek söz “dur”dur; hangi cümlede geçerse geçsin STOP’a basar. **Ses gecikebilir ya da anlaşılmayabilir, asıl STOP ekrandadır.**
- 21 komutluk liste kapalıdır. Listedeki söz aynen söylenirse iş hemen yapılır; “biraz karanlık oldu” gibi bir cümleden çıkarılan iş “Farı aç?” diye onay ister, 15 saniyede düşer.
- Cümleyi araçtaki yerel kural çevirir; dil modeli yok, indirme yok. Sürüş sözü ya da olumsuzluk (“farı açma”) geçen cümle komut olmaz.
- Ses telefondan çıkmaz: iPhone’un cihaz içi tanıması kullanılır, telefon bunu desteklemiyorsa komut yazılır. Araca yalnız yazıya dökülen cümle gider; saklanmaz, günlüğe yazılmaz.
- Web panelinde mikrofon yok, komut yazılır ya da listeden seçilir: tarayıcının ses tanıması sesi dışarı yollayabilir.
- Her iş ekrandaki düğmenin kuralından geçer ([`pi/ozellik.py`](pi/ozellik.py) ISTEK). Yalnız sahibin telefonu kullanır.

## Hazır rutinler

| Rutin | Ne zaman | Adımlar |
|---|---|---|
| Akşam sürüşü | Sen isteyince; sesle, Siri ile (“Zifyr akşam sürüşü”) | Far, sürücü profili, park modu (ileri hızlanınca kendiliğinden kapanır) |
| Şarj dolunca | Kendiliğinden | Aracı buldur, pili ışıkla göster, nöbet |
| Araç kapanınca | Kendiliğinden | Kaydı sakla, farı ve kamp lambasını kapat, nöbet |

Kendiliğinden çalışan ikisi, sen adım seçene kadar boştur. Rutin gaz veremez, kilidi açamaz, aracı başlatamaz, sınırı yükseltemez. Seçilen profil daha hızlı bir sürüş karakteri taşıyorsa eldeki yavaş karakter kalır.
