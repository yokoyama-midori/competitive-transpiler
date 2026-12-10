"""Loading the C++ runtime and selecting the features to use.

The runtime lives under `competitive_transpiler/runtime/`, split into files by feature. `ORDER` defines their order
and kind. Each file is a self-contained header (include guard, `#include "..."` for dependencies, `namespace pyrt { ... }`).
For a single-file output, the selected files are concatenated in ORDER, with includes of runtime files removed
(the guards remain).

An `ORDER` line is "file [optional] [triggers=name,name] [notriggers=name,name]".
  - A file with no annotation is always emitted (core).
  - `optional` files are emitted only when the generated C++ uses one of the feature's names.
    Feature names are names declared by the file (types, functions, constants) that do not appear in core files and
    start with an uppercase letter. Names declared by several files (operations that only add per-type overloads,
    such as `At` or `Len`) cannot be attributed by name alone, so they are not selected automatically; the file with
    the generic implementation of such an operation must be named with `triggers=`.
  - Files emitted together are determined by the file's leading `#include "name.h"` lines (outside `#if`), for
    optional files only.
  - `notriggers=` removes names from the feature names (names that only add overloads to functions in another file).
  - `triggers=` explicitly marks feature names. Use it when a core file also has the same name (overloads), or when
    several files declare the same name.

  - Files declared by a `libs/` library through `LIBS.module(..., runtime=(...))` are not selected by name
    (`triggers=` and `notriggers=` are unnecessary). Only when that library's functions or methods are used, the
    transpiler appends a `// pyrt-runtime: file...` line to the C++ and `select` reads it.

Selected files are concatenated in ORDER.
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
RUNTIME_MARK = "// pyrt-runtime:"  # appended to generated C++; lists files selected by declarations

WORD_RE = re.compile(r"[A-Za-z_]\w*")
COMMENT_RE = re.compile(r"//[^\n]*")
# Names declared directly in the namespace (types, using, functions, constants). Only unindented lines are considered.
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
    extra_triggers: list[str] = field(default_factory=list)  # explicit triggers when a core file has the same name (overloads)
    no_triggers: list[str] = field(default_factory=list)  # names excluded from feature names (only add overloads to another file)

    @property
    def text(self) -> str:
        return (RUNTIME_DIR / f"{self.name}.h").read_text(encoding="utf-8")


def unconditional_includes(text: str) -> list[str]:
    """Names of `#include "name.h"` lines outside `#if` (excluding whole-file include guards). Includes inside `#if` (used only with promote, etc.) are not included."""
    out: list[str] = []
    depth = 0
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"#ifndef COMPETITIVE_TRANSPILER_RUNTIME_\w+_H_$", s) or re.match(r"#endif\s*//\s*COMPETITIVE_TRANSPILER_RUNTIME_\w+_H_$", s):
            continue  # whole-file include guard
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
    """Modules in concatenation order. Errors if a file is missing from ORDER or does not exist."""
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
                raise RuntimeError(f"unknown runtime/ORDER entry: {line}")
        out.append(m)
    names = [m.name for m in out]
    on_disk = {p.stem for p in RUNTIME_DIR.glob("*.h")}
    if set(names) != on_disk or len(names) != len(set(names)):
        raise RuntimeError(f"runtime/ORDER and files on disk differ: {sorted(set(names) ^ on_disk)}")
    by_name = {m.name: m for m in out}
    for m in out:
        # Optional files emitted together, from unconditional `#include "file.h"` lines (outside #if)
        m.requires = [r for r in unconditional_includes(m.text) if r in by_name and by_name[r].optional]
    return tuple(out)


def declared_names(text: str) -> set[str]:
    names: set[str] = set()
    for rx in (TYPE_DECL_RE, USING_RE, FUNC_DECL_RE, VAR_DECL_RE):
        names |= {m.group(1) for m in rx.finditer(text)}
    return names - {"operator", "if", "for", "while", "switch", "return", "sizeof"}


@functools.cache
def triggers() -> dict[str, frozenset[str]]:
    """For each optional file, the set of names that indicate the feature is used.

    Names declared by several files (operations that only add per-type overloads, such as `At`, `Len`, and `ToInt`)
    cannot be attributed by name alone, so they are not selected automatically.
    The file with the generic implementation of such an operation is named with `triggers=`. Type and dedicated feature names
    are declared only by that file, so they are used as-is."""
    core: set[str] = set()  # words appearing in core files (as declarations or uses)
    for m in modules():
        if not m.optional:
            core |= set(WORD_RE.findall(COMMENT_RE.sub("", m.text)))  # words in comments do not count as uses
    # Only names starting with an uppercase letter (runtime naming convention; lowercase names are locals or noise).
    declared = LIBS.runtime_files()  # files selected by declarations are not selected by name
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
        raise RuntimeError(f"declared runtime file is missing: {sorted(unknown)}")
    return [m.name for m in modules() if not m.optional or m.name in chosen]


def runtime_text(names: list[str] | None = None) -> str:
    """The runtime concatenating files in names, or all files when None."""
    return joined(None if names is None else tuple(names))


LOCAL_INCLUDE_RE = re.compile(r'^#include "[^"]+\.h"[ \t]*\n', re.M)


def bundled_text(m: Module) -> str:
    """The body of one file when building a single-file runtime. Removes `#include "..."` of runtime files
    (the selected files are ordered by ORDER, so the includes are already present earlier), and
    full-line comments (the bundled output is size-sensitive). A comment line that ends with a backslash
    is kept: line splicing happens before comment removal in C++, so dropping it would change the meaning
    of the following line (and dropping a comment inside a backslash continuation would too)."""
    text = LOCAL_INCLUDE_RE.sub("", m.text)
    out: list[str] = []
    continues = False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("//") and not continues and not line.rstrip().endswith("\\"):
            continue
        out.append(line)
        continues = line.rstrip().endswith("\\")
    return "".join(out)


@functools.cache
def joined(names: tuple[str, ...] | None) -> str:
    mods = modules() if names is None else [m for m in modules() if m.name in set(names)]
    return "".join(bundled_text(m) for m in mods)


def include_name(names: list[str]) -> str:
    """Header name included by the precompiled-header build; distinct for each set of selected files."""
    h = hashlib.sha1(" ".join(names).encode()).hexdigest()[:10]
    return f"runtime_{h}.h"
