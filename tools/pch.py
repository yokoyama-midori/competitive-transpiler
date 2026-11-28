"""ランタイムのプリコンパイル済みヘッダー（PCH）を、使う機能の組ごとに作って、使い回す。

PCH 版の C++ は `#include "runtime_<ハッシュ>.h"` を持つ。ハッシュは、使う機能の組（runtime/ORDER の
optional のファイルの選び方）から決まる。最初に必要になったとき、その組のヘッダーを作る。
"""

from __future__ import annotations

import re
import subprocess
import threading
import time
from pathlib import Path

from competitive_transpiler.runtime_lib import include_name, runtime_text, select

INCLUDE_RE = re.compile(r'#include "(runtime_\w+\.h)"')


class PchPool:
    def __init__(self, tmp: Path, cxx: list[str]) -> None:
        self.tmp = tmp
        self.cxx = cxx
        self.dirs: dict[str, Path | None] = {}
        self.locks: dict[str, threading.Lock] = {}
        self.lock = threading.Lock()
        self.builds = 0  # 作った PCH の数
        self.build_seconds = 0.0  # 作成にかかった時間の合計（各スレッドの実時間の和）

    def get(self, cpp: str, opt: str = "") -> Path | None:
        """cpp が #include するヘッダーの置き場所（-I に渡す）。作れなければ None（埋め込み版でビルドする）。

        オプションがヘッダーとソースで食い違うと g++ は PCH を無視するので、opt（-O0 / -O2）はソースと揃える。
        """
        m = INCLUDE_RE.search(cpp)
        assert m is not None, "PCH 版の C++ ではありません"
        header_name = m.group(1)
        key = f"{opt}/{header_name}"
        with self.lock:
            lock = self.locks.setdefault(key, threading.Lock())
        with lock:  # 同じ組のヘッダーを、複数のスレッドが同時に作らないようにする
            if key in self.dirs:
                return self.dirs[key]
            names = select(cpp)
            assert include_name(names) == header_name
            d = self.tmp / f"pch{opt}" / header_name.removesuffix(".h")
            d.mkdir(parents=True)
            header = d / header_name
            header.write_text(runtime_text(names), encoding="utf-8")
            t0 = time.perf_counter()
            r = subprocess.run(self.cxx + ([opt] if opt else []) + ["-x", "c++-header", str(header), "-o", str(header) + ".gch"],
                               capture_output=True, text=True)
            with self.lock:
                self.builds += 1
                self.build_seconds += time.perf_counter() - t0
            if r.returncode != 0:
                print(f"警告: PCH を作れなかったので、{key} は埋め込み版でビルドします:\n{r.stderr[:300]}")
            self.dirs[key] = d if r.returncode == 0 else None
            return self.dirs[key]
