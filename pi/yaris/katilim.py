# Üretilmiş dosya: yaris/arac/katilim.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Aracın yarışa katılması ve sürücü onayı (sorular.md 8. ve 9. madde). Araçta, yarış ajanının (ajan.py) yanında çalışır.

Katılma: sahip, ana uygulamada araç ayarlarındaki "Yarışa katıl" alanına etkinliğin 4 haneli kodunu yazar. Araç sunucuyu ağda kendi bulur (bul.py)
ve kodu kabul eden sunucuya katılır. Kod yanlışsa ya da sunucu yoksa durumda yazar; araç denemeyi sürdürür.

Onay: bir telefon bu aracı sürmek isteyince sunucu araca sorar.
  - İsteyen aracın SAHİBİYSE onay sorulmaz: sahibin telefonu araca kendi oturumuyla "bu benim" der (POST /api/yaris/onay), araç kabul eder.
  - Başkasıysa istek bekler; sahip kendi telefonunda (ana uygulama, araç ayarları) İzin ver ya da Reddet der. 60 sn yanıt gelmezse istek düşer.
Uçlar aracın kendi yetki denetiminden geçer: yalnız sahip oturumu çağırabilir. Bu modül sürüşe ve aracın sınırlarına dokunmaz.

kip "otomatik": benzetim ve sahte araç için; sahibi olmayan deneme araçlarında her istek kabul edilir. Gerçek araçta kip "sahip" olmalıdır."""
import time

ISTEK_S = 60.0


class Katilim:
    def __init__(self, ajan, kip="sahip", saat=time.monotonic):
        assert kip in ("sahip", "otomatik")
        self.ajan, self.kip, self.saat = ajan, kip, saat
        self.istekler, self.benim = {}, {}                   # kim → {"ad", "t", "ozet"}; sahibin "bu benim" dediği kimlik → an
        self.izin = lambda kim, ad, ozet: None               # izin verilirken çağrılır (araçta misafir girişi açar); dönen metin izni engeller
        ajan.onay = self.onay

    def _temizle(self):
        t = self.saat()
        self.istekler = {k: v for k, v in self.istekler.items() if t - v["t"] <= ISTEK_S}
        self.benim = {k: v for k, v in self.benim.items() if t - v <= ISTEK_S}

    def onay(self, kim, ad):
        """Ajan çağırır: True kabul, None beklet (sahip yanıtlayacak)."""
        self._temizle()
        if self.kip == "otomatik" or self.benim.pop(kim, None) is not None:
            return True
        if isinstance(kim, str) and kim:
            self.istekler[kim] = {"ad": str(ad or "Bir sürücü")[:24], "t": self.saat(), "ozet": getattr(self.ajan, "istek_ozet", None)}
        return None

    def yanitla(self, kim, tamam, benim=False):
        """Sahibin telefonundan. İstek daha gelmediyse ve yanıt evetse hatırlanır: sahip kendi isteğinden önce davranmış olabilir.
        benim: isteyen sahibin kendi telefonu, misafir girişi gerekmez. Dönüş: True, False (okunamadı) ya da izni engelleyen metin."""
        self._temizle()
        if not isinstance(kim, str) or not kim:
            return False
        i = self.istekler.get(kim)
        if i and tamam and not benim and (engel := self.izin(kim, i["ad"], i["ozet"])):
            return engel                                     # istek durur: sahip engeli kaldırıp yeniden izin verebilir
        self.istekler.pop(kim, None)
        if i is None:
            if tamam:
                self.benim[kim] = self.saat()
            return True
        self.ajan.onayla(kim, tamam, i["ad"])
        return True

    def durum(self):
        self._temizle()
        a = self.ajan
        return {"kod": a.kod, "bagli": a.bagli, "hata": a.hata, "sunucu": a.sunucu if a.bagli else None, "surucu": a.surucu, "kip": self.kip,
                "istek": [{"kim": k, "ad": v["ad"]} for k, v in self.istekler.items()]}

    def http(self, yontem, yol, d):
        """Dört uç. → (durum kodu, yanıt sözlüğü) ya da None (bu modülün ucu değil). d: POST gövdesi (sözlük)."""
        if not yol.startswith("/api/yaris"):
            return None
        d = d if isinstance(d, dict) else {}
        if yontem == "GET" and yol == "/api/yaris":
            return 200, self.durum()
        if yontem == "POST" and yol == "/api/yaris/katil":
            kod = "".join(c for c in str(d.get("kod", "")) if not c.isspace())      # "48 21" de olur
            if not (len(kod) == 4 and kod.isdigit() and kod.isascii()):
                return 400, {"metin": "Kod 4 haneli bir sayıdır. Organizatörün ekranında yazar."}
            self.ajan.katil(kod)
            self.istekler, self.benim = {}, {}
            return 200, self.durum()
        if yontem == "POST" and yol == "/api/yaris/ayril":
            self.ajan.ayril()
            self.istekler, self.benim = {}, {}
            return 200, self.durum()
        if yontem == "POST" and yol == "/api/yaris/onay":
            y = self.yanitla(d.get("kim"), d.get("tamam") is True, d.get("benim") is True)
            if y is not True:
                return (409, {"metin": y}) if y else (400, {"metin": "İstek okunamadı."})
            return 200, self.durum()
        return 404, {"metin": "Böyle bir uç yok."}
