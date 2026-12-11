"""Stage a competitive_transpiler package for the browser benchmark.

This prepares one staging directory per measured package, without modifying
the source package:

  <staging-root>/<name>/
    worker.js                    verbatim copy of site/worker.js
    competitive_transpiler.zip   package archive with a fresh _build_info.py
    benchmark.html               minimal harness page driving the worker
    pyodide -> <shared Pyodide directory>   (when the directory exists)
    stage-info.json              hashes and provenance of the staged files

The archive follows the same rules as tools/build_site.py: only .py, .h and
extension-less files (such as runtime/ORDER), no __pycache__, no stale
_build_info.py, fixed timestamps, and a newly generated _build_info.py that
embeds the commit being measured.

Pyodide is downloaded once with TLS verification enabled (the default) and
stored under tmp/, so measured runs do not depend on CDN availability. When
no local Pyodide directory exists, site/worker.js falls back to the CDN,
exactly as in production.

Examples:
  UV_CACHE_DIR="$PWD/tmp/uv-cache" uv run python tools/prepare_compact_browser.py \
      --name original --package-root tmp/compact-original --commit d4fcb79 \
      --download-pyodide
  UV_CACHE_DIR="$PWD/tmp/uv-cache" uv run python tools/prepare_compact_browser.py \
      --name safe-original --package-root tmp/compact-safe-original --commit 01bdfc1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYODIDE_FILES = ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm",
                 "python_stdlib.zip", "pyodide-lock.json")
SHORT_COMMIT = re.compile(r"[0-9a-f]{7,40}")
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

BENCHMARK_HTML = """<!doctype html>
<meta charset="utf-8">
<title>competitive_transpiler browser benchmark harness</title>
<script>
"use strict";
// Minimal harness page: creates the production worker (worker.js in the same
// directory) and exposes a promise-based conversion API for CDP evaluation:
//   window.__benchConvert(src, {intOverflow, boundsCheck, includeSource,
//                               compact}, includeCpp) -> Promise<result>
// The result omits the full C++ text unless includeCpp is set; it carries
// byte size, SHA-256, line count and a short preview for verification.
window.__benchStatus = "loading";
window.__benchError = null;
window.__benchPending = new Map();
window.__benchSeq = 0;
const __worker = new Worker("worker.js");
__worker.onmessage = (ev) => {
  const m = ev.data;
  if (m.type === "status") {
    window.__benchStatus = m.text;
    if (m.failed) {
      window.__benchError = m.text;
      const err = new Error(m.text);
      for (const p of window.__benchPending.values()) p.reject(err);
      window.__benchPending.clear();
    }
    return;
  }
  if (m.type === "ready") {
    window.__benchStatus = "ready";
    return;
  }
  if (m.type === "result") {
    const p = window.__benchPending.get(m.id);
    if (!p) return;
    window.__benchPending.delete(m.id);
    p.resolve(m);
  }
};
__worker.onerror = (ev) => {
  window.__benchError = "worker error: " + (ev.message || "unknown");
  const err = new Error(window.__benchError);
  for (const p of window.__benchPending.values()) p.reject(err);
  window.__benchPending.clear();
};
async function __sha256Hex(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
}
window.__benchConvert = async (src, opts, includeCpp) => {
  const id = ++window.__benchSeq;
  const result = new Promise((resolve, reject) => {
    window.__benchPending.set(id, { resolve, reject });
  });
  __worker.postMessage({
    type: "convert", id, src,
    intOverflow: opts.intOverflow, boundsCheck: opts.boundsCheck,
    includeSource: opts.includeSource, compact: opts.compact,
  });
  const m = await result;
  const cpp = m.cpp || "";
  const out = {
    id: m.id, ms: m.ms, error: m.error, warnings: m.warnings,
    bytes: new TextEncoder().encode(cpp).length,
    sha256: cpp ? await __sha256Hex(cpp) : null,
    lines: cpp ? cpp.split("\\n").length - 1 : 0,
    preview: cpp.slice(0, 400),
  };
  if (includeCpp) out.cpp = cpp;
  return out;
};
</script>
<p>benchmark harness</p>
"""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_info(path: Path) -> dict:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": _sha256(data)}


def _write_entry(z: zipfile.ZipFile, name: str, data: bytes) -> None:
    # Fixed timestamp so the same inputs produce the same archive.
    info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    z.writestr(info, data)


def build_zip(base: Path, commit: str, dest: Path) -> tuple[int, int]:
    """Write the package archive for the competitive_transpiler directory below base."""
    src = base / "competitive_transpiler"
    if not src.is_dir():
        raise SystemExit(f"no competitive_transpiler directory under {base}")
    entries = 0
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(src.rglob("*")):
            # _build_info.py is generated below; never copy a stale file.
            if (p.is_file() and "__pycache__" not in p.parts and p.name != "_build_info.py"
                    and p.suffix in (".py", ".h", "")):
                _write_entry(z, p.relative_to(base).as_posix(), p.read_bytes())
                entries += 1
        _write_entry(z, "competitive_transpiler/_build_info.py",
                     f'COMMIT = "{commit}"\n'.encode())
        entries += 1
    return dest.stat().st_size, entries


def download_pyodide(dest: Path, version: str, force: bool) -> dict:
    """Fetch the Pyodide release with TLS verification and record SHA-256 hashes."""
    base_url = f"https://cdn.jsdelivr.net/pyodide/v{version}/full/"
    manifest_path = dest / "manifest.json"
    if not force and dest.is_dir() and manifest_path.is_file():
        recorded = json.loads(manifest_path.read_text(encoding="utf-8"))
        if recorded.get("version") == version:
            ok = True
            for name in PYODIDE_FILES:
                path = dest / name
                info = recorded.get("files", {}).get(name, {})
                if not path.is_file() or _sha256(path.read_bytes()) != info.get("sha256"):
                    ok = False
                    break
            if ok:
                return recorded
    dest.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in PYODIDE_FILES:
        target = dest / name
        tmp = dest / (name + ".tmp")
        # urllib verifies TLS certificates by default; never disable that.
        with urllib.request.urlopen(base_url + name, timeout=300) as response:
            data = response.read()
        tmp.write_bytes(data)
        tmp.replace(target)
        files[name] = {"bytes": len(data), "sha256": _sha256(data)}
        print(f"pyodide {name}: {len(data)} bytes sha256={files[name]['sha256']}", flush=True)
    manifest = {"version": version, "base_url": base_url, "files": files}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="staging label, e.g. original")
    parser.add_argument("--package-root", type=Path, required=True,
                        help="directory containing competitive_transpiler/ (read-only)")
    parser.add_argument("--commit", required=True,
                        help="commit embedded in the archive, 7-40 hex chars")
    parser.add_argument("--staging-root", type=Path,
                        default=ROOT / "tmp/ember-browser-staging")
    parser.add_argument("--pyodide-dir", type=Path,
                        default=ROOT / "tmp/ember-browser-pyodide-0.27.7")
    parser.add_argument("--pyodide-version", default="0.27.7")
    parser.add_argument("--download-pyodide", action="store_true",
                        help="fetch Pyodide into --pyodide-dir first (TLS verified)")
    parser.add_argument("--force-download", action="store_true",
                        help="re-fetch Pyodide even if a verified copy exists")
    args = parser.parse_args()

    if not SAFE_NAME.fullmatch(args.name) or args.name in (".", ".."):
        parser.error("--name must be a plain directory label")
    commit = args.commit.strip()
    if not SHORT_COMMIT.fullmatch(commit):
        parser.error("--commit must be 7-40 lowercase hex characters")

    package_root = args.package_root.resolve()
    if package_root.name == "competitive_transpiler":
        package_root = package_root.parent

    pyodide_manifest = None
    if args.download_pyodide:
        pyodide_manifest = download_pyodide(args.pyodide_dir.resolve(),
                                            args.pyodide_version, args.force_download)
    elif args.pyodide_dir.is_dir():
        manifest_path = args.pyodide_dir / "manifest.json"
        if manifest_path.is_file():
            pyodide_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    dest = args.staging_root.resolve() / args.name
    dest.mkdir(parents=True, exist_ok=True)

    worker_src = ROOT / "site" / "worker.js"
    shutil.copyfile(worker_src, dest / "worker.js")
    worker_info = _file_info(dest / "worker.js")

    zip_path = dest / "competitive_transpiler.zip"
    zip_size, entry_count = build_zip(package_root, commit, zip_path)
    zip_info = _file_info(zip_path)

    html_path = dest / "benchmark.html"
    html_path.write_text(BENCHMARK_HTML, encoding="utf-8")
    html_info = _file_info(html_path)

    local_pyodide = bool(pyodide_manifest) and args.pyodide_dir.is_dir()
    link = dest / "pyodide"
    if local_pyodide:
        target = os.path.relpath(args.pyodide_dir.resolve(), dest)
        if link.is_symlink():
            link.unlink()
        elif link.exists():
            raise SystemExit(f"{link} exists and is not a symlink; refusing to replace it")
        link.symlink_to(target, target_is_directory=True)
    elif link.is_symlink():
        link.unlink()

    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        build_info = z.read("competitive_transpiler/_build_info.py").decode("utf-8")

    info = {
        "label": args.name,
        "commit": commit,
        "package_root": str(package_root),
        "staging_dir": str(dest),
        "worker": {"source": str(worker_src), **worker_info},
        "zip": {**zip_info, "entries": entry_count,
                "has_runtime_order": "competitive_transpiler/runtime/ORDER" in names,
                "build_info": build_info.strip()},
        "benchmark_html": html_info,
        "pyodide": {
            "version": args.pyodide_version,
            "local": local_pyodide,
            "dir": str(args.pyodide_dir.resolve()),
            "manifest": pyodide_manifest,
            "note": None if local_pyodide else "not staged; worker.js falls back to CDN",
        },
    }
    (dest / "stage-info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "label": args.name, "commit": commit, "staging_dir": str(dest),
        "worker_sha256": worker_info["sha256"], "zip_bytes": zip_size,
        "zip_sha256": zip_info["sha256"], "zip_entries": entry_count,
        "has_runtime_order": info["zip"]["has_runtime_order"],
        "build_info": info["zip"]["build_info"],
        "pyodide_local": local_pyodide,
        "pyodide_version": args.pyodide_version if local_pyodide else None,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
