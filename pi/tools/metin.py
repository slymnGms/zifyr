#!/usr/bin/env python3
"""Ekrana çıkabilecek Türkçe metinleri koddan çıkarır: python3 pi/tools/metin.py [--eksik]
--eksik yalnız İngilizcesi olmayanları listeler (node gerekir).

Çeviri tablosu pi/static/dil-en.js, belge ingilizce.md, sınama tests/test_dil.py. Üç kaynak okunur:
JS (dizgi ve şablon dizgisi; içindeki HTML'in yazıları ayrıca), HTML (yazılar ve okunan öznitelikler), Python (ast; belge
dizgisi, günlük kaydı ve print hariç). Değişken yeri {} olur: `Engel ${cm} cm` → "Engel {} cm"."""
import ast
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
HARF = "A-Za-zÇĞİÖŞÜçğıöşü"
OZ = ("aria-label", "title", "placeholder", "alt", "data-text", "data-basili-soz", "aria-description", "aria-valuetext", "aria-roledescription", "label")
CSS_DISI = {"surus-alan.js"}                  # deneme sayfasının 3B sahnesi: ekrana yazı koymaz
KOMUT = {"goz_denetim.py", "isaret_sahne.py", "direksiyon_orta.py", "arac.py", "kart_yukle.py", "kam_yayin.py"}      # yalnız komut satırı, kamera modülü (Pi'de çalışmaz), benzetim ve açılış hatası (profil yanlışsa sunucu açılmaz)


# ---------- JS ----------
def js_dizgiler(s):
    """(satır, metin, şablon_mu) listesi. Açıklama ve düzenli ifade atlanır; ${…} yerine {} konur, içi ayrıca taranır."""
    out, n = [], len(s)

    def tara(i, son):
        onceki = ""
        derin = 0
        while i < n:
            c = s[i]
            if c in " \t\r\n":
                i += 1
                continue
            if s.startswith("//", i):
                j = s.find("\n", i)
                i = n if j < 0 else j
                continue
            if s.startswith("/*", i):
                i = s.index("*/", i) + 2
                continue
            if c in "'\"":
                j, t = i + 1, ""
                while s[j] != c:
                    if s[j] == "\\":
                        t += {"n": "\n", "t": "\t"}.get(s[j + 1], "" if s[j + 1] in "ux\n" else s[j + 1])
                        j += 2
                    else:
                        t += s[j]
                        j += 1
                out.append((s.count("\n", 0, i) + 1, t, False))
                i, onceki = j + 1, "a"
                continue
            if c == "`":
                bas, j, t = i, i + 1, ""
                while s[j] != "`":
                    if s[j] == "\\":
                        t += {"n": "\n"}.get(s[j + 1], s[j + 1])
                        j += 2
                    elif s.startswith("${", j):
                        t += "{}"
                        j = tara(j + 2, "}")
                    else:
                        t += s[j]
                        j += 1
                out.append((s.count("\n", 0, bas) + 1, t, True))
                i, onceki = j + 1, "a"
                continue
            if c == "/" and (not onceki or onceki in "(,=:[!&|?{};+-*%~^<>" or onceki == "return"):
                j, sinif = i + 1, False
                while s[j] != "/" or sinif:
                    if s[j] == "\\":
                        j += 1
                    elif s[j] == "[":
                        sinif = True
                    elif s[j] == "]":
                        sinif = False
                    j += 1
                i, onceki = j + 1, "a"
                continue
            m = re.compile(r"[\w$]+").match(s, i)
            if m:
                onceki = "return" if m.group() in ("return", "typeof", "case", "of", "in") else "a"
                i = m.end()
                continue
            if c == "{":
                derin += 1
            elif c == "}":
                if derin == 0 and son == "}":
                    return i + 1
                derin -= 1
            onceki = c if c not in ")]" else "a"
            i += 1
        return i

    tara(0, None)
    return out


# ---------- HTML ----------
class _Html(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.betik, self.yigin, self.kapali = [], [], [], []

    def cevrilmez(self):
        return any(k for _, k in self.kapali)

    def handle_starttag(self, ad, oz):
        if ad in ("script", "style"):
            self.yigin.append(ad)
        if ad not in ("br", "img", "input", "meta", "link", "hr", "path", "source", "use", "circle", "rect", "line", "wbr"):
            self.kapali.append((ad, dict(oz).get("translate") == "no"))
        for k, v in oz:
            if (k in OZ or (ad == "meta" and k == "content" and dict(oz).get("name") == "description")) and v and not self.cevrilmez():
                self.out.append((self.getpos()[0], v))

    handle_startendtag = handle_starttag

    def handle_endtag(self, ad):
        if ad in ("script", "style") and self.yigin:
            self.yigin.pop()
        for i in range(len(self.kapali) - 1, -1, -1):
            if self.kapali[i][0] == ad:
                del self.kapali[i:]
                break

    def handle_data(self, d):
        if self.yigin:
            if self.yigin[-1] == "script":
                self.betik.append((self.getpos()[0], d))
        elif d.strip() and not self.cevrilmez():
            self.out.append((self.getpos()[0], d))


def html_dizgiler(s):
    p = _Html()
    p.feed(s)
    p.close()
    return p.out, p.betik


# ---------- Python ----------
def _gunluk(n):
    f = n.func
    if isinstance(f, ast.Name):
        return f.id in ("print", "ok", "bad", "warn", "note", "input", "exit")
    if isinstance(f, ast.Attribute):
        t = f.value
        return (isinstance(t, ast.Name) and t.id in ("log", "logging", "LOG", "re", "ap", "sys", "parser")) or f.attr in ("add_argument", "getLogger", "compile", "strptime")
    return False


def py_dizgiler(s):
    agac, out = ast.parse(s), []
    belge = set()
    for n in ast.walk(agac):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            belge.add(id(n.body[0].value))

    def git(n):
        if isinstance(n, ast.Call) and _gunluk(n):
            return
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            return
        if isinstance(n, ast.JoinedStr):
            out.append((n.lineno, "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)))
            for v in n.values:
                if isinstance(v, ast.FormattedValue):
                    git(v.value)
            return
        if isinstance(n, ast.Constant):
            if isinstance(n.value, str) and id(n) not in belge:
                out.append((n.lineno, n.value))
            return
        for c in ast.iter_child_nodes(n):
            git(c)
    git(agac)
    return out


# ---------- Süzgeç ----------
TEKNIK = re.compile(r"^[\s\d\W_]*$|^[#.\[]|^https?:|^/|^--|^data:|^(M|L)-?\d|^[\w.-]+/[\w.*+-]+$|;\s*[\w-]+:|^[\w-]+:\s?[\w#(.-]+$|^\w+\(|^[\w$.]+\[|=>|\.(js|py|json|css|html|jpg|png|webp|zip|avi|mjpg|glb|bin|jsonl|csv|webm|mp4)$")


def metin_mi(t):
    t = t.strip()
    ciplak = t.replace("{}", " ").strip()
    if not re.search(f"[{HARF}]{{2}}", ciplak):
        return False
    if TEKNIK.search(t):
        return False
    if re.search("[çğıöşüÇĞİÖŞÜ’]", ciplak):
        return True
    if re.match(f"^[A-Z][a-z]+([ .,:!?].*)?$", ciplak, re.S):
        return True
    kel = re.findall(r"[A-Za-z]{2,}", ciplak)
    return len(kel) >= 2 and " " in ciplak and not re.search(r"[{}<>=;#]|\b\d+px\b|\bvar\(", ciplak)


def bosluk(t):
    return re.sub(r"[ \t]*\n[ \t]*", "\n", re.sub(r"[ \t]+", " ", t)).strip(" ")


def ayir(t):
    """Şablon dizgisindeki HTML'i yazılara ve özniteliklere böler."""
    if re.search(r"<[a-zA-Z/!]", t):
        return [x for _, x in html_dizgiler(t)[0]]
    return [t]


def kaynaklar():
    """[(dosya, satır, metin)] bütün kaynaklardaki dizgiler (süzülmemiş)."""
    r = []
    for f in sorted((PI / "static").glob("*.js")):
        if f.name in CSS_DISI or f.name in ("dil.js", "dil-en.js"):
            continue
        r += [(f.name, n, x) for n, t, _ in js_dizgiler(f.read_text(encoding="utf-8")) for x in ayir(t)]
    for f in [*sorted((PI / "static").glob("*.html")), PI.parent / "surus.html"]:
        yazi, betik = html_dizgiler(f.read_text(encoding="utf-8"))
        r += [(f.name, n, t) for n, t in yazi]
        for b, s in betik:
            r += [(f.name, b + n - 1, x) for n, t, _ in js_dizgiler(s) for x in ayir(t)]
    for f in sorted(PI.glob("*.py")):
        if f.name not in KOMUT:
            r += [(f.name, n, t) for n, t in py_dizgiler(f.read_text(encoding="utf-8"))]
    d = json.loads((PI / "static/ariza-cozum.json").read_text(encoding="utf-8"))

    def json_gez(x, ad=""):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in ("_", "dugum", "bak"):
                    json_gez(v, k)
        elif isinstance(x, list):
            for v in x:
                json_gez(v, ad)
        elif isinstance(x, str):
            r.append(("ariza-cozum.json", 0, x))
    json_gez(d)
    g = json.loads((PI / "sanal_garaj.json").read_text(encoding="utf-8"))
    r += [("sanal_garaj.json", 0, q[k]) for p in ("sasi", "lastik", "motor", "pinyon", "pil") for q in g[p].values() for k in ("ad", "not") if q.get(k)]
    return [(f, n, bosluk(re.sub(r"\{\{.*?\}\}", "{}", t))) for f, n, t in r]


def metinler():
    """Ekrana çıkabilecek görünen metinler: {metin: [dosya:satır, …]}"""
    r = {}
    for f, n, t in kaynaklar():
        if metin_mi(t):
            r.setdefault(t, []).append(f"{f}:{n}")
    return r


def disi(dosya=PI / "tools/dil-disi.txt"):
    """tools/dil-disi.txt: bilerek çevrilmeyen metinlerin düzenli ifadeleri."""
    return [re.compile(x, re.S) for x in map(str.strip, dosya.read_text(encoding="utf-8").splitlines()) if x and not x.startswith("#")]


def cevir(liste, ek=()):
    """[(İngilizcesi, tanındı mı)]: sayfanın kullandığı katmanın kendisi, node ile. ek: dil-en.js'ten sonra yüklenecek tablolar."""
    r = subprocess.run(["node", str(PI / "tools/dil.mjs"), *map(str, ek)], input=json.dumps(liste), capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def eksik(m, d=None, ek=()):
    """Çevirisi olmayanlar: [(metin, yerler)]. Değişken yerine bir sayı konur; harfe bitişik değişken boş da kalabilir."""
    d, liste = disi() if d is None else d, []
    for t in m:
        if not any(x.fullmatch(t) for x in d):
            liste.append(t)
    dene = [x for t in liste for x in (t.replace("{}", "7"), re.sub(r"(?<=[^\s(%/]){}|{}(?=[a-zçğıöşü])", "", t).replace("{}", "7"))]
    y = cevir(dene, ek)
    return [(t, m[t]) for i, t in enumerate(liste) if not (y[2 * i][1] or y[2 * i + 1][1])]


def tablo(s=None):
    """dil-en.js'teki bütün çeviriler: [(Türkçe, İngilizce)]"""
    s = s or (PI / "static/dil-en.js").read_text(encoding="utf-8")
    return [(json.loads(a), json.loads(b)) for a, b in re.findall(r'^  ("(?:[^"\\]|\\.)*"): ("(?:[^"\\]|\\.)*"),?$', s, re.M)]


def artik():
    """Kaynakta karşılığı kalmayan anahtarlar. Parçaları ({} ve sayı arası) kaynaktaki dizgilerde aranır."""
    duz = lambda x: x.replace("'", "’").replace("İ", "i").replace("I", "ı").lower()      # noqa: E731
    hepsi = "\0".join(duz(t) for _, _, t in kaynaklar())
    birlesik = {k for k, _ in tablo((PI / "static/dil-en.js").read_text(encoding="utf-8").split('ZDIL.ekle("Birleşik"', 1)[1])}
    r = []
    for tr, _ in tablo():
        if tr in birlesik:
            if any(x not in hepsi for x in re.findall(f"[{HARF}]+", duz(tr))):
                r.append(tr)
            continue
        for p in re.split(r"\{\}|\d+(?:[.,:]\d+)*", duz(bosluk(tr).split("@")[0])):
            p = p.strip()
            if re.search(f"[{HARF}]", p) and p not in hepsi:
                r.append(tr)
                break
    return r


if __name__ == "__main__":
    M = metinler()
    for t, y in eksik(M) if "--eksik" in sys.argv else M.items():
        print(json.dumps(t, ensure_ascii=False), " ".join(y[:2]))
