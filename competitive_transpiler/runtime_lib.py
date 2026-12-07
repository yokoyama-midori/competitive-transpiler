"""C++ のランタイムの読み込みと、使う機能の選択。

ランタイムは、`competitive_transpiler/runtime/` の下に、機能ごとのファイルに分けて置く。順序と種類は `ORDER` に書く。
ファイルは、それぞれ自己完結のヘッダーである（インクルードガード、必要なファイルへの `#include "…"`、`namespace pyrt { … }`）。
単一ファイルにするときは、選んだファイルを ORDER の順に連結し、ランタイムのファイルへの `#include` を除く（ガードは、そのまま残る）。

`ORDER` の 1 行は「ファイル名 [optional] [triggers=名前,名前] [notriggers=名前,名前]」。
  - 何も付けないファイルは、常に出力する（core）。
  - `optional` は、生成した C++ がその機能の名前を使うときだけ出力する。
    「その機能の名前」は、ファイルが宣言する名前（型、関数、定数）のうち、core のファイルに現れない、大文字で始まるもの。
    ただし、複数のファイルが宣言する名前（`At` や `Len` のような、型ごとのオーバーロードを足しているだけの操作）は、
    名前だけでは持ち主を決められないので、自動では使わない。その操作の汎用の実装を持つファイルは `triggers=` で明示する。
  - 一緒に出力するファイルは、ファイルの先頭の `#include "名前.h"`（`#if` の外のもの）で決まる（optional のものだけ）。
  - `notriggers=` は、機能の名前から外す名前（ほかのファイルの関数に、オーバーロードを足しているだけの名前）。
  - `triggers=` は、機能の名前を明示する。core のファイルにも同じ名前（オーバーロード）があるときや、
    複数のファイルが同じ名前を宣言しているときに書く。

  - `libs/` のライブラリが、`LIBS.module(..., runtime=(...))` で宣言したファイルは、名前からは選ばない（`triggers=` と
    `notriggers=` は不要）。そのライブラリの関数やメソッドを使ったときだけ、変換器が、C++ の末尾に `// pyrt-runtime: ファイル…`
    の行を置き、`select` がそこから読む。

出力するファイルは、`ORDER` の順に連結する。
"""

from __future__ import annotations

import functools
import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .libs import LIBS

RUNTIME_DIR = Path(__file__).with_name("runtime")
RUNTIME_MARK = "// pyrt-runtime:"  # 生成した C++ の末尾に置く、宣言で選んだファイルの一覧

WORD_RE = re.compile(r"[A-Za-z_]\w*")
COMMENT_RE = re.compile(r"//[^\n]*")
# 名前空間の直下で宣言される名前（型、using、関数、定数）。インデントのない行だけを見る
TYPE_DECL_RE = re.compile(r"^(?:struct|class|union|enum class|enum)\s+(\w+)", re.M)
USING_RE = re.compile(r"^using\s+(\w+)\s*=", re.M)
FUNC_DECL_RE = re.compile(r"^(?!\s)(?!return\b|template\b|namespace\b|#|//|\}|using\b|struct\b|class\b|union\b|enum\b)"
                          r"[\w\[\]:<>,*&.\s]*?\b(\w+)\s*\(", re.M)
VAR_DECL_RE = re.compile(r"^(?:inline |static |constexpr |const )+[\w:<>,*&\s]*?\b(\w+)\s*(?:=|\{|;)", re.M)


@dataclass
class Module:
    name: str
    optional: bool = False
    requires: list[str] = field(default_factory=list)
    extra_triggers: list[str] = field(default_factory=list)  # core にも同じ名前がある（オーバーロード）ときの、明示の指定
    no_triggers: list[str] = field(default_factory=list)  # 機能の名前から外す（ほかのファイルの関数に、オーバーロードを足しているだけの名前）

    @property
    def text(self) -> str:
        return (RUNTIME_DIR / f"{self.name}.h").read_text(encoding="utf-8")


def unconditional_includes(text: str) -> list[str]:
    """`#if` の外にある `#include "名前.h"` の名前（ファイル全体のインクルードガードは、数えない）。#if の中のもの（promote のときだけ読むものなど）は、含めない。"""
    out: list[str] = []
    depth = 0
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"#ifndef COMPETITIVE_TRANSPILER_RUNTIME_\w+_H_$", s) or re.match(r"#endif\s*//\s*COMPETITIVE_TRANSPILER_RUNTIME_\w+_H_$", s):
            continue  # ファイル全体のインクルードガード
        if s.startswith(("#if", "#ifdef", "#ifndef")):
            depth += 1
        elif s.startswith("#endif"):
            depth -= 1
        elif depth == 0:
            m = re.match(r'#include "([^"]+)\.h"', s)
            if m:
                out.append(m.group(1))
    return out


@functools.cache
def modules() -> tuple[Module, ...]:
    """連結する順序のモジュール。ORDER にないファイルや、ないファイルがあればエラー。"""
    out: list[Module] = []
    for line in (RUNTIME_DIR / "ORDER").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if not parts:
            continue
        m = Module(parts[0])
        for p in parts[1:]:
            if p == "optional":
                m.optional = True
            elif p.startswith("notriggers="):
                m.no_triggers = [t for t in p[len("notriggers="):].split(",") if t]
            elif p.startswith("triggers="):
                m.extra_triggers = [t for t in p[len("triggers="):].split(",") if t]
            else:
                raise RuntimeError(f"runtime/ORDER の指定が分かりません: {line}")
        out.append(m)
    names = [m.name for m in out]
    on_disk = {p.stem for p in RUNTIME_DIR.glob("*.h")}
    if set(names) != on_disk or len(names) != len(set(names)):
        raise RuntimeError(f"runtime/ORDER とファイルが一致しません: {sorted(set(names) ^ on_disk)}")
    by_name = {m.name: m for m in out}
    for m in out:
        # 無条件の `#include "ファイル.h"`（#if の外）のうち、optional のファイルが、一緒に出力するファイル
        m.requires = [r for r in unconditional_includes(m.text) if r in by_name and by_name[r].optional]
    return tuple(out)


def declared_names(text: str) -> set[str]:
    names: set[str] = set()
    for rx in (TYPE_DECL_RE, USING_RE, FUNC_DECL_RE, VAR_DECL_RE):
        names |= {m.group(1) for m in rx.finditer(text)}
    return names - {"operator", "if", "for", "while", "switch", "return", "sizeof"}


@functools.cache
def triggers() -> dict[str, frozenset[str]]:
    """optional のファイルごとの、「その機能を使っている」と判断する名前の集合。

    複数のファイルが宣言する名前（`At`、`Len`、`ToInt` のような、型ごとのオーバーロードを
    足しているだけの操作）は、名前だけでは持ち主を決められないので自動では使わない。
    その操作の汎用の実装を持つファイルは、`triggers=` で明示する。型や専用の機能の名前は、
    そのファイルだけが宣言するので、そのまま使う。
    """
    core: set[str] = set()  # core のファイルに（宣言か使用として）現れる単語
    for m in modules():
        if not m.optional:
            core |= set(WORD_RE.findall(COMMENT_RE.sub("", m.text)))  # コメントの単語は、使用とみなさない
    # 先頭が大文字の名前だけ（ランタイムの名前の付け方。小文字は、ローカル変数などの取りこぼし）
    declared = LIBS.runtime_files()  # 宣言で選ぶファイルは、名前からは選ばない
    optional = [m for m in modules() if m.optional and m.name not in declared]
    owned = {m.name: {n for n in declared_names(m.text) - core if n[0].isupper()} for m in optional}
    owners: dict[str, int] = {}
    for names in owned.values():
        for n in names:
            owners[n] = owners.get(n, 0) + 1
    return {m.name: frozenset(({n for n in owned[m.name] if owners[n] == 1} | set(m.extra_triggers))
                       - set(m.no_triggers))
            for m in optional}


def select(code: str, required: Iterable[str] = ()) -> list[str]:
    """Select runtime files in ORDER, including explicit and embedded dependencies."""
    words = set(WORD_RE.findall(code))
    chosen = {name for name, names in triggers().items() if names & words}
    chosen.update(required)
    for line in code.splitlines():
        if line.startswith(RUNTIME_MARK):
            chosen.update(line[len(RUNTIME_MARK):].split())
    by_name = {m.name: m for m in modules()}
    todo = list(chosen)
    while todo:
        for r in by_name[todo.pop()].requires:
            if r not in chosen:
                chosen.add(r)
                todo.append(r)
    unknown = chosen - {m.name for m in modules()}
    if unknown:
        raise RuntimeError(f"宣言されたランタイムのファイルがありません: {sorted(unknown)}")
    return [m.name for m in modules() if not m.optional or m.name in chosen]


def runtime_text(names: list[str] | None = None) -> str:
    """names のファイルを連結したランタイム。None なら、すべて。"""
    return joined(None if names is None else tuple(names))


LOCAL_INCLUDE_RE = re.compile(r'^#include "[^"]+\.h"[ \t]*\n', re.M)


def bundled_text(m: Module) -> str:
    """1 つのファイルの、単一ファイルにまとめるときの本文。ランタイムのファイルへの `#include "..."` を除く
    （選んだファイルは、ORDER の順に並べるので、include は、すでに前にある）。"""
    return LOCAL_INCLUDE_RE.sub("", m.text)


@functools.cache
def joined(names: tuple[str, ...] | None) -> str:
    mods = modules() if names is None else [m for m in modules() if m.name in set(names)]
    return "".join(bundled_text(m) for m in mods)


def include_name(names: list[str]) -> str:
    """PCH 版の C++ が #include するヘッダー名。選んだファイルの組ごとに別の名前にする。"""
    h = hashlib.sha1(" ".join(names).encode()).hexdigest()[:10]
    return f"runtime_{h}.h"
