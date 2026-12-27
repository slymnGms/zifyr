#!/usr/bin/env bash
# Kutu çekirdeğinin masaüstü testleri + ekranın örnek verisi (ornekler.js).
set -euo pipefail
cd "$(dirname "$0")"
OUT="${TMPDIR:-/tmp}/kablo_test_$$"
trap 'rm -f "$OUT"' EXIT
CXX="${CXX:-$(command -v clang++ || command -v g++)}"
"$CXX" -std=c++14 -Wall -Wextra -Werror -O2 -fsanitize=undefined,address -o "$OUT" test_kutu.cpp
"$OUT" ../ornekler.js
