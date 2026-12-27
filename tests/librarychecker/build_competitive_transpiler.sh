#!/usr/bin/env bash
# competitive-verifier compile step: transpile a Python solution to C++
# with competitive_transpiler, then build it with g++.
# Usage:
#   build_competitive_transpiler.sh <solution .py> <temporary output dir>
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
transpiler_root="${LC_TRANSPILER_ROOT:-$root}"
src=$1
out=$2
mkdir -p "$out"
# If the first 10 lines of the solution contain
# "# Transpiler option: --bigint", transpile with arbitrary-precision integers.
args=()
bigint=false
if sed -n '1,10p' "$root/$src" 2>/dev/null | grep -qE -- 'Transpiler option:.*--bigint\b' || \
    sed -n '1,10p' "$src" 2>/dev/null | grep -qE -- 'Transpiler option:.*--bigint\b'; then
    bigint=true
fi
# Old CLIs (used as benchmark baselines) lack --bigint; map it to --int-overflow.
old_cli=false
if [ "$transpiler_root" != "$root" ] \
    && (cd "$transpiler_root" && uv run python -m competitive_transpiler --help 2>/dev/null) | grep -q -- '--int-overflow'; then
    old_cli=true
fi
if [ "$old_cli" = true ]; then
    if [ "$bigint" = true ]; then
        args+=(--int-overflow=promote)
    else
        args+=(--int-overflow=wrap)
    fi
    args+=(--bounds-check=off)
elif [ "$bigint" = true ]; then
    args+=(--bigint)
fi
# With LC_COMPACT=true (workflow input), run every transpile with --compact.
if [ "${LC_COMPACT:-}" = "true" ]; then args+=(--compact); fi
(cd "$transpiler_root" && uv run python -m competitive_transpiler "$src" -o "$out/a.cpp" "${args[@]}")
g++ -std=c++17 -O2 -w "$out/a.cpp" -o "$out/a.out"
