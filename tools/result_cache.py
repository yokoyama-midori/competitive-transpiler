"""結果キャッシュ（tests/run_tests.py と tools/run_corpus.py が共有する）。

トランスパイラは毎回実行し、生成された C++ を含む入力のハッシュ（キー）が、前回と同じなら、
g++ のビルドや実行を省いて、保存した結果を再利用する。トランスパイラを変更しても、
生成される C++ が変わらないテストやコーパスのファイルは、やり直さない。

- キーは、全体に共通の指紋（ランタイム、ビルドの設定、g++ と CPython の版、OS）と、
  1 件ごとの入力（生成された C++ など）のハッシュ。
- 1 件の結果は、キーを名前とする 1 つのファイル。一時ファイルへ書いてから rename するので、
  同時に実行している別のプロセスからも、途中の内容は見えない。
- 使われなかった項目は、一定の日数で削除する。
"""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path


def tool_identity(cmd: list[str]) -> str:
    """コマンドの出力（バージョンなど）。ツールの版を指紋に入れるために使う。"""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as e:
        return f"unavailable: {e}"
    return (r.stdout + r.stderr).strip()


def base_fingerprint(*parts: str) -> str:
    """指紋。parts（ランタイムの中身、ビルドの設定など）と、g++ / CPython / OS の版をまとめたハッシュ。"""
    h = hashlib.sha256()
    for part in (*parts, tool_identity(["g++", "--version"]), tool_identity(["g++", "-dumpmachine"]),
                 sys.version, platform.platform()):
        h.update(part.encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


class ResultCache:
    def __init__(self, directory: Path, fingerprint: str, prune_days: int = 14) -> None:
        self.dir = directory
        self.fingerprint = fingerprint
        self.prune_days = prune_days

    def key(self, *parts: str) -> str:
        h = hashlib.sha256()
        h.update(self.fingerprint.encode())
        for part in parts:
            h.update(b"\0")
            h.update(part.encode("utf-8"))
        return h.hexdigest()

    def get(self, key: str) -> str | None:
        f = self.dir / key
        try:
            value = f.read_text(encoding="utf-8")
        except OSError:
            return None
        try:
            os.utime(f)  # 最後に使った日時を更新する（古い項目の削除のため）
        except OSError:
            pass
        return value

    def put(self, key: str, value: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / f".tmp.{os.getpid()}.{threading.get_ident()}.{key}"
        tmp.write_text(value, encoding="utf-8")
        os.replace(tmp, self.dir / key)

    def prune(self) -> None:
        if not self.dir.is_dir():
            return
        limit = time.time() - self.prune_days * 86400
        for f in self.dir.iterdir():
            try:
                if f.is_file() and f.stat().st_mtime < limit:
                    f.unlink()
            except OSError:
                pass
