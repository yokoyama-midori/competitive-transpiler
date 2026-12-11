"""ブラウザで変換するページ（site/）の、生成物を作る。

作るもの:
  site/competitive_transpiler.zip   変換器（competitive_transpiler/ の Python ファイル、ランタイムの .h、runtime/ORDER）。ページが、Pyodide の中で展開する
  site/pyodide/     Pyodide 本体（--pyodide を指定したときだけ。ない場合、ページは、CDN（jsDelivr）から読む）
  site/vendor/codemirror.js  CodeMirror のバンドル（site-src/ から esbuild で生成。Node.js が必要）

使い方:
  uv run python tools/build_site.py                                  # competitive_transpiler.zip だけ
  uv run python tools/build_site.py --pyodide PATH/node_modules/pyodide   # Pyodide も、site/pyodide/ にコピー
ローカルで試す: uv run python -m http.server 8000 --directory site  （ブラウザで http://localhost:8000）
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PYODIDE_FILES = ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
SHORT_COMMIT = re.compile(r"[0-9a-f]{7,40}")


def _commit() -> str:
    """Return the 7-character commit hash to embed, or "unknown" outside a git checkout."""
    try:
        result = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=ROOT,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    sha = result.stdout.strip()
    return sha[:7] if SHORT_COMMIT.fullmatch(sha) else "unknown"


def _write_entry(z: zipfile.ZipFile, name: str, data: bytes) -> None:
    # Fix the timestamp so the same inputs produce the same archive.
    info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    z.writestr(info, data)


def build_zip(dest: Path) -> int:
    src = ROOT / "competitive_transpiler"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(src.rglob("*")):
            # _build_info.py is generated below; never copy a stale file from the source tree.
            if (p.is_file() and "__pycache__" not in p.parts and p.name != "_build_info.py"
                    and p.suffix in (".py", ".h", "")):
                _write_entry(z, p.relative_to(ROOT).as_posix(), p.read_bytes())
        # The browser build has no git checkout, so the commit is embedded in the archive.
        _write_entry(z, "competitive_transpiler/_build_info.py", f'COMMIT = "{_commit()}"\n'.encode())
    return dest.stat().st_size


def build_editor_bundle() -> None:
    """Bundle the browser editor (CodeMirror) from site-src/ into site/vendor/codemirror.js."""
    src = ROOT / "site-src"
    npm = shutil.which("npm")
    if npm is None:
        raise SystemExit("npm が見つかりません: エディタのバンドルには Node.js が必要です")
    subprocess.run([npm, "ci", "--ignore-scripts", "--no-fund", "--no-audit"], cwd=src, check=True)
    dest = SITE / "vendor" / "codemirror.js"
    dest.parent.mkdir(exist_ok=True)
    subprocess.run([npm, "exec", "--", "esbuild", "editor.js", "--bundle", "--minify",
                    "--format=esm", f"--outfile={dest}"], cwd=src, check=True)
    print(f"site/vendor/codemirror.js: {dest.stat().st_size} バイト")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pyodide", type=Path, help="Pyodide のディレクトリ（npm の node_modules/pyodide など）。site/pyodide/ にコピーする")
    args = ap.parse_args()
    SITE.mkdir(exist_ok=True)
    size = build_zip(SITE / "competitive_transpiler.zip")
    print(f"site/competitive_transpiler.zip: {size} バイト")
    build_editor_bundle()
    if args.pyodide:
        dest = SITE / "pyodide"
        dest.mkdir(exist_ok=True)
        for name in PYODIDE_FILES:
            shutil.copy2(args.pyodide / name, dest / name)
        print(f"site/pyodide/: {sum(f.stat().st_size for f in dest.iterdir()) // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
