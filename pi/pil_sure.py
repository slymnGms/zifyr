"""Kalan pil süresi ve sürücüye uyarı kademesi: normal → don ("Dönüşe geç") → dur ("Hemen dur").

Yalnız gösterge: motoru sınırlamaz. Hücre gerilimi koruması zifyr.py Battery.state'te kalır; o "low" derse
burası en az "don", "cutoff" derse beklemeden "dur" gösterir.

Hesap: kalan mAh / yumuşatılmış gerçek akım. Kalan mAh gerilimden başlar, sonra çekilen akım sayılarak düşer ve
gerilime yavaşça yaklaşır; gaz verince çöken gerilim süreyi zıplatmasın diye iç direnç payı eklenir.
Ortalamaya yalnız sürüş girer: araç park hâlindeyken düşen akım süreyi şişirmez, son sürüşün tüketimi geçerli kalır.
Araç henüz sürülmediyse, akım ya da gerilim ölçülmüyorsa süre None'dır, ekranda hiçbir tahmin görünmez."""
VARSAYILAN = {
    "don_dk": 6, "dur_dk": 2,                    # kalan süre bunun altında: dönüşe geç / hemen dur
    "don_yuzde": 25, "dur_yuzde": 10,            # ya da kalan pil bunun altında
    "histerezis_dk": 2, "histerezis_yuzde": 5,   # kademe geri inmek için eşiğin bu kadar üstüne çıkmalı
    "bekle_s": 4, "geri_bekle_s": 15,            # koşul bu kadar sürerse kademe değişir
    "ortalama_s": 60, "isinma_s": 20,            # tüketim ortalamasının süresi; ilk tahminden önce beklenen ölçüm
    "rezerv_yuzde": 5, "ic_direnc_ohm": 0.02,    # sayılmayan dip; paketin iç direnci (ölçüp gir)
    "dur_kalk_s": 10,                            # bundan kısa duruşlar sürüş sayılır
    "bayat_s": 3,                                # ölçüm bu kadar gelmezse tahmin silinir
}
KADEME = ("normal", "don", "dur")


class PilSure:
    def __init__(self, cfg, yuzde):
        """yuzde: hücre gerilimi → % (zifyr.cell_percent)."""
        self.c = {**VARSAYILAN, **{k: v for k, v in (cfg.get("pil_sure") or {}).items() if not k.startswith("_")}}
        self.yuzde, self.hucre, self.mah = yuzde, cfg["battery_cells"], cfg["battery_mah"]
        self.t = self.olcum_t = None
        self._sifirla()

    def _sifirla(self):
        self.kalan = self.akim = self.dk = self.y = None
        self.sure = 0.0                                      # ölçülen sürüş (sn)
        self.hareket_t = None
        self.i, self.aday, self.aday_t = None, None, None

    def adim(self, now, b, hareket=True):
        """b: Battery. hareket: araç gidiyor ya da gaz var. olcum_t son başarılı ölçümün zamanıdır; INA susunca Battery eski değerleri tutar."""
        c, yeni = self.c, b._t_prev != self.olcum_t
        if hareket:
            self.hareket_t = now
        if b.v is None or b.pct is None or (now - b._t_prev > c["bayat_s"]):
            self._sifirla()
            self.t = None
            return
        if not yeni:
            return
        dt = 0.0 if self.t is None else max(0.0, now - self.t)
        self.t, self.olcum_t = now, b._t_prev
        if b.a is not None and b.a < -0.1:                   # şarj oluyor: kalan süre anlamsız, uyarı kalkar
            self._sifirla()
            self.i = 0
            return
        a = max(0.0, b.a) if b.a is not None else None
        # Gerilimden okunan yüzde (yük altındaki çöküş geri eklenir), en zayıf hücreye göre
        h = min([b.v / self.hucre, *(b.cells or [])]) + (a or 0.0) * c["ic_direnc_ohm"] / self.hucre
        hedef = self.yuzde(h) / 100 * self.mah
        # Yüzde eşiği ekranda yazan yüzdeye bakar (yük altındaki çöküş dahil, yumuşatılmış): sayı ile uyarı çelişmesin
        self.y = b.pct if self.y is None else self.y + (b.pct - self.y) * min(1.0, dt / 10.0)
        if self.kalan is None:
            self.kalan = hedef
        else:
            self.kalan = max(0.0, self.kalan - (a or 0.0) * dt / 3.6)
            self.kalan += (hedef - self.kalan) * min(1.0, dt / (30.0 if a is not None else 10.0))
        if b.state == "cutoff":
            self.kalan = 0.0                                 # gerilim koruması devrede: kalan süre 0 yazar
        if a is None:
            self.akim, self.sure, self.dk = None, 0.0, None
        else:
            if self.hareket_t is not None and now - self.hareket_t <= c["dur_kalk_s"]:
                self.sure += dt
                self._ortala(a, dt)
            kul = max(0.0, self.kalan - c["rezerv_yuzde"] / 100 * self.mah)
            self.dk = kul / 1000 / self.akim * 60 if self.sure >= c["isinma_s"] and self.akim else None
        self._kademe(now, b.state)

    def _ortala(self, a, dt):
        # İlk saniyelerde düz ortalama, sonra üstel: açılıştaki tek ölçüm tahmini sürüklemesin
        self.akim = a if self.akim is None else self.akim + (a - self.akim) * min(1.0, dt / max(dt, min(self.sure, self.c["ortalama_s"])))

    def _bak(self, pay_dk=0.0, pay_y=0.0):
        y, c = self.y, self.c
        for i, ad in ((2, "dur"), (1, "don")):
            if y <= c[ad + "_yuzde"] + pay_y or (self.dk is not None and self.dk <= c[ad + "_dk"] + pay_dk):
                return i
        return 0

    def _kademe(self, now, durum):
        c = self.c
        taban = {"cutoff": 2, "low": 1}.get(durum, 0)
        yeni = max(self._bak(), taban)
        if self.i is None:                                   # ilk ölçüm beklemeden geçerli
            self.i = yeni
            return
        if taban == 2:                                       # gerilim koruması devrede: bekleme yok
            self.i, self.aday = 2, None
            return
        if yeni < self.i:                                    # iyileşme: eşiğin payla üstünde olmalı
            yeni = min(self.i, max(self._bak(c["histerezis_dk"], c["histerezis_yuzde"]), taban))
        if yeni == self.i:
            self.aday = None
        elif self.aday != yeni:
            self.aday, self.aday_t = yeni, now
        elif now - self.aday_t >= (c["bekle_s"] if yeni > self.i else c["geri_bekle_s"]):
            self.i, self.aday = yeni, None

    def ozet(self):
        """Telemetrideki battery alanlarına eklenir. minLeft: tam dakika ya da None; kademe: normal | don | dur | None (veri yok)."""
        return {"minLeft": None if self.dk is None else int(self.dk), "kademe": None if self.i is None else KADEME[self.i]}
