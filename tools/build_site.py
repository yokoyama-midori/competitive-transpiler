"""ブラウザで変換するページ（site/）の、生成物を作る。

作るもの:
  site/competitive_transpiler.zip   変換器（competitive_transpiler/ の Python ファイル、ランタイムの .h、runtime/ORDER）。ページが、Pyodide の中で展開する
  site/pyodide/     Pyodide 本体（--pyodide を指定したときだけ。ない場合、ページは、CDN（jsDelivr）から読む）

使い方:
  uv run python tools/build_site.py                                  # competitive_transpiler.zip だけ
  uv run python tools/build_site.py --pyodide PATH/node_modules/pyodide   # Pyodide も、site/pyodide/ にコピー
ローカルで試す: uv run python -m http.server 8000 --directory site  （ブラウザで http://localhost:8000）
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PYODIDE_FILES = ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")


def build_zip(dest: Path) -> int:
    src = ROOT / "competitive_transpiler"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(src.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".h", ""):
                # 内容が同じなら、zip も同じになるように、時刻を固定する
                info = zipfile.ZipInfo(p.relative_to(ROOT).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, p.read_bytes())
    return dest.stat().st_size


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pyodide", type=Path, help="Pyodide のディレクトリ（npm の node_modules/pyodide など）。site/pyodide/ にコピーする")
    args = ap.parse_args()
    SITE.mkdir(exist_ok=True)
    size = build_zip(SITE / "competitive_transpiler.zip")
    print(f"site/competitive_transpiler.zip: {size} バイト")
    if args.pyodide:
        dest = SITE / "pyodide"
        dest.mkdir(exist_ok=True)
        for name in PYODIDE_FILES:
            shutil.copy2(args.pyodide / name, dest / name)
        print(f"site/pyodide/: {sum(f.stat().st_size for f in dest.iterdir()) // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
