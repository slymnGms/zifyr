// ÜRETİLDİ: masaustu/calistir.sh. Benzetilmiş kablolar, gerçek ölçüm değil.
window.ORNEK = [
 {"ad":"saglam","baslik":"Sağlam kablo","kablo":"X1","satir":[
  {"t":"merhaba","ozet":"2f78d676","kablo":25},
  {"t":"sonuc","kablo":"X1","karar":"GECTI","bulgu":0,"bag":[256,512,1024,2048,4096,8192,16384,32768,1,2,4,8,16,32,64,128]}]},
 {"ad":"kopuk","baslik":"Kopuk CANH teli","kablo":"X1","satir":[
  {"t":"merhaba","ozet":"2f78d676","kablo":25},
  {"t":"bulgu","i":0,"tur":"kopuk","s":"TAKMA","hat":1028,"m":"Kopuk: 3. tel (CANH) öbür uca ulaşmıyor."},
  {"t":"sonuc","kablo":"X1","karar":"TAKMA","bulgu":1,"bag":[256,512,0,2048,4096,8192,16384,32768,1,2,0,8,16,32,64,128]}]},
 {"ad":"kisa","baslik":"Besleme toprağa değiyor","kablo":"X1","satir":[
  {"t":"merhaba","ozet":"2f78d676","kablo":25},
  {"t":"bulgu","i":0,"tur":"kisa","s":"TAKMA","hat":771,"m":"Kısa devre: A1, A2, B1, B2. VBAT_F ile GND birleşik. Besleme toprağa kısa devre: tel ısınır, sigorta atar."},
  {"t":"sonuc","kablo":"X1","karar":"TAKMA","bulgu":1,"bag":[770,769,1024,2048,4096,8192,16384,32768,515,259,4,8,16,32,64,128]}]},
 {"ad":"yer","baslik":"İki tel yer değişmiş","kablo":"X3L","satir":[
  {"t":"merhaba","ozet":"2f78d676","kablo":25},
  {"t":"bulgu","i":0,"tur":"yer","s":"TAKMA","hat":1285,"m":"1. ve 3. teller yer değişmiş: V5_X3L ile LED_YL. Sinyal pimine 5–6 V gider, kart yanabilir."},
  {"t":"sonuc","kablo":"X3L","karar":"TAKMA","bulgu":1,"bag":[1024,512,256,2048,4096,8192,16384,32768,4,2,1,8,16,32,64,128]}]},
 {"ad":"ters","baslik":"Fiş ters krimplenmiş","kablo":"X5","satir":[
  {"t":"merhaba","ozet":"2f78d676","kablo":25},
  {"t":"bulgu","i":0,"tur":"ters","s":"TAKMA","hat":65535,"m":"Fiş ters: bütün teller aynalı sırada (1 ↔ 8). Besleme toprağa kısa devre: tel ısınır, sigorta atar."},
  {"t":"sonuc","kablo":"X5","karar":"TAKMA","bulgu":1,"bag":[32768,16384,8192,4096,2048,1024,0,256,128,0,32,16,8,4,2,1]}]},
 {"ad":"pil","baslik":"Uçta gerilim var","kablo":"X5","satir":[
  {"t":"merhaba","ozet":"2f78d676","kablo":25},
  {"t":"bulgu","i":0,"tur":"kisa","s":"GERILIM","hat":62,"m":"A2, A3, A4, A5, A6 hattında dışarıdan gerilim ya da toprak var. Kabloyu hemen çıkar: bir ucu araçta ya da pilde takılı."},
  {"t":"sonuc","kablo":"X5","karar":"GERILIM","bulgu":1,"bag":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]}]},
];
