# -*- coding: utf-8 -*-
"""Hareketli engel uyarısı (../kendi-surus.md): araç dururken ya da yavaşken mesafesi kendiliğinden değişen şeyi ayırır.

Duran bir engelin uzaklığı yalnız araç yüzünden değişir. Yankının koninin neresinden geldiği bilinmediği için, duran engelin olabilecek
en az ve en çok değişimi hesaplanır; ölçülen değişim bu aralığın belirgin dışındaysa engel kendisi hareket ediyordur. Araç yürürken yalnız
arkadan yaklaşan söylenir, yanlar ve ön yalnız dururken: geçilen bir köşe yürüyen birinden ayırt edilemez. Yalnız haber verir."""
import collections
import math

EN_HIZLI = 0.8                                               # araç bundan hızlıyken söylenmez
PENCERE_S, EN_AZ_S = 0.45, 0.25
ESIK_M = 0.06                                                # pencere içinde aralığın dışına taşan yol
ILK_M = 1.3                                                  # boşken birden beliren yankı (yandan giren) bundan yakınsa sayılır
EN_DONUS = 0.15                                              # rad/sn
KAYAR = 1.9
SUPUR = 1.2
SURME_S = 0.3                                                # araç yürürken bu kadar kesintisiz sürmeyen değişim köşe geçişidir
DURMUS_S = 0.8                                               # boşken beliren yankı, araç en az bu kadardır duruyorsa sayılır (sensörler geriden gelir)
TUT_S = 1.5
YER = {"front": "on", "rear": "arka", "left": "sol", "right": "sag"}


class Hareketli:
    def __init__(self, cfg):
        self.koni = math.radians(cfg["assist"]["sensor_cone_deg"])
        self.iz = {}                                         # sensör → (t, uzaklık ya da None, olabilecek en az ve en çok toplam değişim)
        self.w, self.yurudu = 0.0, -1e9                      # yurudu: aracın son kımıldadığı an
        self.asan = {}                                       # sensör → aralığın dışına ilk çıktığı an
        self.goren = {}                                      # yer → [son an, uzaklık, yaklaşıyor mu]

    def _aralik(self, u, v, w):
        """Duran engelin uzaklık değişim hızının aralığı (m/sn). v: ileri hız, w: dönüş (+ sağa)."""
        vx, vy = v - w * u["r"], w * u["f"]                  # sensörün kendi hızı
        hiz, yon = math.hypot(vx, vy), math.atan2(vy, vx)
        fark = abs((math.radians(u["a"]) - yon + math.pi) % (2 * math.pi) - math.pi)
        yak, uz = max(0.0, fark - self.koni), min(math.pi, fark + self.koni)
        # Duvarda yankının yeri de kayar: koninin kenarındaki eğik yüzey, aracın hızından çabuk yaklaşır ya da uzaklaşır (1 / cos)
        return KAYAR * min(0.0, -hiz * math.cos(yak)), KAYAR * max(0.0, -hiz * math.cos(uz))

    def adim(self, now, dt, birimler, v, w):
        """w: dönüş hızı (rad/sn, + sağa). 50 Hz."""
        self.w, ham = self.w + (w - self.w) * min(1.0, dt / 0.2), abs(w)      # jiroskop gürültülü
        w = self.w
        hizli = abs(v) > EN_HIZLI or abs(w) > EN_DONUS           # dönerken yankı duvar boyunca süpürür: ayırt edilemez
        if abs(v) >= 0.03 or abs(w) >= 0.05:
            self.yurudu = now
        for u in birimler:
            q = self.iz.setdefault(u["id"], collections.deque())
            az, cok = q[-1][2:] if q else (0.0, 0.0)
            a, c = self._aralik(u, v, w)
            d = u["d"] if u["st"] == "ok" else None
            # Dönmeye başlarken yankı eğik duvar boyunca kayar, süzülen dönüş hızı ise geriden gelir: yürürken pay uzaklıkla büyür
            ek = SUPUR * max(ham, abs(w)) * (d or 0.0) if now - self.yurudu < DURMUS_S else 0.0
            az, cok = az + (a - ek) * dt, cok + (c + ek) * dt
            if u["st"] not in ("ok", "clear", "near") or hizli:      # ölçmeyen sensör ya da hızlı araç: baştan
                q.clear()
                self.asan.pop(u["id"], None)
                continue
            q.append((now, d, az, cok))
            while now - q[0][0] > PENCERE_S:
                q.popleft()
            t0, d0, az0, cok0 = q[0]
            if d is None or now - t0 < EN_AZ_S:
                continue
            if d0 is None:                                   # boşluktan geldi: araç duruyorsa içeri biri girmiştir
                if now - self.yurudu > DURMUS_S and d < ILK_M and sum(1 for x in q if x[1] is not None) >= 4:
                    self._gor(now, u, d, True)
                continue
            m = d - d0
            if m < az - az0 - ESIK_M or m > cok - cok0 + ESIK_M:
                orta = [x[1] for x in list(q)[len(q) // 3: 2 * len(q) // 3 + 1] if x[1] is not None]
                # Tek adımda sıçrayan ölçüm (köşe, çapraz yankı) değil, süren bir değişim olmalı
                ilk = self.asan.setdefault(u["id"], now)
                # Yürürken yandan geçilen kutunun köşesi hareketliden ayırt edilemez; arkada kalan duran bir şey ise yaklaşamaz
                if now - self.yurudu < DURMUS_S and (now - ilk < SURME_S or m > 0 or not self._arkada(u, v)):
                    continue
                if orta and min(d0, d) - 0.03 <= sorted(orta)[len(orta) // 2] <= max(d0, d) + 0.03 and self._surekli(q):
                    self._gor(now, u, d, m < 0)
            else:
                self.asan.pop(u["id"], None)

    @staticmethod
    def _arkada(u, v):
        """Sensör gidilen yönün tersine mi bakıyor? Araç yeni durmuşsa hangi yöne gittiği bilinmez: söylenmez."""
        return abs(v) >= 0.03 and math.cos(math.radians(u["a"])) * v < -0.5 * abs(v)

    @staticmethod
    def _surekli(q):
        L = [x[1] for x in q]
        if None in L:
            return False
        top = abs(L[-1] - L[0])
        return max(abs(b - a) for a, b in zip(L, L[1:])) <= 0.6 * top

    def _gor(self, now, u, d, yakin):
        yer = YER[u["g"]]
        e = self.goren.get(yer)
        if e is None or now - e[0] > 0.3 or d <= e[1] + 0.05:
            self.goren[yer] = [now, d, yakin]

    def ozet(self, now):
        """En yakın hareketli engel ya da None: {"yer", "d", "yaklasiyor"}"""
        L = [(e[1], yer, e[2]) for yer, e in self.goren.items() if now - e[0] < TUT_S]
        if not L:
            return None
        d, yer, y = min(L)
        return {"yer": yer, "d": round(d, 2), "yaklasiyor": y}
