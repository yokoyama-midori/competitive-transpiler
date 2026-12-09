"""Rewrite `@dataclass` classes into ordinary classes with methods generated from fields (an AST rewrite).

Generated: `__init__` (calling `__post_init__` last if present), `__repr__`, `__eq__`, `__lt__` / `__le__` /
`__gt__` / `__ge__` for `order=True`, and `__hash__` for `frozen=True` or `unsafe_hash=True`.
Methods already defined by the class are not generated (as in Python).
Assignment raising FrozenInstanceError for `frozen=True`, and functions such as `asdict`, are not supported.
Targets are module-level classes. Imports `from dataclasses import dataclass, field` are removed.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass as _dataclass


@_dataclass
class Field:
    name: str
    annotation: ast.expr | None
    default: ast.expr | None = None  # default value expression
    factory: ast.expr | None = None  # default_factory
    init: bool = True


def dataclass_decorator(d: ast.expr, names: set[str], modules: set[str]) -> ast.Call | bool:
    """If the decorator is dataclass, a Call with its keyword arguments (True when no arguments); otherwise False."""
    target = d.func if isinstance(d, ast.Call) else d
    ok = (isinstance(target, ast.Name) and target.id in names) or (
        isinstance(target, ast.Attribute) and target.attr == "dataclass" and isinstance(target.value, ast.Name)
        and target.value.id in modules)
    if not ok:
        return False
    return d if isinstance(d, ast.Call) else True


def keyword(call: ast.Call | bool, name: str, default: bool) -> bool:
    if call is True or call is False:
        return default
    for k in call.keywords:  # type: ignore[union-attr]
        if k.arg == name and isinstance(k.value, ast.Constant):
            return bool(k.value.value)
    return default


def is_classvar(a: ast.expr | None) -> bool:
    if a is None:
        return False
    if isinstance(a, ast.Subscript):
        a = a.value
    return (isinstance(a, ast.Name) and a.id == "ClassVar") or (isinstance(a, ast.Attribute) and a.attr == "ClassVar")


def parse_field(stmt: ast.AnnAssign, field_names: set[str], modules: set[str]) -> Field:
    f = Field(stmt.target.id, stmt.annotation)  # type: ignore[union-attr]
    v = stmt.value
    if v is None:
        return f
    call = v if isinstance(v, ast.Call) else None
    is_field = call is not None and (
        (isinstance(call.func, ast.Name) and call.func.id in field_names)
        or (isinstance(call.func, ast.Attribute) and call.func.attr == "field" and isinstance(call.func.value, ast.Name)
            and call.func.value.id in modules))
    if not is_field:
        f.default = v
        return f
    for k in call.keywords:  # type: ignore[union-attr]
        if k.arg == "default":
            f.default = k.value
        elif k.arg == "default_factory":
            f.factory = k.value
        elif k.arg == "init" and isinstance(k.value, ast.Constant):
            f.init = bool(k.value.value)
    return f


def desugar_dataclasses(tree: ast.Module) -> ast.Module:
    names: set[str] = set()  # dc from `from dataclasses import dataclass as dc`
    field_names: set[str] = set()
    modules: set[str] = set()
    drop: list[ast.stmt] = []
    for s in tree.body:
        if isinstance(s, ast.ImportFrom) and s.module == "dataclasses" and not s.level:
            if all(a.name in ("dataclass", "field") for a in s.names):
                names |= {a.asname or a.name for a in s.names if a.name == "dataclass"}
                field_names |= {a.asname or a.name for a in s.names if a.name == "field"}
                drop.append(s)
        elif isinstance(s, ast.Import) and all(a.name == "dataclasses" for a in s.names):
            modules |= {a.asname or "dataclasses" for a in s.names}
            drop.append(s)
    if not names and not modules:
        return tree
    registry: dict[str, tuple[list[Field], bool]] = {}  # dataclass name -> (fields, whether __post_init__ exists)
    for s in tree.body:
        if not isinstance(s, ast.ClassDef) or len(s.decorator_list) != 1:
            continue
        opts = dataclass_decorator(s.decorator_list[0], names, modules)
        if opts is False:
            continue
        convert(s, opts, field_names, modules, registry)
    tree.body = [s for s in tree.body if s not in drop]
    return tree


def convert(cls: ast.ClassDef, opts, field_names: set[str], modules: set[str], registry) -> None:
    fields: list[Field] = []
    post_init = False
    for b in cls.bases:  # if a base is a dataclass, list its fields first
        if isinstance(b, ast.Name) and b.id in registry:
            fields = [Field(f.name, f.annotation, f.default, f.factory, f.init) for f in registry[b.id][0]]
            post_init = registry[b.id][1]
    body: list[ast.stmt] = []
    for stmt in cls.body:
        if (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name)
                and not is_classvar(stmt.annotation)):
            f = parse_field(stmt, field_names, modules)
            fields = [x for x in fields if x.name != f.name] + [f] if any(x.name == f.name for x in fields) else fields + [f]
            continue  # field declarations move to __init__
        body.append(stmt)
    defined = {s.name for s in body if isinstance(s, ast.FunctionDef)}
    post_init = post_init or "__post_init__" in defined
    name = cls.name
    order = keyword(opts, "order", False)
    frozen = keyword(opts, "frozen", False)
    gen: list[str] = []
    if keyword(opts, "init", True) and "__init__" not in defined:
        params = ["self"]
        lines: list[str] = []
        for f in fields:
            if not f.init:
                if f.default is not None:
                    lines.append(f"self.{f.name} = {ast.unparse(f.default)}")
                continue
            ann = f": {ast.unparse(f.annotation)}" if f.annotation is not None else ""
            if f.factory is not None:
                params.append(f"{f.name}{ann} = None")
                fac = f.factory
                literal = {"list": "[]", "dict": "{}", "set": "set()"}  # the type is decided by the annotation and conditional-expression join
                if isinstance(fac, ast.Lambda):
                    call = ast.unparse(fac.body)
                elif isinstance(fac, ast.Name) and fac.id in literal:
                    call = literal[fac.id]
                else:
                    call = f"{ast.unparse(fac)}()"
                lines.append(f"self.{f.name} = {f.name} if {f.name} is not None else {call}")
            else:
                dflt = f" = {ast.unparse(f.default)}" if f.default is not None else ""
                params.append(f"{f.name}{ann}{dflt}")
                lines.append(f"self.{f.name} = {f.name}")
        if post_init:
            lines.append("self.__post_init__()")
        gen.append(f"def __init__({', '.join(params)}):\n    " + "\n    ".join(lines or ["pass"]))
    shown = [f for f in fields]
    if keyword(opts, "repr", True) and "__repr__" not in defined:
        parts = ", ".join(f"{f.name}={{self.{f.name}!r}}" for f in shown)
        gen.append(f'def __repr__(self):\n    return f"{name}({parts})"')
    eq = keyword(opts, "eq", True)
    key = ", ".join(f"self.{f.name}" for f in shown)
    other_key = ", ".join(f"other.{f.name}" for f in shown)
    if eq and "__eq__" not in defined:
        cond = " and ".join(f"self.{f.name} == other.{f.name}" for f in shown) or "True"
        gen.append(f"def __eq__(self, other):\n    if not isinstance(other, {name}):\n        return False\n    return {cond}")
    if order:
        for op, method in (("<", "__lt__"), ("<=", "__le__"), (">", "__gt__"), (">=", "__ge__")):
            if method not in defined:
                gen.append(f"def {method}(self, other):\n    return ({key},) {op} ({other_key},)")
    if (frozen and eq or keyword(opts, "unsafe_hash", False)) and "__hash__" not in defined:
        gen.append(f"def __hash__(self):\n    return hash(({key},))")
    for src in gen:
        method = ast.parse(src).body[0]
        ast.copy_location(method, cls)
        for n in ast.walk(method):
            if hasattr(n, "lineno"):
                n.lineno = cls.lineno
                n.end_lineno = cls.lineno
        body.append(method)
    cls.body = body or [ast.Pass()]
    cls.decorator_list = []
    registry[name] = (fields, post_init)
