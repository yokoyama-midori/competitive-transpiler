#!/usr/bin/env bash
# competitive-verifier の compile 手順: Python の解答を competitive_transpiler で C++ に変換し、g++ でビルドする。
# 使い方: build_competitive_transpiler.sh <解答の .py> <出力用の一時ディレクトリ>
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
transpiler_root="${LC_TRANSPILER_ROOT:-$root}"
src=$1
out=$2
mkdir -p "$out"
# 解答の先頭の 10 行に「# 変換のオプション: --int-overflow=promote」があれば、その値で変換する
opt="$(sed -n '1,10p' "$root/$src" 2>/dev/null | grep -oE -- '--int-overflow=(check|wrap|promote)' | head -1 || true)"
[ -n "$opt" ] || opt="$(sed -n '1,10p' "$src" 2>/dev/null | grep -oE -- '--int-overflow=(check|wrap|promote)' | head -1 || true)"
args=("${opt:---int-overflow=wrap}" --bounds-check=off)
# LC_COMPACT=true (workflow input) で、すべての変換を --compact で行う
if [ "${LC_COMPACT:-}" = "true" ]; then args+=(--compact); fi
(cd "$transpiler_root" && uv run python -m competitive_transpiler "$src" -o "$out/a.cpp" "${args[@]}")
g++ -std=c++17 -O2 -w "$out/a.cpp" -o "$out/a.out"
