#!/usr/bin/env bash
# Kutu yazılımının masaüstü testleri: Arduino gerekmez, yalnız clang++ ya da g++.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${TMPDIR:-/tmp}/kutu_test_$$"
CXX="${CXX:-$(command -v clang++ || command -v g++)}"
B=(-std=c++11 -Wall -Wextra -Werror -O1 -I../../pi/bolge/src)
"$CXX" "${B[@]}" -o "$OUT" test_kutu.cpp
"$OUT"
"$CXX" "${B[@]}" -o "$OUT" kutu_sim.cpp
rm -f "$OUT"
