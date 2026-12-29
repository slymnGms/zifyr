#!/usr/bin/env bash
# Bütün baskı dosyaları, işe göre N Blender'a bölünür; sonra tek listede birleşir. bash blender/v3/tools/baski_hepsi.sh [N]
set -uo pipefail
cd "$(dirname "$0")/.."
N=${1:-5}; BL=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}; T=$(mktemp -d); trap 'rm -r "$T"' EXIT; D=0; P=()
for ((i = 0; i < N; i++)); do
  mkdir "$T/$i"
  BAT_BASKI="$T/$i" BAT_BASKI_PAY="$i/$N" "$BL" -b out/montaj.blend --python-exit-code 1 --python tools/baski.py > "$T/$i.log" 2>&1 & P+=($!)
done
for p in "${P[@]}"; do wait "$p" || D=1; done
grep -hE "^(KOPUK|DELIK|UYARI|AÇIK|ADA DEN|KATI DEN|BASKI:)|Error" "$T"/*.log
for ((i = 0; i < N; i++)); do [ -f "$T/$i/parcalar.json" ] || { echo "pay $i bitmedi"; tail -5 "$T/$i.log"; exit 1; }; done
python3 -B - "$T" ../../baski <<'SON'
import json, shutil, sys
from pathlib import Path
t, c = Path(sys.argv[1]), Path(sys.argv[2])
J = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(t.glob('*/parcalar.json'))]
eski = json.loads((c / 'parcalar.json').read_text(encoding='utf-8'))['parcalar']
yeni = sorted((s for j in J for s in j['parcalar']), key=lambda s: (s['takim'], s['nesne'], s['ad']))
for s in eski:                                             # yalnız bu betiğin yazdığı, artık üretilmeyen dosyalar silinir
    (c / s['takim'] / (s['ad'] + '.stl')).unlink(missing_ok=True)
for p in t.glob('*/*/*.stl'):
    (c / p.parent.name).mkdir(exist_ok=True); shutil.move(str(p), c / p.parent.name / p.name)
eks = [s['ad'] for s in yeni if not (c / s['takim'] / (s['ad'] + '.stl')).exists()]
assert not eks, eks
(c / 'parcalar.json').write_text(json.dumps(dict(tabla=J[0]['tabla'], parcalar=yeni, uyari=[u for j in J for u in j['uyari']]), ensure_ascii=False, indent=0), encoding='utf-8')
a, b = {s['ad'] for s in eski}, {s['ad'] for s in yeni}
print('BASKI: %d dosya; yeni: %s; kalkan: %s' % (len(yeni), ' '.join(sorted(b - a)) or '-', ' '.join(sorted(a - b)) or '-'))
SON
"$BL" -b out/montaj.blend --python-exit-code 1 --python tools/baski.py -- '^$' > "$T/belge.log" 2>&1 || { tail -5 "$T/belge.log"; D=1; }      # baski.md tabloları
exit $D
