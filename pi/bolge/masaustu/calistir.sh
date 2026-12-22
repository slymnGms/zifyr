#!/usr/bin/env bash
# Bölge çekirdeğinin masaüstü testleri: Arduino gerekmez, yalnız clang++ ya da g++.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${TMPDIR:-/tmp}/bolge_test_$$"
CXX="${CXX:-$(command -v clang++ || command -v g++)}"
"$CXX" -std=c++11 -Wall -Wextra -Werror -O1 -o "$OUT" test_cekirdek.cpp
"$OUT"
rm -f "$OUT"
