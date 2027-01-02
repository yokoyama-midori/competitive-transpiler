"""Generate runtime/INDEX using libclang 20 and C++17.

uv run --with clang==20.1.5 python tools/build_runtime_index.py [--check]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from clang import cindex as clang
from clang.cindex import CursorKind as K

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from competitive_transpiler.runtime_index import (
    DIRECTORY,
    INDEX,
    VERSION,
    fingerprint,
)
from competitive_transpiler.runtime_lib import evaluate_conditionals, modules

RECORDS = {
    K.CLASS_DECL,
    K.STRUCT_DECL,
    K.CLASS_TEMPLATE,
    K.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION,
}
FUNCTIONS = {K.FUNCTION_DECL, K.FUNCTION_TEMPLATE, K.CXX_METHOD}
TYPE_ALIASES = {K.TYPE_ALIAS_DECL, K.TYPE_ALIAS_TEMPLATE_DECL}
SCALAR_TYPES = {
    clang.TypeKind.BOOL,
    clang.TypeKind.CHAR_U,
    clang.TypeKind.UCHAR,
    clang.TypeKind.CHAR16,
    clang.TypeKind.CHAR32,
    clang.TypeKind.USHORT,
    clang.TypeKind.UINT,
    clang.TypeKind.ULONG,
    clang.TypeKind.ULONGLONG,
    clang.TypeKind.UINT128,
    clang.TypeKind.CHAR_S,
    clang.TypeKind.SCHAR,
    clang.TypeKind.WCHAR,
    clang.TypeKind.SHORT,
    clang.TypeKind.INT,
    clang.TypeKind.LONG,
    clang.TypeKind.LONGLONG,
    clang.TypeKind.INT128,
    clang.TypeKind.FLOAT,
    clang.TypeKind.DOUBLE,
    clang.TypeKind.LONGDOUBLE,
    clang.TypeKind.NULLPTR,
    clang.TypeKind.FLOAT128,
    clang.TypeKind.HALF,
    clang.TypeKind.IBM128,
    clang.TypeKind.POINTER,
    clang.TypeKind.ENUM,
    clang.TypeKind.MEMBERPOINTER,
}


def blank_comments(source: bytes, tokens) -> bytes:
    """Replace comment tokens with spaces while keeping offsets and line breaks."""
    masked = bytearray(source)
    for token in tokens:
        if token.kind != clang.TokenKind.COMMENT:
            continue
        for offset in range(token.extent.start.offset, token.extent.end.offset):
            if masked[offset] not in b"\r\n":
                masked[offset] = 0x20
    return bytes(masked)


def directive_line(source: bytes, offset: int) -> bool:
    """Return whether `offset` lies in a preprocessor directive."""
    start = source.rfind(b"\n", 0, offset) + 1
    while True:
        end = source.find(b"\n", start)
        if end < 0:
            end = len(source)
        if source[start:end].lstrip().startswith(b"#"):
            return True
        if start == 0:
            return False
        previous_end = start - 1
        previous_start = source.rfind(b"\n", 0, previous_end) + 1
        if not source[previous_start:previous_end].rstrip().endswith(b"\\"):
            return False
        start = previous_start


def safe_conditionals(code: bytes, *, record: bool) -> bool:
    """Keep directives paired and account for branches absent from the AST."""
    stack: list[bool] = []  # whether each branch has seen its #else
    for line in code.splitlines():
        line = line.strip()
        if not line.startswith(b"#"):
            # All branches contribute lexical references, but Clang cannot
            # check initializers of static members in inactive branches.
            if record and stack and re.search(rb"\bstatic\b", line):
                return False
            continue
        directive = line[1:].strip()
        if re.fullmatch(
            rb"ifn?def\s+COMPETITIVE_TRANSPILER_INT_PROMOTE", directive
        ) or (
            record
            and re.fullmatch(
                rb"(?:if\s+.*\S|ifn?def\s+[A-Za-z_]\w*)", directive
            )
        ):
            stack.append(False)
        elif record and re.fullmatch(rb"elif\s+.*\S", directive):
            if not stack or stack[-1]:
                return False
        elif directive == b"else":
            if not stack or stack[-1]:
                return False
            stack[-1] = True
        elif directive == b"endif":
            if not stack:
                return False
            stack.pop()
        else:
            return False
    return not stack


def safe_static_member(decl, code: bytes) -> bool:
    """Return whether a data member has constant scalar initialization."""
    if decl.storage_class != clang.StorageClass.STATIC:
        return False
    if decl.type.get_canonical().kind not in SCALAR_TYPES:
        return False
    start = decl.extent.start.offset
    name = decl.location.offset
    if not 0 <= start <= name <= len(code):
        return False
    return re.search(rb"\bconstexpr\b", code[start:name]) is not None


def candidates(parent, source: bytes, code: bytes):
    """Yield independently removable whole lines inside runtime namespaces.

    `code` is `source` with comments blanked, so only real tokens affect
    whether a surrounding construct spans the candidate's line.
    """
    for decl in parent.get_children():
        if decl.kind == K.NAMESPACE:
            yield from candidates(decl, source, code)
            continue
        if decl.kind in RECORDS:
            yield from candidates(decl, source, code)
            # Static data members can have observable initialization effects
            # unless they are constant-expression scalars.
            if any(
                d.kind == K.VAR_DECL and not safe_static_member(d, code)
                for d in decl.get_children()
            ):
                continue
        elif decl.kind in TYPE_ALIASES:
            # Aliases inside records stay with the enclosing record.
            if parent.kind != K.NAMESPACE:
                continue
        elif decl.kind in FUNCTIONS:
            # Keep operators, special members, virtual dispatch and library
            # customization points that may be called without a named use.
            if not decl.spelling.isidentifier() or decl.spelling.startswith(
                "operator"
            ):
                continue
            if decl.kind == K.CXX_METHOD and decl.is_virtual_method():
                continue
            # External templates can invoke public protocol members (e.g.
            # SeedSequence::generate) without naming them in our sources.
            if (
                parent.kind in RECORDS
                and decl.access_specifier != clang.AccessSpecifier.PRIVATE
                and decl.spelling[0].islower()
            ):
                continue
            if decl.spelling in {
                "begin",
                "end",
                "swap",
                "get",
                "size",
                "data",
                "empty",
                "hash_value",
            }:
                continue
            if decl.semantic_parent != parent:
                continue
        else:
            continue
        if not decl.spelling:
            continue
        # Namespace-level declarations only matter while a live definition
        # refers to their name. Member declarations stay inside their record.
        if (
            decl.kind not in TYPE_ALIASES
            and not decl.is_definition()
            and parent.kind != K.NAMESPACE
        ):
            continue
        lo, hi = decl.extent.start.offset, decl.extent.end.offset
        start = source.rfind(b"\n", 0, lo) + 1
        end = source.find(b"\n", hi) + 1
        if (
            not end
            # Keep leading attributes in the removed range instead of
            # stranding them in front of the next declaration.
            or not re.fullmatch(
                rb"(?:[ \t]|\s*\[\[[^\]]*\]\])*", source[start:lo]
            )
            or not re.fullmatch(rb"\s*;?\s*(?://.*)?\n", source[hi:end])
        ):
            continue
        # Do not strand attributes, split directives, or cut through macros.
        # A directive ends at its newline, so its final token does not attach
        # to the following declaration.
        tail = code[:start].rstrip()
        if tail.endswith(b"\\") or (
            tail.endswith((b"]]", b")", b">"))
            and not directive_line(code, len(tail) - 1)
        ):
            continue
        if b"\\\n" in source[start:end]:
            continue
        if re.search(rb"^[ \t]*#", code[start:end], re.M) and (
            decl.kind not in FUNCTIONS | RECORDS
            or not safe_conditionals(
                code[start:end], record=decl.kind in RECORDS
            )
        ):
            continue
        yield start, end, decl.spelling


def binding(target, header):
    """Return a stable scope and spelling, or None for external/protocol names."""
    # Constructors, destructors and type references all follow the class.
    if target.kind in {K.CONSTRUCTOR, K.DESTRUCTOR}:
        target = target.semantic_parent
    if not target or not target.spelling.isidentifier():
        return None
    word = target.spelling
    owner = target.semantic_parent
    if not owner:
        return None
    if target.kind in {K.VAR_DECL, K.PARM_DECL} and owner.kind in FUNCTIONS | {
        K.CONSTRUCTOR,
        K.DESTRUCTOR,
    }:
        # A block can shadow another binding in the same function. Group by
        # declaration location, not function name, AST traversal order or USR.
        loc = target.location
        if len(word) > 2 and loc.file and loc.file.name == header:
            return ("local", Path(header).stem, loc.offset), word
        return None
    path = []
    if owner.kind in RECORDS:
        # Clang exposes constructor templates as FUNCTION_TEMPLATE rather
        # than CONSTRUCTOR, but they must still use the enclosing type's ID.
        if target.kind == K.FUNCTION_TEMPLATE and word == owner.spelling:
            return binding(owner, header)
        if target.kind not in {
            K.FIELD_DECL,
            K.CXX_METHOD,
            K.FUNCTION_TEMPLATE,
            K.VAR_DECL,
        }:
            return None
        if target.kind == K.CXX_METHOD and target.is_virtual_method():
            return None
        if word in {
            "begin",
            "end",
            "swap",
            "get",
            "size",
            "data",
            "empty",
            "hash_value",
            "generate",
            "min",
            "max",
            "result_type",
            "value_type",
            "param",
            "seed",
            "discard",
            "first",
            "second",
        }:
            return None
        while owner and owner.kind in RECORDS and owner.spelling:
            path.append("class:" + owner.spelling)
            owner = owner.semantic_parent
    while owner and owner.kind == K.NAMESPACE and owner.spelling:
        path.append(owner.spelling)
        owner = owner.semantic_parent
    if path and path[-1] == "rt" and owner and owner.kind == K.TRANSLATION_UNIT:
        return tuple(reversed(path)), word
    return None


def exported_names(ns, source, positions):
    """Map runtime declarations and resolved references to binding groups.

    Never infer ownership of members or dependent calls from spelling. Record
    the end byte of the identifier, not the cursor's (possibly qualified) range.
    """
    header = ns.location.file.name
    for cursor in ns.walk_preorder():
        if cursor.kind.is_declaration():
            target = cursor
        elif cursor.kind in {
            K.DECL_REF_EXPR,
            K.TYPE_REF,
            K.TEMPLATE_REF,
            K.NAMESPACE_REF,
            K.OVERLOADED_DECL_REF,
            K.MEMBER_REF,
            K.MEMBER_REF_EXPR,
            K.VARIABLE_REF,
        }:
            target = cursor.referenced
        else:
            continue
        if not target or not (key := binding(target, header)):
            continue
        loc = cursor.location
        if not loc.file or loc.file.name != header:
            continue
        word = key[1].encode()
        start = loc.offset
        if target.kind == K.DESTRUCTOR and source.startswith(b"~", start):
            start += 1
        if source.startswith(word, start):
            positions[start + len(word)].add(key)


def analyze(headers):
    clang.Config.set_library_file("/usr/lib/llvm-20/lib/libclang.so")
    resource = subprocess.check_output(
        ["clang++-20", "-print-resource-dir"], text=True
    ).strip()
    args = [
        "-std=c++17",
        f"-resource-dir={resource}",
        f"-I{DIRECTORY}",
        "-Wno-c++11-narrowing",
    ]
    unit = "".join(f'#include "{name}.h"\n' for name in headers)
    ranges = defaultdict(set)
    positions = defaultdict(lambda: defaultdict(set))
    words = {}
    without_comments = {}

    def record(root, mode: str) -> None:
        if root is None:
            raise RuntimeError(f"Missing translation unit cursor for {mode}")
        for ns in root.get_children():
            if ns.kind == K.NAMESPACE and ns.spelling == "rt":
                file = ns.location.file
                if file is None:
                    raise RuntimeError("Missing runtime namespace source file")
                name = Path(file.name).stem
                ranges[name].update(
                    candidates(ns, headers[name], without_comments[name])
                )
                exported_names(ns, headers[name], positions[name])

    def parse(source_name: str, source: str, flags: list[str]):
        tu = clang.Index.create().parse(
            source_name,
            args=args + flags,
            unsaved_files=[(source_name, source)],
        )
        for diagnostic in tu.diagnostics:
            if diagnostic.severity >= clang.Diagnostic.Error:
                raise RuntimeError(str(diagnostic))
        return tu

    for mode in ("PROMOTE", "WRAP", "CHECK"):
        flags = (
            [] if mode == "CHECK" else [f"-DCOMPETITIVE_TRANSPILER_INT_{mode}"]
        )
        tu = parse("runtime.cc", unit, flags)
        if not words:
            # Lex the original files, including branches inactive on the host.
            for name, source in headers.items():
                file = tu.get_file(str(DIRECTORY / f"{name}.h"))
                extent = clang.SourceRange.from_locations(
                    clang.SourceLocation.from_offset(tu, file, 0),
                    clang.SourceLocation.from_offset(tu, file, len(source)),
                )
                tokens = list(tu.get_tokens(extent=extent))
                words[name] = [
                    (t.location.offset, t.spelling)
                    for t in tokens
                    if t.kind == clang.TokenKind.IDENTIFIER
                ]
                without_comments[name] = blank_comments(source, tokens)
        record(tu.cursor, mode)
    # The multi-header unit defines the full exception value in
    # exception_detail.h, which excludes the lightweight definitions.
    light = parse("runtime_light.cc", '#include "exceptions.h"\n', [])
    record(light.cursor, "LIGHT")
    return ranges, words, positions


def make_module(ranges, words, symbols):
    # Attribute each reference to the innermost definition. Everything else
    # (including global initializers and implicit operations) is a root.
    definitions = []
    roots = set()
    stack = []
    tokens = iter(words)
    token = next(tokens, None)
    for start, end, name in sorted(ranges) + [(sys.maxsize, 0, "")]:
        while token and token[0] < start:
            offset, word = token
            while stack and stack[-1][1] <= offset:
                stack.pop()
            if word in symbols:
                (stack[-1][3] if stack else roots).add(word)
            token = next(tokens, None)
        if not name:
            break
        while stack and stack[-1][1] <= start:
            stack.pop()
        if stack and end > stack[-1][1]:
            raise ValueError(f"Overlapping runtime definitions near {name}")
        refs = {stack[-1][2]} if stack else set()
        entry = (start, end, name, refs)
        stack.append(entry)
        definitions.append(entry)
    return {
        "roots": sorted(roots),
        "definitions": [
            [start, end, name, sorted(refs - {name})]
            for start, end, name, refs in definitions
        ],
    }


def omission_groups(source: bytes, definitions):
    """Index overloads excluded by each feature guard using the bundler's rules."""
    macros = re.findall(
        rb"^#ifndef (COMPETITIVE_TRANSPILER_OMIT_\w+)$", source, re.M
    )
    if not macros or not definitions:
        return {}
    # Substitute byte offsets for ordinary lines so identical signatures in
    # different branches can be distinguished after conditional evaluation.
    lines = []
    offset = 0
    for line in source.splitlines(keepends=True):
        lines.append(
            line.decode() if line.lstrip().startswith(b"#") else str(offset)
        )
        offset += len(line)
    groups = {}
    for macro in sorted(set(macros)):
        name = macro.decode()
        removed = set(lines).difference(
            evaluate_conditionals(lines, {name: True})
        )
        starts = [start for start, *_ in definitions if str(start) in removed]
        if starts:
            groups[name] = starts
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    headers = {
        m.name: (DIRECTORY / f"{m.name}.h").read_bytes() for m in modules()
    }
    if any(b"##" in source for source in headers.values()):
        raise ValueError("Token pasting requires explicit dependency analysis")
    ranges, words, positions = analyze(headers)
    symbols = {name for spans in ranges.values() for _, _, name in spans}
    data = {
        "version": VERSION,
        "sha256": fingerprint(headers),
        "parser": "clang-20 c++17",
        "modules": {
            n: make_module(ranges[n], words[n], symbols) for n in headers
        },
    }
    scopes = {("rt",): 0}
    for name, module in data["modules"].items():
        omissions = omission_groups(headers[name], module["definitions"])
        if omissions:
            module["omissions"] = omissions
        # Validate exact token boundaries, including macro expansion locations.
        exports = defaultdict(list)
        for i, word in words[name]:
            end = i + len(word.encode())
            targets = positions[name].get(end)
            if targets and len(targets) == 1:
                path, spelling = next(iter(targets))
                if word == spelling:
                    exports[scopes.setdefault(path, len(scopes))].append(end)
        module["exports"] = exports
    if not any(m["exports"] for m in data["modules"].values()):
        raise ValueError("No runtime symbol positions found")
    # Keep one module per line so a header edit produces a localized diff.
    text = (
        json.dumps(data, separators=(",", ":")).replace(
            '"roots":', '\n"roots":'
        )
        + "\n"
    )
    if args.check:
        if INDEX.read_text() != text:
            raise SystemExit(
                "Stale runtime/INDEX: regenerate with tools/build_runtime_index.py"
            )
    else:
        INDEX.write_text(text, encoding="utf-8")
    print(f"{sum(map(len, ranges.values()))} definitions, {len(text)} bytes")


if __name__ == "__main__":
    main()
