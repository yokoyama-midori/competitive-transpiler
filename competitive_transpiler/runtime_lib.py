"""Loading the C++ runtime and selecting the features to use.

The runtime lives under `competitive_transpiler/runtime/`, split into files by feature. `ORDER` defines their order
and kind. Each file is a self-contained header (include guard, `#include "..."` for dependencies, `namespace rt { ... }`).
For a single-file output, the selected files are concatenated in ORDER, with includes of runtime files removed
(the guards are removed).

An `ORDER` line is "file [optional] [triggers=name,name] [notriggers=name,name]".
  - A file with no annotation is always emitted (core).
  - `optional` files are emitted only when the generated C++ uses one of the feature's names.
    Feature names are names declared by the file (types, functions, constants) that do not appear in core files and
    start with an uppercase letter. Names declared by several files (operations that only add per-type overloads,
    such as `ToInt` or `ToFloat`) cannot be attributed by name alone, so they are not selected automatically; the file with
    the generic implementation of such an operation must be named with `triggers=`.
  - Files emitted together are determined by the file's leading `#include "name.h"` lines (outside `#if`), for
    optional files only.
  - `notriggers=` removes names from the feature names (names that only add overloads to functions in another file).
  - `triggers=` explicitly marks feature names. Use it when a core file also has the same name (overloads), or when
    several files declare the same name.

  - Files declared by a `libs/` library through `LIBS.module(..., runtime=(...))` are not selected by name
    (`triggers=` and `notriggers=` are unnecessary). Only when that library's functions or methods are used,
    the transpiler passes them to `select` as required files.

Selected files are concatenated in ORDER.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .cpp_tokens import LITERAL_PATTERN
from .libs import LIBS
from .runtime_index import prune

RUNTIME_DIR = Path(__file__).with_name("runtime")
WORD_RE = re.compile(r"[A-Za-z_]\w*")
COMMENT_RE = re.compile(r"//[^\n]*")
# Names declared directly in the namespace (types, using, functions, constants). Only unindented lines are considered.
TYPE_DECL_RE = re.compile(
    r"^(?:struct|class|union|enum class|enum)\s+(\w+)", re.M
)
USING_RE = re.compile(r"^using\s+(\w+)\s*=", re.M)
FUNC_DECL_RE = re.compile(
    r"^(?!\s)(?!return\b|template\b|namespace\b|#|//|\}|using\b|struct\b|class\b|union\b|enum\b)"
    r"[\w\[\]:<>,*&.\s]*?\b(\w+)\s*\(",
    re.M,
)
VAR_DECL_RE = re.compile(
    r"^(?:inline |static |constexpr |const )+[\w:<>,*&\s]*?\b(\w+)\s*(?:=|\{|;)",
    re.M,
)


@dataclass
class Module:
    name: str
    optional: bool = False
    requires: list[str] = field(default_factory=list)
    extra_triggers: list[str] = field(
        default_factory=list
    )  # explicit triggers when a core file has the same name (overloads)
    no_triggers: list[str] = field(
        default_factory=list
    )  # names excluded from feature names (only add overloads to another file)

    @property
    def text(self) -> str:
        return (RUNTIME_DIR / f"{self.name}.h").read_text(encoding="utf-8")


def unconditional_includes(text: str) -> list[str]:
    """Names of `#include "name.h"` lines outside `#if` (excluding whole-file include guards). Includes inside `#if` (used only with --bigint, etc.) are not included."""
    out: list[str] = []
    depth = 0
    for line in text.splitlines():
        s = line.strip()
        if re.match(
            r"#ifndef COMPETITIVE_TRANSPILER_RUNTIME_\w+_H_$", s
        ) or re.match(
            r"#endif\s*//\s*COMPETITIVE_TRANSPILER_RUNTIME_\w+_H_$", s
        ):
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
    for line in (
        (RUNTIME_DIR / "ORDER").read_text(encoding="utf-8").splitlines()
    ):
        parts = line.split()
        if not parts:
            continue
        m = Module(parts[0])
        for p in parts[1:]:
            if p == "optional":
                m.optional = True
            elif p.startswith("notriggers="):
                m.no_triggers = [
                    t for t in p[len("notriggers=") :].split(",") if t
                ]
            elif p.startswith("triggers="):
                m.extra_triggers = [
                    t for t in p[len("triggers=") :].split(",") if t
                ]
            else:
                raise RuntimeError(f"unknown runtime/ORDER entry: {line}")
        out.append(m)
    names = [m.name for m in out]
    on_disk = {p.stem for p in RUNTIME_DIR.glob("*.h")}
    if set(names) != on_disk or len(names) != len(set(names)):
        raise RuntimeError(
            f"runtime/ORDER and files on disk differ: {sorted(set(names) ^ on_disk)}"
        )
    by_name = {m.name: m for m in out}
    for m in out:
        # Optional files emitted together, from unconditional `#include "file.h"` lines (outside #if)
        m.requires = [
            r
            for r in unconditional_includes(m.text)
            if r in by_name and by_name[r].optional
        ]
    return tuple(out)


def declared_names(text: str) -> set[str]:
    names: set[str] = set()
    for rx in (TYPE_DECL_RE, USING_RE, FUNC_DECL_RE, VAR_DECL_RE):
        names |= {m.group(1) for m in rx.finditer(text)}
    return names - {
        "operator",
        "if",
        "for",
        "while",
        "switch",
        "return",
        "sizeof",
    }


@functools.cache
def triggers() -> dict[str, frozenset[str]]:
    """For each optional file, the set of names that indicate the feature is used.

    Names declared by several files (operations that only add per-type overloads, such as `ToInt` and `ToFloat`)
    cannot be attributed by name alone, so they are not selected automatically.
    The file with the generic implementation of such an operation is named with `triggers=`. Type and dedicated feature names
    are declared only by that file, so they are used as-is.
    """
    core: set[str] = (
        set()
    )  # words appearing in core files (as declarations or uses)
    for m in modules():
        if not m.optional:
            core |= set(
                WORD_RE.findall(COMMENT_RE.sub("", m.text))
            )  # words in comments do not count as uses
    # Only names starting with an uppercase letter (runtime naming convention; lowercase names are locals or noise).
    declared = (
        LIBS.runtime_files()
    )  # files selected by declarations are not selected by name
    optional = [m for m in modules() if m.optional and m.name not in declared]
    owned = {
        m.name: {n for n in declared_names(m.text) - core if n[0].isupper()}
        for m in optional
    }
    owners: dict[str, int] = {}
    for names in owned.values():
        for n in names:
            owners[n] = owners.get(n, 0) + 1
    return {
        m.name: frozenset(
            (
                {n for n in owned[m.name] if owners[n] == 1}
                | set(m.extra_triggers)
            )
            - set(m.no_triggers)
        )
        for m in optional
    }


def select(code: str | set[str], required: Iterable[str] = ()) -> list[str]:
    """Select runtime files in ORDER, including explicit and embedded dependencies."""
    words = set(WORD_RE.findall(code)) if isinstance(code, str) else code
    chosen = {name for name, names in triggers().items() if names & words}
    chosen.update(required)
    by_name = {m.name: m for m in modules()}
    todo = list(chosen)
    while todo:
        for r in by_name[todo.pop()].requires:
            if r not in chosen:
                chosen.add(r)
                todo.append(r)
    unknown = chosen - {m.name for m in modules()}
    if unknown:
        raise RuntimeError(
            f"declared runtime file is missing: {sorted(unknown)}"
        )
    return [m.name for m in modules() if not m.optional or m.name in chosen]


def runtime_text(
    names: list[str] | None = None,
    known_macros: dict[str, bool] | None = None,
    *,
    roots: set[str] | None = None,
    annotate: bool = False,
) -> str:
    """Concatenate the named runtime files, or all files when names is None.

    Evaluate preprocessor conditionals on known macros.
    """
    selected = names if names is not None else [m.name for m in modules()]
    replacements = (
        prune(selected, roots, known_macros or {}, annotate=annotate)
        if roots is not None
        else {}
    )
    return joined(selected, known_macros or {}, replacements, roots or set())


LOCAL_INCLUDE_RE = re.compile(r'^#include "[^"]+\.h"[ \t]*\n', re.M)


def _drop_guard(lines: list[str], stem: str) -> list[str]:
    """Remove the include guard of one file (useless once bundled into a single translation unit)."""
    guard = f"COMPETITIVE_TRANSPILER_RUNTIME_{stem.upper()}_H_"
    return [
        line
        for line in lines
        if line.strip() not in (f"#ifndef {guard}", f"#define {guard}")
        and not (line.strip().startswith("#endif") and guard in line)
    ]


def evaluate_conditionals(
    lines: list[str], known: dict[str, bool]
) -> list[str]:
    """Emit only the taken branch of `#ifdef`/`#ifndef` on known macros.

    Conditions on unknown macros (compiler/architecture switches) pass through verbatim,
    except inside a branch that is already known to be dead, where they are dropped too.
    An `#else` on an unknown condition is omitted when its branch becomes empty.
    """
    out: list[str] = []
    # Each frame is (known?, branch active, any branch taken so far); unknown
    # frames never suppress output.
    stack: list[tuple[bool, bool, bool]] = []

    def emitting() -> bool:
        return all(active for is_known, active, _ in stack if is_known)

    def emit(line: str) -> None:
        if emitting():
            out.append(line)

    for line in lines:
        t = line.strip()
        if t.startswith("#ifdef ") or t.startswith("#ifndef "):
            name = t.split()[1]
            if name in known:
                taken = (
                    known[name] if t.startswith("#ifdef") else not known[name]
                )
                stack.append((True, taken, taken))
                continue
            stack.append((False, True, True))
            emit(line)
        elif t.startswith("#if ") or t == "#if":
            value = _eval_cond(t[3:].strip(), known)
            if value is None:
                stack.append((False, True, True))
                emit(line)
            else:
                stack.append((True, value, value))
        elif t.startswith("#elif"):
            if stack and stack[-1][0]:
                value = _eval_cond(t[5:].strip(), known)
                _, _, any_taken = stack[-1]
                if value is None:
                    stack[-1] = (
                        False,
                        True,
                        True,
                    )  # undecidable from here on: keep verbatim
                    emit(line)
                else:
                    taken = value and not any_taken
                    stack[-1] = (True, taken, any_taken or taken)
            else:
                emit(line)
        elif t.startswith("#else"):
            if stack and stack[-1][0]:
                _, _, any_taken = stack[-1]
                stack[-1] = (True, not any_taken, True)
            else:
                emit(line)
        elif t.startswith("#endif"):
            if stack and stack[-1][0]:
                stack.pop()
            else:
                if stack:
                    stack.pop()
                if emitting() and out and out[-1].strip() == "#else":
                    out.pop()
                emit(line)
        elif emitting():
            out.append(line)
    return out


def _eval_cond(expr: str, known: dict[str, bool]) -> bool | None:
    """Evaluate a preprocessor condition, returning None for unknown macros.

    Supports defined(), macro names, `!`, `&&`, `||` and parentheses.
    """
    flat: list[str] = []
    for m in re.finditer(
        r"defined\s*\(\s*([A-Za-z_]\w*)\s*\)|defined\s+([A-Za-z_]\w*)|[A-Za-z_]\w*|[0-9]+|&&|\|\||!|\(|\)",
        expr,
    ):
        defined_name = m.group(1) or m.group(2)
        flat.append(f"defined({defined_name})" if defined_name else m.group())
    pos = 0

    def peek() -> str:
        return flat[pos] if pos < len(flat) else ""

    def take() -> str:
        nonlocal pos
        tok = flat[pos] if pos < len(flat) else ""
        pos += 1
        return tok

    def and3(a: bool | None, b: bool | None) -> bool | None:
        if a is False or b is False:
            return False
        return None if a is None or b is None else True

    def or3(a: bool | None, b: bool | None) -> bool | None:
        if a is True or b is True:
            return True
        return None if a is None or b is None else False

    def parse_or() -> bool | None:
        value = parse_and()
        while peek() == "||":
            take()
            value = or3(value, parse_and())
        return value

    def parse_and() -> bool | None:
        value = parse_not()
        while peek() == "&&":
            take()
            value = and3(value, parse_not())
        return value

    def parse_not() -> bool | None:
        if peek() == "!":
            take()
            inner = parse_not()
            return None if inner is None else not inner
        return parse_atom()

    def parse_atom() -> bool | None:
        tok = take()
        if tok == "(":
            value = parse_or()
            if take() != ")":
                raise ValueError("unbalanced parenthesis")
            return value
        if tok.startswith("defined("):
            return known.get(tok[8:-1])
        if tok.isdigit():
            return int(tok) != 0
        return known.get(tok) if tok else None

    try:
        return parse_or()
    except Exception:
        return None


def bundled_text(m: Module, known_macros: dict[str, bool], source: str) -> str:
    """Prepare one header for the single-file runtime.

    Drop local includes (already present in ORDER), the include guard, and
    inactive branches of known conditionals.
    """
    text = LOCAL_INCLUDE_RE.sub("", source)
    lines = text.splitlines(keepends=True)
    lines = _drop_guard(lines, m.name)
    lines = evaluate_conditionals(lines, known_macros)
    return "".join(lines)


def joined(
    names: list[str],
    known: dict[str, bool],
    replacements: dict[str, str],
    roots: set[str],
) -> str:
    all_mods = modules()
    selected = set(names)
    mods = [m for m in all_mods if m.name in selected]
    position = {m.name: i for i, m in enumerate(all_mods)}
    # Platform headers in prelude are only needed by the modules that use
    # them. The prelude tests these macros inside its platform conditionals.
    platform_macros = {
        "COMPETITIVE_TRANSPILER_OMIT_WINDOWS_H": not (
            selected & {"win_fiber", "os_fd"}
        ),
        "COMPETITIVE_TRANSPILER_OMIT_CONTEXT_HEADERS": "win_fiber"
        not in selected,
    }
    parts = []
    # Generated expressions can use these types independently of the runtime.
    includes = []
    if "function" in roots:
        includes.append("#include <functional>\n")
    if "array" in roots:
        includes.append("#include <array>\n")
    for m in mods:
        # A file's include guard counts as defined exactly when that file precedes this one in the bundle
        # (some headers use another file's guard macro as a feature test).
        guards = {
            f"COMPETITIVE_TRANSPILER_RUNTIME_{o.name.upper()}_H_": o.name
            in selected
            and position[o.name] < position[m.name]
            for o in all_mods
        }
        source = replacements[m.name] if m.name in replacements else m.text
        text = bundled_text(m, {**known, **guards, **platform_macros}, source)
        # Keep the system headers of optional modules ahead of compact
        # macros. Only lift the initial unconditional include block; never
        # cross a conditional, a macro definition, or a declaration.
        lines = text.splitlines(keepends=True)
        for i, line in enumerate(lines):
            if not line.strip() or line.lstrip().startswith("//"):
                continue
            if not re.fullmatch(r"\s*#include\s*<[\w./]+>\s*", line):
                break
            # The Complex alias is the prelude's only use of <complex>.
            if not (
                m.name == "prelude"
                and line.strip() == "#include <complex>"
                and "std::complex" not in text
            ):
                includes.append(line)
            lines[i] = ""
        parts.append("".join(lines))
    return "".join(dict.fromkeys(includes)) + "".join(parts)


# Match only the canonical header boundary, not arbitrary closing braces.
# Consume literals intact so comment markers and blank lines inside them survive.
_RUNTIME_EDIT = re.compile(
    LITERAL_PATTERN
    + r"|(?P<boundary>^}  // namespace rt\n(?:[ \t]*(?://[^\n]*)?\n)*namespace rt \{\n)"
    r"|(?P<standalone>^[ \t]*//[^\n]*(?:\n|$))"
    r"|(?P<trailing>[ \t]*//[^\n]*)"
    r"|(?P<block>/\*.*?\*/)",
    re.M | re.S,
)
_BLANKS = re.compile(
    LITERAL_PATTERN + r"|(?P<blank>^(?:[ \t]*\n){2,})", re.M | re.S
)


def clean_runtime(code: str) -> str:
    """Clean the bundled headers without reformatting the generated program."""

    def replace(match: re.Match[str]) -> str:
        if match.lastgroup == "string":
            return match[0]
        if match.lastgroup == "block":
            return " "  # Keep adjacent tokens separate.
        if match.lastgroup == "boundary":
            return "\n"
        return ""

    code = _RUNTIME_EDIT.sub(replace, code)
    code = _BLANKS.sub(lambda m: "\n" if m.lastgroup == "blank" else m[0], code)
    return code.strip("\n") + "\n"
