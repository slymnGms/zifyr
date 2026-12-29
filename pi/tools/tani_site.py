#!/usr/bin/env python3
"""Zifyr Tanı'nın araçsız sürümü: tek başına çalışan klasör. Site ve iPad uygulaması aynı dosyaları kullanır (../../tani.md § Site sürümü).

    python3 tools/tani_site.py HEDEF           klasörü yazar
    python3 tools/tani_site.py --ac 8400       geçici klasöre yazıp http://localhost:8400 adresinde gösterir

Hiçbir yere yüklemez. İçinde yalnız örnek kayıt vardır; araca bağlanmaz."""
import argparse
import functools
import http.server
import shutil
import tempfile
from pathlib import Path

STATIK = Path(__file__).resolve().parent.parent / "static"
DOSYALAR = ("dil.js", "dil-en.js", "basma.js", "tani.css", "tani.js", "tani-parca.js", "tani-model.js", "tani-veri.js", "tani-sahne.js", "tani-demo.json", "surus-ufuk.js",
            "surus-cozum.js", "surus-tema.js", "ariza-cozum.json", "gorsel/simge-192.png", "uc/three.module.min.js", "uc/addons/loaders/GLTFLoader.js", "uc/addons/loaders/DRACOLoader.js",
            "uc/addons/utils/BufferGeometryUtils.js", "uc/draco/draco_wasm_wrapper.js", "uc/draco/draco_decoder.wasm", "uc/model/tani.glb", "uc/model/zifyr_v3.json")
ESKI = ("uc/model/zifyr_v3.glb",)                              # önceki sürümlerin yazdığı, artık kullanılmayan dosyalar: güncellenen klasörden silinir


def yaz(hedef):
    """Klasörü baştan kurar; içinde bizim yazmadığımız dosya varsa dokunmaz ve durur. Dönüş: toplam bayt"""
    hedef = Path(hedef)
    bizim = {"index.html", *("s/" + d for d in DOSYALAR)}
    if hedef.exists():
        for d in ESKI:
            (hedef / "s" / d).unlink(missing_ok=True)
        yabanci = [str(p.relative_to(hedef)) for p in hedef.rglob("*") if p.is_file() and str(p.relative_to(hedef)) not in bizim and p.name != ".DS_Store"]
        if yabanci:
            raise SystemExit(f"{hedef} içinde başka dosyalar var, dokunulmadı: {', '.join(yabanci[:5])}")
    html = (STATIK / "tani.html").read_text(encoding="utf-8").replace('<html lang="tr">', f'<html lang="tr" data-demo data-model="{(STATIK / "uc/model/tani.glb").stat().st_size}">')
    html = html.replace('<link rel="modulepreload"', '<link rel="preload" as="fetch" crossorigin="anonymous" href="s/tani-demo.json">\n<link rel="modulepreload"', 1)
    hedef.mkdir(parents=True, exist_ok=True)
    (hedef / "index.html").write_text(html, encoding="utf-8")
    for d in DOSYALAR:
        (hedef / "s" / d).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(STATIK / d, hedef / "s" / d)
    return sum(p.stat().st_size for p in hedef.rglob("*") if p.is_file())


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("hedef", nargs="?")
    a.add_argument("--ac", type=int, metavar="KAPI")
    a = a.parse_args()
    if not a.hedef and not a.ac:
        raise SystemExit("Hedef klasör ya da --ac KAPI ver")
    with tempfile.TemporaryDirectory(prefix="zifyr-tani-") as g:
        hedef = a.hedef or g
        print(f"{hedef}: {yaz(hedef) / 1e6:.1f} MB")
        if a.ac:
            http.server.ThreadingHTTPServer.request_queue_size = 128        # sayfa dosyaları aynı anda ister; varsayılan 5 bağlantı düşürür
            s = http.server.ThreadingHTTPServer(("127.0.0.1", a.ac), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(hedef)))
            print(f"http://localhost:{a.ac}  (durdurmak için Ctrl+C)", flush=True)
            try:
                s.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
