#!/usr/bin/env python3
"""Zifyr 3. tur elektrik denetimi: netlist.json'u okur, kuralları ölçer. Yalnız standart kütüphane.

  python3 denetim.py            özet + bulgular (hata varsa çıkış kodu 1)
  python3 denetim.py --ayrinti  fiş, düşüm ve sigorta tabloları da
  python3 denetim.py --hepsi    bütün opsiyonlar açıkmış gibi (--ac sht40,su: yalnız bunlar)
  python3 denetim.py --yapi eski   Pi şeridi olmayan eski kurulum: K_PI, K_USBC, K_USB (--hepsi ile birlikte de olur)
  python3 denetim.py --tablo    fisler.md içindeki üretilen tabloları yeniler
"""
import copy
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLIST = HERE / "netlist.json"
ANCHORS = HERE.parent / "blender" / "v3" / "out" / "anchors.json"
CONFIG = HERE.parent / "pi" / "config.json"
PROFIL = HERE.parent / "pi" / "araclar" / "zifyr.json"      # netlist kendi aracımızındır; config.json profili ezebilir
PINLER = HERE.parent / "pi" / "bolge" / "pinler.h"
BOYLAR = HERE / "boylar.json"          # son modelden okunan boylar; out/ klasörü depoda olmadığı için
MODULLER = HERE.parent / "blender" / "v3" / "moduller.json"
FISLER = HERE / "fisler.md"

RHO = {8: 2.06, 10: 3.28, 12: 5.21, 14: 8.28, 16: 13.2, 18: 21.0, 20: 33.3, 22: 53.0, 24: 84.2, 26: 134.0, 28: 213.0}   # mΩ/m, 20 °C
AMP = {12: 41, 14: 32, 16: 22, 18: 16, 20: 11, 22: 7, 24: 3.5, 26: 2.2, 28: 1.4}      # tek kablo, PVC
AMP_SIL = {12: 60, 14: 45, 18: 20, 20: 14, 22: 9}                                      # kısa, açıkta, 200 °C silikon (T)
DEMET = 0.7                                                                             # demette ısınma payı
PIL = {"BAT_P", "CELL_B1", "CELL_B2", "CELL_BP"}
TERS = {"c": "g", "g": "c", "i": "i", "p": "p", "-": "-"}
TOPRAK = {"FAN_DRN", "GND", "SGND", "ESC_N", "CHG_N", "BAT_N"}


def yukle(yol=NETLIST):
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def surum(n, ac=None, yapi=None):
    """Netlist'in belli opsiyonlarla kurulmuş hâli. ac: None → dosyadaki anahtarlar, "hepsi" ya da ad listesi.
    Kapalı opsiyonun fişi, yükü, güç elemanı ve kartı çıkar; ortak fişteki telleri boş pim olur; `buyur` alanı olan sigorta büyür.
    yapi: kurulum seçimleri (netlist → yapilar); None → dosyada açık olanlar (Pi şeridi); [] → eski kurulum."""
    n = copy.deepcopy(n)
    yp = n.get("yapilar", {})
    for k in ([k for k in yp if yp[k]["acik"]] if yapi is None else yapi):
        if k not in yp:
            raise ValueError(f"yapı yok: {k} (var olanlar: {', '.join(yp)})")
        yapi_kur(n, yp[k])
    ops = n["opsiyon"]
    if ac is not None:
        for k in ([] if ac == "hepsi" else ac):
            if k not in ops:
                raise ValueError(f"opsiyon yok: {k} (var olanlar: {', '.join(ops)})")
        ops = n["opsiyon"] = {k: ac == "hepsi" or k in ac for k in ops}
    acik = lambda o: any(ops.get(k, False) for k in ([o] if isinstance(o, str) else o))    # noqa: E731
    var = lambda x: "opsiyon" not in x or acik(x["opsiyon"])                              # noqa: E731
    for k in ("fisler", "yukler", "elemanlar"):
        n[k] = [x for x in n[k] if var(x)]
    for e in n["elemanlar"]:
        if "buyur" in e and acik(e["buyur"]["opsiyon"]):
            e.update({k: v for k, v in e["buyur"].items() if k != "opsiyon"})
    n["kartlar"] = {k: v for k, v in n["kartlar"].items() if var(v)}
    for f in n["fisler"]:
        for uc in "ab":
            for p in f[uc]["pimler"]:
                if not var(p):
                    p.update(hat="BOS", yon="-", i_max=0, i_tip=0)
    return n


def yapi_kur(n, y):
    """Kurulum seçimini uygular: `cikar` listesi düşer, yerine gelenler eklenir."""
    var = {x["ad"] for k in ("fisler", "yukler", "elemanlar") for x in n[k]} | set(n["kartlar"])
    if yok := set(y["cikar"]) - var:
        raise ValueError(f"yapı, olmayan parçayı çıkarıyor: {', '.join(sorted(yok))}")
    for k in ("fisler", "yukler", "elemanlar"):
        n[k] = [x for x in n[k] if x["ad"] not in y["cikar"]] + y[k]
    n["kartlar"] = {**{k: v for k, v in n["kartlar"].items() if k not in y["cikar"]}, **y["kartlar"]}
    n["pi_pin"] = {**n["pi_pin"], **y["pi_pin"]}


def gercek_boylar(yol=ANCHORS):
    """out/anchors.json → baglanti.kablolar: {ad: boy_cm}; derleme yoksa boylar.json, o da yoksa boş."""
    try:
        kab = json.loads(Path(yol).read_text(encoding="utf-8"))["baglanti"]["kablolar"]
    except (OSError, ValueError, KeyError, TypeError):
        try:
            return {k: float(v) for k, v in json.loads(BOYLAR.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError):
            return {}
    return {k["ad"]: float(k["boy_cm"]) for k in kab if k.get("ad") and k.get("boy_cm")}


class Denetim:
    def __init__(self, n, boylar=None, config=None, pinler_h=None, opsiyonlar=None, ac=None, yapi=None):
        self.n_opsiyon = n["opsiyon"]
        n = surum(n, ac, yapi)
        self.n, self.boy, self.cfg = n, boylar or {}, config
        self.pinler_h, self.opsiyonlar = pinler_h, opsiyonlar or {}
        self.k = n["kosul"]
        self.hata, self.uyari = [], []
        self.dusum = {}
        self.fis = {f["ad"]: f for f in n["fisler"]}
        self.el_a, self.el_b = defaultdict(list), defaultdict(list)
        for e in n["elemanlar"]:
            self.el_a[e["a"]].append(e)
            self.el_b[e["b"]].append(e)

    def h(self, kod, yer, m):
        self.hata.append((kod, yer, m))

    def u(self, kod, yer, m):
        self.uyari.append((kod, yer, m))

    # --- yardımcı ---
    def kablo_boy(self, f):
        if not f["kablo"]:
            return 0.0
        return f["kablo"]["boy_cm"] if self.boy_eski(f) else self.boy.get(f["ad"], f["kablo"]["boy_cm"])

    def boy_eski(self, f):
        """Modeldeki kablo, takılıp sökülebilir en kısa boydan kısa: model netlist'in gerisinde, tahminî boy kullanılır."""
        return self.boy.get(f["ad"], 1e9) < f.get("model_en_az_cm", 0)

    def talep(self, ag, kip="i_max", yol=()):
        """Bir güç hattından çekilen toplam akım (A): yükler + arkasındaki düşürücü, sigorta ve anahtarlar."""
        if ag in yol:
            return 0.0
        t = sum(y[kip] for y in self.n["yukler"] if y["ag"] == ag)
        for e in self.el_a[ag]:
            if e["tur"] == "yildiz":
                continue
            alt = self.talep(e["b"], kip, yol + (ag,))
            if e["tur"] == "regulator":
                alt = alt * e["v"] / e["verim"] / self.v_ag(ag)
            t += alt
        return t

    vpil = None                                       # None: v_min (boş pil)

    def v_ag(self, ag):
        """Hattın denetimde kullanılan gerilimi: düşürücü çıkışı ya da pil (varsayılan en düşük)."""
        for _ in range(12):
            ust = [e for e in self.el_b[ag] if e["tur"] != "yildiz"]
            if not ust:
                break
            if ust[0]["tur"] == "regulator":
                return ust[0]["v"]
            ag = ust[0]["a"]
        return self.vpil or self.k["v_min"]

    def talep_disari(self, ag, kip="i_max", kart=None):
        """Hattın, besleyen kartın kendi tükettiği dışında fişten dışarı verdiği akım."""
        if kart is None:
            kart = next((f["a"]["kart"] for f in self.n["fisler"] if self.besleme(f, ag)), None)
        ic = sum(y[kip] for y in self.n["yukler"] if y["ag"] == ag and y.get("kart") == kart)
        for e in self.el_a[ag]:
            if e["kart"] == kart and e["tur"] != "yildiz":
                alt = self.talep(e["b"], kip)
                ic += alt * e["v"] / e["verim"] / self.v_ag(ag) if e["tur"] == "regulator" else alt
        return self.talep(ag, kip) - ic

    @staticmethod
    def pimler(f, hat, uc="a"):
        return [p for p in f[uc]["pimler"] if p["hat"] == hat]

    # --- kurallar ---
    def es_uclar(self):
        for f in self.n["fisler"]:
            a, b = f["a"]["pimler"], f["b"]["pimler"]
            if len(a) != len(b) or len(a) != f["pim"]:
                self.h("E01", f["ad"], f"pim sayısı tutmuyor: a {len(a)}, b {len(b)}, tanım {f['pim']}")
                continue
            m = re.fullmatch(r"(\d+)x(\d+)", f["dizilis"])
            if not m or int(m[1]) * int(m[2]) != f["pim"]:
                self.h("E01", f["ad"], f"diziliş {f['dizilis']} ile {f['pim']} pim uyuşmuyor")
            for x, y in zip(a, b):
                if x["no"] != y["no"] or x["hat"] != y["hat"]:
                    self.h("E01", f["ad"], f"pim {x['no']}: a “{x['hat']}”, b “{y['hat']}” (no {y['no']})")
                elif TERS.get(x["yon"]) != y["yon"]:
                    self.h("E01", f["ad"], f"pim {x['no']} {x['hat']}: yön {x['yon']} / {y['yon']}")
                elif x["awg"] != y["awg"]:
                    self.h("E01", f["ad"], f"pim {x['no']} {x['hat']}: kesit {x['awg']} / {y['awg']}")
            for uc in "ab":
                if f[uc]["kart"] in self.n["kartlar"] or f[uc]["kart"] == "PI":
                    continue
                if not f[uc]["kart"]:
                    self.h("E01", f["ad"], "karşı ucu yok")

    def ayrilan_ve_telsiz(self):
        """kartta: yalnız telsiz (BOS) gözde. ayrilir: her tel, adı yazılı fişin aynı hatlı gözünden çıkar ve o gözün akımına sayılmıştır."""
        fis = {f["ad"]: f for f in self.n["fisler"]}
        for f in self.n["fisler"]:
            for uc in "ab":
                for p in f[uc]["pimler"]:
                    if p.get("kartta") and p["hat"] != "BOS":
                        self.h("E01", f["ad"], f"pim {p['no']}: hem tel ({p['hat']}) hem telsiz göz (kartta {p['kartta']})")
                ay = f[uc].get("ayrilir")
                if not ay:
                    continue
                ana = {p["no"]: p for p in fis.get(ay["fis"], {uc: {"pimler": []}})[uc]["pimler"]}
                if len(ay["pim"]) != len(f[uc]["pimler"]):
                    self.h("E01", f["ad"], f"{len(f[uc]['pimler'])} tel, {len(ay['pim'])} göz")
                for p, no in zip(f[uc]["pimler"], ay["pim"]):
                    q = ana.get(no)
                    if not q or q["hat"] != p["hat"]:
                        self.h("E01", f["ad"], f"pim {p['no']} {p['hat']}: {ay['fis']}-{no} {q['hat'] if q else 'yok'}")
                    elif p["i_max"] + sum(y["i_max"] for y in self.n["yukler"] if y.get("fis") == ay["fis"] and y["ag"] == p["hat"]) > q["i_max"] + 1e-9:
                        self.h("E02", ay["fis"], f"pim {no} {q['hat']}: {f['ad']} ile birlikte bildirilen {q['i_max']} A yetmiyor")

    def ortak_fis(self):
        """ortak: birkaç kablo tek kabukta. Gözler çakışmaz, kabuk tam dolar; kart ve aile aynıdır. self.ortak: {(kart, soket): {göz: (kablo, pim)}}"""
        self.ortak, tanim = {}, {}
        for f in self.n["fisler"]:
            for uc in "ab":
                o = f[uc].get("ortak")
                if not o:
                    continue
                k, t = (f[uc]["kart"], o["soket"]), (f["aile"], o["pim"], f["takma"])
                if tanim.setdefault(k, (f["ad"], t))[1] != t:
                    self.h("E01", f["ad"], f"{k[0]} {k[1]}: aile, pim sayısı ya da takma {tanim[k][0]} ile aynı değil")
                if len(o["goz"]) != len(f[uc]["pimler"]):
                    self.h("E01", f["ad"], f"{len(f[uc]['pimler'])} tel, {len(o['goz'])} göz")
                g = self.ortak.setdefault(k, {})
                for p, no in zip(f[uc]["pimler"], o["goz"]):
                    if no in g:
                        self.h("E01", f["ad"], f"{k[1]}-{no} hem {g[no][0]} hem {f['ad']} telinde")
                    g[no] = (f["ad"], p)
        for (kart, soket), g in self.ortak.items():
            ad, (_, pim, _) = tanim[kart, soket]
            if set(g) != set(range(1, pim + 1)):
                self.h("E01", ad, f"{kart} {soket}: {pim} gözün tamı dolmuyor ya da olmayan göz var")

    def kabuk(self):
        """Fiş kabuğu çifti sayısı: ortak fişteki kablolar o uçta tek kabuktur. Dönüş: (kablo, kart ucundaki kabuk)."""
        kol = sum(1 for f in self.n["fisler"] if f["a"].get("ayrilir") and f["aile"] != "lehim")
        return len(self.n["fisler"]), len(self.n["fisler"]) - kol - sum(len({q[0] for q in g.values()}) - 1 for g in self.ortak.values())

    def akim_kesit(self):
        for f in self.n["fisler"]:
            aile = self.n["aileler"][f["aile"]]
            sinir = aile["pim_A"] * self.k["pim_pay"]
            for p in f["a"]["pimler"]:
                if p["hat"] == "BOS":
                    continue
                if p["i_max"] > sinir + 1e-9:
                    self.h("E02", f["ad"], f"pim {p['no']} {p['hat']}: {p['i_max']:.2f} A > {sinir:.2f} A (pim sınırının %80’i)")
                if f["kablo"] and p["awg"]:
                    t = AMP_SIL if f["kablo"]["tur"] == "silikon" else AMP
                    izin = t.get(p["awg"], AMP.get(p["awg"], 0)) * (1.0 if f["sinif"] == "sasi" else DEMET)
                    if p["i_max"] > izin:
                        self.h("E03", f["ad"], f"pim {p['no']} {p['hat']}: {p['i_max']:.2f} A, {p['awg']} AWG en çok {izin:.1f} A")
            # bildirilen akım, arkadaki yüklerin toplamını karşılıyor mu?
            for hat in {p["hat"] for p in f["a"]["pimler"] if p["yon"] in "cg" and p["i_max"] >= .05}:
                bild = sum(p["i_max"] for p in self.pimler(f, hat))
                yuk = sum(y["i_max"] for y in self.n["yukler"] if y.get("fis") == f["ad"] and y["ag"] == hat)
                if self.besleme(f, hat):
                    yuk = max(yuk, self.talep_disari(hat, "i_max", f["a"]["kart"]))
                if bild + 0.011 < yuk:
                    self.h("E02", f["ad"], f"{hat}: bildirilen {bild:.2f} A, hesaplanan yük {yuk:.2f} A")
            # dönüş yolu: güç dönüşü en az gidiş kadar
            if f["ad"] not in ("X5", "PORT_FIS") and f["sinif"] != "sasi" and f["aile"] != "gpio40":
                git = sum(p["i_max"] for p in f["a"]["pimler"] if p["yon"] == "c" and p["hat"][:2] in ("V5", "V6", "VB", "V3") and p["hat"] != "V3_ANA")
                don = sum(p["i_max"] for p in f["a"]["pimler"] if p["yon"] == "p")
                if git > don + .3:
                    self.h("E02", f["ad"], f"dönüş pimleri {don:.2f} A, gidiş {git:.2f} A")

    def besleme(self, f, hat):
        """Fiş, hattın tamamını mı taşıyor (tek besleyici)? Aynı hat birden çok fişe dağılıyorsa hayır."""
        ayni = [g for g in self.n["fisler"] if any(p["hat"] == hat for p in g["a"]["pimler"])]
        saha = [g for g in ayni if g["sinif"] == "saha"]
        return f in saha and len(saha) == 1 and self.pimler(f, hat)[0]["yon"] == "c"

    def pil_dengesi(self):
        """Pil fişi: bütün yükler dururken en kötü + sürerken (motor sürekli + olağan elektronik)."""
        esc = next(y for y in self.n["yukler"] if y["ag"] == "ESC_P")
        ev, evt = self.talep("EV_F"), self.talep("EV_F", "i_tip")
        self.pil = {"duran": ev + 1.0, "suren": esc["i_max"] + evt, "kuramsal": esc["i_max"] + ev, "ev": ev, "ev_tip": evt}
        bat = self.pimler(self.fis["J_BAT"], "BAT_P")[0]["i_max"]
        gerek = max(self.pil["duran"], self.pil["suren"])
        if bat + .05 < gerek:
            self.h("E02", "J_BAT", f"bildirilen {bat} A < {gerek:.1f} A")
        pim = self.n["aileler"][self.fis["J_BAT"]["aile"]]["pim_A"]
        if self.pil["kuramsal"] > pim:
            self.h("E02", "J_BAT", f"kuramsal toplam {self.pil['kuramsal']:.1f} A pim sınırını ({pim} A) aşıyor")
        elif self.pil["kuramsal"] > pim * self.k["pim_pay"]:
            self.u("U02", "J_BAT", f"motor sürekli + bütün elektronik en kötü aynı anda {self.pil['kuramsal']:.1f} A: pim sınırının "
                                   f"%{100 * self.pil['kuramsal'] / pim:.0f}’i. Süren araçta LED tam beyaz yapılmamalı")

    def gerilim_dusumu(self):
        """İki koşul: sürekli en kötü (servo kilidi yok, LED tam beyaz, 11,1 V) ≤ %3; anlık (servolar kilitli, 9,9 V) ≤ %6."""
        self.anlik = {}
        for self.kip, self.vpil, sinir, hedef in (("i_sur", self.k["v_nom"], self.k["dusum_sinir"], self.dusum),
                                                  ("i_max", self.k["v_min"], self.k["dusum_anlik"], self.anlik)):
            self._dusum_sinir, self._dusum_hedef = sinir, hedef
            self._gerilim_dusumu()
        self.kip, self.vpil = "i_max", None

    def _gerilim_dusumu(self):
        for e in self.n["elemanlar"]:
            if e["tur"] == "regulator":
                ag = e["a"]
            else:
                continue
            self._yol(ag, e["ad"])
        for y in self.n["yukler"]:
            self._yol(y["ag"], y["ad"], y.get("fis"), y[self.kip])

    def _yol(self, ag, ad, son_fis=None, son_i=0.0):
        """Kaynaktan (pil ya da düşürücü) bu hatta kadar toplam düşüm."""
        v = self.v_ag(ag)
        top, ayr, gor = 0.0, [], set()
        if son_fis and self.fis[son_fis]["sinif"] != "saha":
            d = self._fis_dusum(self.fis[son_fis], ag, son_i)
            top += d
            ayr.append((son_fis, d))
        while ag not in gor:
            gor.add(ag)
            i = self.talep_disari(ag, self.kip)
            for f in self.n["fisler"]:
                if f["sinif"] == "saha" and any(p["hat"] == ag for p in f["a"]["pimler"]) and f["ad"] != "X0" and self.besleme(f, ag):
                    d = self._fis_dusum(f, ag, i)
                    top += d
                    ayr.append((f["ad"], d))
            if ag == "VBAT" and ad != "U_6S" and not any(e["ad"] == ad and e["kart"] == "GUC" for e in self.n["elemanlar"]):
                d = self._fis_dusum(self.fis["X0"], ag, self.talep_disari("VBAT", self.kip, "GUC"))
                top += d
                ayr.append(("X0", d))
            ust = [e for e in self.el_b[ag] if e["tur"] != "yildiz"]
            if not ust or ust[0]["tur"] == "regulator":
                break
            e = ust[0]
            i = self.talep(e["b"], self.kip)
            if e["b"] in ("BAT_F", "P_ANA"):                                  # motor ve bütün elektronik aynı anda en kötü sayılmaz
                esc = self.talep("ESC_P", self.kip)
                i = max(i - esc + 1, esc + self.talep("EV_F", "i_tip"))
            d = i * e.get("r_mohm", 0) / 1000
            top += d
            if d > .001:
                ayr.append((e["ad"], d))
            ag = e["a"]
        self._dusum_hedef[ad] = (top, top / v, ayr)
        if top / v > self._dusum_sinir:
            self.h("E04", ad, f"gerilim düşümü {1000 * top:.0f} mV = %{100 * top / v:.1f} (sınır %{100 * self._dusum_sinir:.0f}, {'sürekli' if self.kip == 'i_sur' else 'anlık'}): "
                   + ", ".join(f"{a} {1000 * d:.0f} mV" for a, d in ayr))

    def _fis_dusum(self, f, ag, i):
        gp, gn = self.pimler(f, ag), [p for p in f["a"]["pimler"] if p["yon"] == "p" and p["hat"] != "SGND"]
        if not gp:
            return 0.0
        rc = self.n["aileler"][f["aile"]]["kontak_mohm"] * f["temas"]
        L = self.kablo_boy(f) / 100
        r = rc / len(gp) + rc / max(1, len(gn))
        if f["kablo"]:
            r += L * (RHO[gp[0]["awg"]] / len(gp) + (RHO[gn[0]["awg"]] / len(gn) if gn else RHO[gp[0]["awg"]]))
        return i * r / 1000

    def karisma(self):
        """Aynı kartta aynı aile + pim sayısı + diziliş + anahtar: ya aynı pin düzeni ya hata."""
        g, self.ozdes = defaultdict(list), set()
        for (kart, soket), q in self.ortak.items():                           # ortak fiş karta tek fiş olarak takılır
            f = self.fis[next(iter(q.values()))[0]]
            if f["takma"] != "dis":
                p = [q[i][1] for i in sorted(q)]
                g[(kart, f["aile"], f"1x{len(p)}", "")].append(({**f, "ad": soket, "a": {**f["a"], "kart": kart, "pimler": p}}, "a"))
        for f in self.n["fisler"]:
            for uc in "ab":
                if f[uc].get("ortak") or f[uc].get("ayrilir"):                # kolun kart ucunda fişi yok: karıştırılamaz
                    continue
                if f[uc]["kart"] in self.n["kartlar"] and f["takma"] != "dis":
                    g[(f[uc]["kart"], f["aile"], f["dizilis"], f.get("anahtar", ""))].append((f, uc))
        for (kart, aile, diz, _), l in g.items():
            if len(l) < 2 or aile == "lehim":
                continue
            ilk = None
            for f, uc in l:
                duzen = [self._islev(p) for p in f[uc]["pimler"]]
                if ilk is None:
                    ilk = (f["ad"], duzen)
                elif aile == "xt60":                                          # erkek (giriş) ile dişi (çıkış) birbirine takılamaz
                    if l[0][1] == uc:
                        self.h("E05", f["ad"], f"{kart}: {l[0][0]['ad']} ile aynı cins XT60")
                elif duzen != ilk[1]:
                    self.h("E05", f["ad"], f"{kart} kartında {ilk[0]} ile aynı fiş ({aile} {diz}), pin düzeni farklı")
                else:                                                         # yer değişirse bir şey yanmaz ama yanlış modüle gider
                    es = next(x for x, _ in l if x["ad"] == ilk[0])
                    if {p["hat"] for p in es["a"]["pimler"]} == {p["hat"] for p in f["a"]["pimler"]}:
                        continue
                    if f["sinif"] == "saha" and not f.get("karisabilir"):
                        self.h("E05", f["ad"], f"{kart} kartında {ilk[0]} ile yer değiştirebilir (aynı anahtar); farklı anahtar ver ya da gerekçe yaz")
                    elif f["sinif"] != "saha":
                        self.ozdes |= {ilk[0], f["ad"]}

        et = {ad: self.fis[ad].get("etiket") for ad in self.ozdes}
        self.ozdes = {ad for ad, t in et.items() if not t or list(et.values()).count(t) > 1}     # etiketsiz ya da etiketi aynı
        if self.ozdes:
            self.u("U05", "modül içi", f"{len(self.ozdes)} fiş kardeşiyle özdeş (zarar vermez, kanal karışır): etiketle: " + ", ".join(sorted(self.ozdes)))

    @staticmethod
    def _islev(p):
        t = p.get("islev", p["hat"])
        if p["yon"] == "p":
            return "GND"
        for on in ("VBAT", "V5", "V6", "V3"):
            if t.startswith(on):
                return on
        if t.startswith(("LID", "NTC")) or t.endswith("_PWM"):
            return "SINYAL"
        return t

    def pil_sigorta(self):
        """Pilden sigorta geçmeden ulaşılan hat, pilin kendi fişi dışında hiçbir fişe çıkamaz."""
        gor, kuy = set(PIL), list(PIL)
        while kuy:
            ag = kuy.pop()
            for e in self.el_a[ag]:
                if e["tur"] in ("sigorta", "regulator", "yildiz") or e["b"] in gor:
                    continue
                gor.add(e["b"])
                kuy.append(e["b"])
        self.sigortasiz = gor
        for f in self.n["fisler"]:
            if f["a"]["kart"] == "PIL":
                continue
            for p in f["a"]["pimler"]:
                if p["hat"] in gor:
                    self.h("E06", f["ad"], f"pim {p['no']} {p['hat']}: pil hattı sigortasız")
        # denge hatları: kaynakta sigorta zorunlu
        for b in ("BAL_BP", "BAL_B2", "BAL_B1", "BAL_BN"):
            if any(b == p["hat"] for f in self.n["fisler"] for p in f["a"]["pimler"]) and not any(e["tur"] == "sigorta" for e in self.el_b[b]):
                self.h("E06", b, "denge hattında sigorta yok")

    def sigorta(self):
        for e in self.n["elemanlar"]:
            if e["tur"] == "regulator":
                i = self.talep(e["b"])
                if i > e["A"] * self.k["regulator_pay"] + .005:
                    self.h("E11", e["ad"], f"yük {i:.2f} A, düşürücü {e['A']} A (sınır %90)")
            if e["tur"] != "sigorta":
                continue
            i = max(self.talep(e["b"]), 0)
            if e["ad"] == "F0":
                i = max(self.pil["duran"], self.pil["suren"])
            if e["b"] == "CHG_F":
                i = self.k["sarj_A"]
            if i > e["A"]:
                self.h("E10", e["ad"], f"yük {i:.2f} A, sigorta {e['A']} A")
            for f in self.n["fisler"]:                                       # arkasındaki kablo ve pimler sigortadan dayanıklı mı?
                gor = self._arka(e["b"])
                for hat in gor & {p["hat"] for p in f["a"]["pimler"]}:
                    ps = self.pimler(f, hat)
                    pim = self.n["aileler"][f["aile"]]["pim_A"] * len(ps)
                    if e["A"] > pim * 1.35:                                   # sigorta anma akımının ≈ 1,35 katında dakikalar içinde atar
                        self.h("E10", e["ad"], f"{f['ad']} {hat}: {e['A']} A sigorta, pimler {pim:.0f} A")
                    if f["kablo"] and ps[0]["awg"]:
                        t = AMP_SIL if f["kablo"]["tur"] == "silikon" else AMP
                        izin = sum(t.get(p["awg"], AMP.get(p["awg"], 0)) for p in ps)
                        if e["A"] > izin + 1e-9:
                            self.h("E10", e["ad"], f"{f['ad']} {hat}: {e['A']} A sigorta, kablo {izin:.1f} A")
            ust = self._ust_sigorta(e["a"])
            if ust and ust["A"] < e["A"] * self.k["sigorta_secicilik"]:
                self.h("E10", e["ad"], f"seçicilik: üstteki {ust['ad']} {ust['A']} A, bu {e['A']} A (oran < {self.k['sigorta_secicilik']})")

    def _arka(self, ag):
        gor, kuy = {ag}, [ag]
        while kuy:
            for e in self.el_a[kuy.pop()]:
                if e["tur"] in ("anahtar", "sont") and e["b"] not in gor:
                    gor.add(e["b"])
                    kuy.append(e["b"])
        return gor

    def _ust_sigorta(self, ag):
        for _ in range(12):
            ust = [e for e in self.el_b[ag] if e["tur"] != "yildiz"]
            if not ust or ust[0]["tur"] == "regulator":
                return None                                                   # düşürücünün akım sınırı araya girer
            if ust[0]["tur"] == "sigorta":
                return ust[0]
            ag = ust[0]["a"]
        return None

    def can(self):
        c = self.n["can"]
        s, uc = c["sira"], [c["sira"][0], c["sira"][-1]]
        if sorted(c["sonlandirma"]) != sorted(uc):
            self.h("E07", "CAN", f"sonlandırma {c['sonlandirma']}; hat uçları {uc}")
        if c["ohm"] != 120:
            self.h("E07", "CAN", f"sonlandırma {c['ohm']} Ω")
        for x, y in zip(s, s[1:]):
            for h in ("CANH", "CANL"):
                if not any({f["a"]["kart"], f["b"]["kart"]} == {x, y} and self.pimler(f, h) for f in self.n["fisler"]):
                    self.h("E07", "CAN", f"{x} – {y} arasında {h} yok")
        dal = [f["ad"] for f in self.n["fisler"] if self.pimler(f, "CANH")]
        if len(dal) != len(s) - 1:
            self.h("E07", "CAN", f"hat topolojisi değil: CAN taşıyan fişler {dal}")
        no = [self.n["kartlar"][k]["can_dugum"] for k in s]
        if sorted(no) != [1, 2, 3]:
            self.h("E07", "CAN", f"düğüm numaraları {no}")

    def toprak(self):
        """Her kart ve aygıt, dönüş hatlarıyla GÜÇ KARTI'ndaki yıldıza ulaşmalı; motor akımı X0'dan geçmemeli."""
        kom, yild = defaultdict(set), {e["b"] for e in self.n["elemanlar"] if e["tur"] == "yildiz"} | {"BAT_N"}
        hepsi = set()
        for f in self.n["fisler"]:
            a, b = f["a"]["kart"], f["b"]["kart"]
            hepsi |= {a, b}
            if any(p["yon"] == "p" and (p["hat"] in TOPRAK) for p in f["a"]["pimler"]):
                kom[a].add(b)
                kom[b].add(a)
        gor, kuy = {"GUC"}, ["GUC"]
        while kuy:
            for x in kom[kuy.pop()] - gor:
                gor.add(x)
                kuy.append(x)
        haric = {"MOTOR", "HOPARLOR"}                                  # faz / köprü yükleri
        for x in sorted(hepsi - gor - haric):
            self.h("E08", x, "toprak dönüşü yok")
        for h in ("GND", "ESC_N", "CHG_N", "SGND"):
            if h not in yild:
                self.h("E08", h, "GÜÇ KARTI yıldızına bağlı değil")
        for f in self.n["fisler"]:
            if f["ad"] == "X0" and (self.pimler(f, "ESC_N") or self.pimler(f, "ESC_P")):
                self.h("E08", "X0", "motor akımı X0’dan geçiyor")
        for e in self.n["elemanlar"]:
            if e["tur"] == "yildiz" and e["b"] == "ESC_SG" and e["r_mohm"] < 5000:
                self.h("E08", "ESC_SG", "ESC sinyal toprağı dirençsiz: motor dönüşü sinyal telinden akabilir")
        for p in self.fis["J_ESCS"]["a"]["pimler"]:
            if p["hat"] == "ESC_BEC" and p["yon"] != "-":
                self.h("E08", "J_ESCS", "ESC’nin BEC artısı bağlı: iki 5–6 V kaynağı paralel")

    def pinler(self):
        """ESP32 (ANA KART) ve Pi pinleri: çakışma yok, pinler.h ile aynı; I2C adresleri; araç profili ve opsiyon anahtarları."""
        for ad, liste, yasak in (("ESP32 GPIO", self.n["esp_pin"], {0, 3, 19, 20, 26, 45, 46, 43, 44}), ("Pi GPIO", self.n["pi_pin"], {0, 1})):
            ters = defaultdict(list)
            for hat, no in liste.items():
                ters[no].append(hat)
            for no, l in ters.items():
                if len(l) > 1:
                    self.h("E09", f"{ad} {no}", "çakışma: " + ", ".join(l))
                if no in yasak and (ad, no, l) != ("ESP32 GPIO", 3, ["ESTOP"]):      # GPIO 3: JTAG kaynağını seçen açılış ucu, eFuse yazılmadıkça okunmaz; yalnız düğmenin durumunu ekrana taşır, kesme donanımdadır (fiziki-ekler.md § 1)
                    self.h("E09", f"{ad} {no}", f"{l[0]}: ayrılmış pin")
        if self.pinler_h:
            govde = re.search(r"defined\(ZONE_M\)(.*?)#elif", self.pinler_h, re.S)[1]
            pin = dict(re.findall(r"#define PIN_(\w+)\s+(-?\d+)", self.pinler_h.split("#if")[0] + govde))
            for hat, no in self.n["esp_pin"].items():
                if pin.get(hat) != str(no):
                    self.h("E16", "pinler.h", f"PIN_{hat} = {pin.get(hat)}; netlist {no}")
        if any(self.pimler(f, "V5_PI40") for f in self.n["fisler"]):
            for hat in self.n["pi_pin"]:
                if not any(self.pimler(f, hat) for f in self.n["fisler"]):
                    self.h("E09", "K_SES", f"{hat} hiçbir fişte yok")
        for yol, l in self.n["i2c"].items():
            if len(set(l.values())) != len(l):
                self.h("E09", f"I2C {yol}", f"adres çakışması {l}")
        if self.cfg:
            c = self.cfg
            sont = next(e for e in self.n["elemanlar"] if e["tur"] == "sont")
            if abs(c.get("shunt_ohm", 0) * 1000 - sont["r_mohm"]) > 1e-9:
                self.h("E16", "zifyr.json", f"shunt_ohm {c.get('shunt_ohm')}; netlist {sont['r_mohm']} mΩ")
            if c["can"]["charge"].get("current_sign") != -1:
                self.h("E16", "zifyr.json", "can.charge.current_sign −1 olmalı (IN+ pil tarafında)")
        for ad, ops in self.opsiyonlar.items():
            if ad == "moduller.json":                          # modelin anahtarları netlist ile birebir aynı
                if ops != self.n_opsiyon:
                    self.h("E16", ad, f"opsiyon {ops}; netlist {self.n_opsiyon}")
                continue
            # araç profili: takılı parça hesapta ve modelde de olmalı; netlist'te hazır olup araca takılmamış parça hata değil
            if fazla := sorted(k for k, v in ops.items() if v and not self.n_opsiyon.get(k)):
                self.h("E16", ad, f"araçta açık, netlist'te kapalı ya da yok: {', '.join(fazla)}")
            if fark := sorted(set(ops) ^ set(self.n_opsiyon)):
                self.h("E16", ad, f"opsiyon adı iki dosyada birden yok: {', '.join(fark)}")

    def denge(self):
        """Denge ve şarj pimlerinin komşuluğu: kısa devrede en çok 2 hücre; sinyal pimine komşu değil. Canlı uç dişi."""
        kad = {"CHG_P": 3, "BAL_BP": 3, "BAL_B2": 2, "BAL_B1": 1, "BAL_BN": 0, "CHG_N": 0, "VBAT": 3, "GND": 0, "SGND": 0, "BOS": None,
               "CELL_BP": 3, "CELL_B2": 2, "CELL_B1": 1, "CELL_BN": 0}
        for ad in ("X0", "X5", "J_BAL", "PORT_FIS"):
            f = self.fis[ad]
            r, c = map(int, f["dizilis"].split("x"))
            hat = {p["no"]: p["hat"] for p in f["a"]["pimler"]}
            for no in hat:
                sat, sut = divmod(no - 1, c)
                for s2, u2 in ((sat, sut + 1), (sat + 1, sut)):
                    if s2 >= r or u2 >= c:
                        continue
                    x, y = hat[no], hat[s2 * c + u2 + 1]
                    if not any(t.startswith(("CHG_P", "CHG_N", "BAL", "CELL")) and t != "CHG_PRESENT_N" for t in (x, y)):
                        if "VBAT" in (x, y) and {x, y} - {"VBAT", "GND"}:
                            self.h("E12", ad, f"VBAT yanında sinyal: {x} – {y}")
                        continue
                    if "BOS" in (x, y):
                        continue
                    if x not in kad or y not in kad:
                        self.h("E12", ad, f"şarj / denge pimi yanında sinyal: {x} – {y}")
                    elif abs(kad[x] - kad[y]) > (1 if ad != "X0" else 2):
                        self.h("E12", ad, f"komşu pimler arasında {abs(kad[x] - kad[y])} hücre: {x} – {y}")
        for f in self.n["fisler"]:
            if f["ad"] in ("X0", "J_BAT", "J_ESC", "J_BAL") and not f["canli_uc"].endswith("disi"):
                self.h("E13", f["ad"], "pil gerilimi taşıyan yarı dişi / korumalı değil")
        for ad, uc in (("PORT_FIS", "a"), ("X5", "a"), ("X0", "a")):
            if not self.pimler(self.fis[ad], "CHG_PRESENT_N", uc):
                self.h("E12", ad, "CHG_PRESENT_N yok: şarjda sürüş kilidi donanımdan çalışmaz")
        if not any(e["tur"] == "anahtar" and e["b"] == "CHG_P" for e in self.el_b["CHG_P"]):
            self.h("E12", "CHG_P", "port pimi anahtarsız: kapak altında sürekli pil gerilimi")
        s = next(e for e in self.n["elemanlar"] if e["tur"] == "sont")
        if "CHG_F" not in self._tum_arka(s["b"]):
            self.h("E12", "RS1", "şarj akımı şönte girmiyor")

    def _tum_arka(self, ag):
        gor, kuy = {ag}, [ag]
        while kuy:
            for e in self.el_a[kuy.pop()]:
                if e["b"] not in gor and e["tur"] != "yildiz":
                    gor.add(e["b"])
                    kuy.append(e["b"])
        return gor

    def ozet_saha(self):
        s = [f for f in self.n["fisler"] if f["sinif"] == "saha" and f["kablo"]]
        self.saha = (len(s), sum(self.kablo_boy(f) for f in s))
        if self.saha[0] > 12:
            self.u("U01", "saha", f"{self.saha[0]} saha kablosu (hedef ≤ 12)")
        if self.saha[1] > 230:                                    # 220 idi; X6 fanın, X7 kaputun eski modül içi kablosunu da sayıyor (+15 cm), toplam kablo kısaldı
            self.u("U01", "saha", f"toplam {self.saha[1]:.0f} cm (hedef ≤ 230)" + ("" if self.boy else ", tahminî boylarla"))

        # şasi: üç motor fazı ayrı ayrı / tek demet
        c = [f for f in self.n["fisler"] if f["sinif"] == "sasi" and f["kablo"]]
        faz = sorted(self.kablo_boy(f) for f in c if f["ad"].startswith("M_"))
        cm = sum(self.kablo_boy(f) for f in c)
        self.sasi = {"ayri": (len(c), cm), "demet": (len(c) - len(faz) + 1, cm - sum(faz[:-1]))}
        for f in self.n["fisler"]:
            if self.boy_eski(f):
                self.u("U06", f["ad"], f"modelde {self.boy[f['ad']]:g} cm, en az {f['model_en_az_cm']} cm gerekir; hesapta {f['kablo']['boy_cm']} cm (T) alındı")

    def calistir(self):
        self.pil_dengesi()
        for k in (self.es_uclar, self.ayrilan_ve_telsiz, self.ortak_fis, self.akim_kesit, self.gerilim_dusumu, self.karisma, self.pil_sigorta, self.sigorta,
                  self.can, self.toprak, self.pinler, self.denge, self.ozet_saha):
            k()
        return self


def denetle(n=None, boylar=None, config=None, **k):
    return Denetim(n or yukle(), boylar, config, **k).calistir()


def cevre():
    """Karşılaştırılan öteki dosyalar: araç profili (config.json üstüne yazmışsa o), pinler.h, opsiyon anahtarlarının öbür iki kopyası."""
    oku = lambda y: json.loads(y.read_text(encoding="utf-8")) if y.exists() else {}    # noqa: E731
    cfg = {**oku(PROFIL), **oku(CONFIG)}
    ops = {ad: d["opsiyon"] for ad, d in (("zifyr.json", cfg), ("moduller.json", oku(MODULLER))) if "opsiyon" in d}
    if "zifyr.json" in ops:                                                             # bu iki parçanın anahtarı yazılımda başka yerde durur
        isi = (cfg.get("koruma") or {}).get("isi") or {}
        ops["zifyr.json"] = {**ops["zifyr.json"], "isi": any(bool(c.get("takili")) for c in isi.values()), "ir_alici": bool((cfg.get("kapisma") or {}).get("ir_alici"))}
    return {"config": cfg or None, "pinler_h": PINLER.read_text(encoding="utf-8") if PINLER.exists() else None, "opsiyonlar": ops}


# --- fisler.md tabloları -----------------------------------------------------
def ops_ad(f):
    o = f.get("opsiyon")
    return "" if not o else " (ops. " + ", ".join(f"`{k}`" for k in ([o] if isinstance(o, str) else o)) + ")"


def tablo(d):
    n, o = d.n, []
    o.append("### Fişler\n")
    o.append("| Ad | a → b | Aile, diziliş, anahtar | Gövde G × D × takılı Y (mm) | Kuvvet (N) | Kablo demeti Ø (mm) | Bükülme (mm) | Boy (cm) | En yüksek pim akımı |")
    o.append("|---|---|---|---|---|---|---|---|---|")
    sira = {"saha": 0, "sasi": 1, "modul": 2}
    for f in sorted(n["fisler"], key=lambda f: sira[f["sinif"]]):
        a, k = n["aileler"][f["aile"]], f["kablo"]
        p = max((p for p in f["a"]["pimler"]), key=lambda p: p["i_max"])
        g = f["govde_mm"]
        boy = "–" if not k else f"{d.kablo_boy(f):g}" + ("" if f["ad"] in d.boy and not d.boy_eski(f) else " (T)")
        o.append(f"| **{f['ad']}**{ops_ad(f)} | {f['a']['kart']} → {f['b']['kart']} | {f['aile']} {f['dizilis']}{' ' + f['anahtar'] if f['anahtar'] else ''} | {g[0]:g} × {g[1]:g} × {g[2]:g} | {a['kuvvet_N']} "
                 f"| {k['demet_cap_mm'] if k else '–'} | {k['bukulme_mm'] if k else '–'} | {boy} | {p['i_max']:.2f} A / {a['pim_A']:g} A (%{100 * p['i_max'] / a['pim_A']:.0f}) |")
    for ad, y in n.get("yapilar", {}).items():
        o.append(f"\n### Yapı `{ad}`{' (olağan kurulum)' if y['acik'] else ' (kapalı)'}\n")
        o.append(f"{y['not']} Düşenler: {', '.join(f'`{x}`' for x in y['cikar'])}. Gelenler:\n")
        o.append("| Fiş | a → b | Aile, diziliş, anahtar | Boy (cm) | Pimler |")
        o.append("|---|---|---|---|---|")
        for f in y["fisler"]:
            ps = " · ".join(f"{p['no']} `{p['hat']}`" + (f" ({p['i_max']:g} A)" if p["i_max"] >= .05 else "") for p in f["a"]["pimler"] if p["hat"] != "BOS")
            o.append(f"| **{f['ad']}** | {f['a']['kart']} → {f['b']['kart']} | {f['aile']} {f['dizilis']} {f['anahtar']} | {f['kablo']['boy_cm'] if f['kablo'] else '–'}{' (T)' if f['kablo'] else ''} | {ps} |")
    if d.ortak:
        o.append("\n### Ortak fişler\n")
        o.append("Birkaç kablo kart ucunda tek fişi paylaşır; öbür uçları ayrıdır. Göz: fişin 1. gözünden başlayarak.\n")
        o.append("| Kart, soket | Göz sayısı | Kablo | Gözler ve hatlar |")
        o.append("|---|---|---|---|")
        for (kart, soket), g in d.ortak.items():
            for ad in dict.fromkeys(g[i][0] for i in sorted(g)):
                o.append(f"| {kart} `{soket}` | {len(g)} | **{ad}** | " + " · ".join(f"{i} `{g[i][1]['hat']}`" for i in sorted(g) if g[i][0] == ad) + " |")
    o.append("\n### Etiketler (özdeş fişler)\n")
    o.append("Aynı kartta birbirine takılabilen fişler. Metin kablonun **iki ucuna** ve kart başlığının yanına aynen yazılır; yanlış takılırsa bir şey yanmaz, kanal karışır.\n")
    o.append("| Kart | Etiket metni | Gider |")
    o.append("|---|---|---|")
    for f in n["fisler"]:
        if f.get("etiket"):
            o.append(f"| {f['a']['kart']} | `{f['etiket']}`{ops_ad(f)} | {f['b']['kart']} |")
    o.append("\n### Pim düzenleri (saha ve şasi fişleri)\n")
    o.append("Çift sıralı fişte ilk yarı üst sıradır (1…n/2), ikinci yarı alt sıra. Parantez: AWG, en yüksek akım.\n")
    o.append("| Fiş | Pimler |")
    o.append("|---|---|")
    for f in n["fisler"]:
        if f["sinif"] == "modul":
            continue
        ps = " · ".join(f"{p['no']} `{p['hat']}`" + (f" ({p['awg']}, {p['i_max']:g} A)" if p["awg"] and p["i_max"] >= .05 else "") for p in f["a"]["pimler"])
        o.append(f"| {f['ad']} | {ps} |")
    o.append("\n### Aileler\n")
    o.append("| Aile | Parça | Pim sınırı (denetimde) | Kaynak notu | Doğrulandı |")
    o.append("|---|---|---|---|---|")
    for ad, a in n["aileler"].items():
        o.append(f"| `{ad}` {a['ad']} | {a['a_parca']} ↔ {a['b_parca']} | {a['pim_A']:g} A × 0,8 | {a['pim_not']} | {a['dogrulandi']} |")
    o.append("\n### Kart ölçüleri\n")
    o.append("| Kart | Ölçü (mm) | Üst / alt boşluk (mm) | Katman, bakır (oz) | Vida |")
    o.append("|---|---|---|---|---|")
    for ad, k in n["kartlar"].items():
        m = k["olcu_mm"]
        o.append(f"| `{ad}` {k['ad']} | {m[0]} × {m[1]} × {m[2]:g} | {k['ust_mm']} / {k['alt_mm']} | {k['katman']}, {k['bakir_oz']} | {k['vida']} |")
    return "\n".join(o)


def tablo_yaz(d, yol=FISLER):
    bas, son = "<!-- TABLO:BAS (denetim.py --tablo üretir, elle değiştirme) -->", "<!-- TABLO:SON -->"
    t = yol.read_text(encoding="utf-8")
    on, kalan = t.split(bas)
    yol.write_text(on + bas + "\n" + tablo(d) + "\n" + son + kalan.split(son)[1], encoding="utf-8")


def main(arg):
    boy = gercek_boylar()
    ac = "hepsi" if "--hepsi" in arg else arg[arg.index("--ac") + 1].split(",") if "--ac" in arg else None
    yapi = arg[arg.index("--yapi") + 1].split(",") if "--yapi" in arg else None
    yapi = [] if yapi == ["eski"] else yapi
    d = denetle(boylar=boy, ac=ac, yapi=yapi, **cevre())
    print("Sürüm: " + (", ".join(k for k, v in d.n["opsiyon"].items() if v) or "başlangıç (opsiyonların hepsi kapalı)") + f"; yapı: {', '.join(yapi if yapi is not None else [k for k, y in yukle()['yapilar'].items() if y['acik']]) or 'eski (üç kablo)'}")
    if "--tablo" in arg:
        tablo_yaz(denetle(boylar=boy, ac="hepsi"))
        BOYLAR.write_text(json.dumps(boy, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("fisler.md tabloları yenilendi")
    print(f"{len(d.n['fisler'])} kablo ve geçme, {d.kabuk()[1]} fiş çifti, {sum(f['pim'] for f in d.n['fisler'])} pim, {len(d.n['elemanlar'])} güç elemanı; "
          + (f"{len(boy)} kablonun boyu modelden" if boy else "kablo boyları tahminî (anchors.json → baglanti yok)"))
    print(f"Elektronik hattı (9,9 V): en kötü {d.pil['ev']:.1f} A, olağan {d.pil['ev_tip']:.1f} A · X0 VBAT {d.talep('VBAT') - d.talep('V6S_IN'):.1f} A")
    print(f"Pil: duran araç en kötü {d.pil['duran']:.1f} A, sürerken {d.pil['suren']:.1f} A, kuramsal toplam {d.pil['kuramsal']:.1f} A")
    ek = max(d.dusum.items(), key=lambda x: x[1][1])
    ea = max(d.anlik.items(), key=lambda x: x[1][1])
    print(f"En büyük gerilim düşümü: sürekli (11,1 V, LED tam) {ek[0]} {1000 * ek[1][0]:.0f} mV %{100 * ek[1][1]:.2f}; "
          f"anlık (9,9 V, servolar kilitli) {ea[0]} {1000 * ea[1][0]:.0f} mV %{100 * ea[1][1]:.2f}")
    print(f"Saha kablosu: {d.saha[0]} adet, {d.saha[1]:.0f} cm")
    print("Şasi kablosu: {} adet, {:.0f} cm (üç motor fazı ayrı) = {} adet, {:.0f} cm (fazlar tek demet)".format(*d.sasi["ayri"], *d.sasi["demet"]))
    if "--ayrinti" in arg:
        for ad, (v, o, ayr) in sorted(d.dusum.items(), key=lambda x: -x[1][1]):
            print(f"  {ad:48} {1000 * v:6.0f} mV  %{100 * o:4.2f}  " + ", ".join(f"{a} {1000 * x:.0f}" for a, x in ayr))
        for e in d.n["elemanlar"]:
            if e["tur"] in ("sigorta", "regulator"):
                print(f"  {e['ad']:6} {e['tur']:9} {e['A']:5} A  yük {d.talep(e['b']):5.2f} A")
    for kod, yer, m in d.hata + d.uyari:
        print(f"  {kod} {yer}: {m}")
    print(f"{len(d.hata)} hata, {len(d.uyari)} uyarı")
    return 1 if d.hata else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
