"""Rewrite `NamedTuple` and `namedtuple` into ordinary classes with methods generated from fields (an AST rewrite).

    class Item(NamedTuple): name: str; qty: int = 1       Item = namedtuple("Item", "name qty", defaults=[1])
    Item = NamedTuple("Item", [("name", str), ("qty", int)])

Generated: `__init__`, `__repr__`, `__eq__`, `__lt__`, etc., `__hash__`, `__len__`, `__getitem__`, and `__iter__`.
The field list goes into `PassFacts.nt_fields` for later stages. The transpiler uses it to unpack `a, b = p` and to
handle constant indexing (`p[0]`) with the field types. Comparison with a normal tuple, `_replace`, and `_asdict`
are not supported.
"""

from __future__ import annotations

import ast

from .passes_facts import PassFacts


def is_named(e: ast.expr, name: str, names: set[str], modules: set[str]) -> bool:
    return (isinstance(e, ast.Name) and e.id in names) or (
        isinstance(e, ast.Attribute) and e.attr == name and isinstance(e.value, ast.Name) and e.value.id in modules)


def build(name: str, fields: list[tuple[str, str | None, str | None]], extra: list[ast.stmt], lineno: int) -> ast.ClassDef:
    """fields is a sequence of (name, annotation source, default source)."""
    params = ["self"] + [f"{n}{': ' + a if a else ''}{' = ' + d if d else ''}" for n, a, d in fields]
    init = "\n        ".join([f"self.{n} = {n}" for n, _, _ in fields] or ["pass"])
    key = "".join(f"self.{n}, " for n, _, _ in fields)
    other = "".join(f"other.{n}, " for n, _, _ in fields)
    cond = " and ".join(f"self.{n} == other.{n}" for n, _, _ in fields) or "True"
    shown = ", ".join(f"{n}={{self.{n}!r}}" for n, _, _ in fields)
    src = f"class {name}:\n"
    src += f"    def __init__({', '.join(params)}):\n        {init}\n"
    src += f'    def __repr__(self):\n        return f"{name}({shown})"\n'
    src += f"    def __eq__(self, other):\n        if not isinstance(other, {name}):\n            return False\n        return {cond}\n"
    for op, m in (("<", "__lt__"), ("<=", "__le__"), (">", "__gt__"), (">=", "__ge__")):
        src += f"    def {m}(self, other):\n        return ({key}) {op} ({other})\n"
    src += f"    def __hash__(self):\n        return hash(({key}))\n"
    src += f"    def __len__(self):\n        return {len(fields)}\n"
    src += f"    def __getitem__(self, i):\n        return ({key})[i]\n"
    src += f"    def __iter__(self):\n        return iter([{', '.join('self.' + n for n, _, _ in fields)}])\n"
    cls = ast.parse(src).body[0]
    assert isinstance(cls, ast.ClassDef)
    methods = {m.name for m in extra if isinstance(m, ast.FunctionDef)}
    cls.body = [m for m in cls.body if not (isinstance(m, ast.FunctionDef) and m.name in methods)] + extra
    for n in ast.walk(cls):
        if hasattr(n, "lineno"):
            n.lineno = lineno
            n.end_lineno = lineno
    return cls


def split_names(spec: ast.expr) -> list[str] | None:
    """Field names from namedtuple's second argument ("a b", "a, b", or ["a", "b"])."""
    if isinstance(spec, ast.Constant) and isinstance(spec.value, str):
        return spec.value.replace(",", " ").split()
    if isinstance(spec, (ast.List, ast.Tuple)) and all(isinstance(e, ast.Constant) and isinstance(e.value, str)
                                                       for e in spec.elts):
        return [e.value for e in spec.elts]  # type: ignore[attr-defined]
    return None


def desugar_namedtuples(tree: ast.Module, facts: PassFacts | None = None) -> ast.Module:
    facts = facts or PassFacts()
    nt_names: set[str] = set()  # names of NamedTuple (typing)
    plain_names: set[str] = set()  # names of namedtuple (collections)
    modules: set[str] = set()  # names imported for typing and collections
    mod_of: dict[str, str] = {}
    for s in tree.body:
        if isinstance(s, ast.ImportFrom) and not s.level:
            if s.module == "typing":
                nt_names |= {a.asname or a.name for a in s.names if a.name == "NamedTuple"}
            elif s.module == "collections":
                plain_names |= {a.asname or a.name for a in s.names if a.name == "namedtuple"}
                s.names = [a for a in s.names if a.name != "namedtuple"]
        elif isinstance(s, ast.Import):
            for a in s.names:
                if a.name in ("typing", "collections"):
                    modules.add(a.asname or a.name)
                    mod_of[a.asname or a.name] = a.name
    if not (nt_names or plain_names or modules):
        return tree

    def is_nt_base(b: ast.expr) -> bool:
        return is_named(b, "NamedTuple", nt_names, {m for m in modules if mod_of[m] == "typing"})

    def is_plain_call(v: ast.expr) -> bool:
        return isinstance(v, ast.Call) and is_named(v.func, "namedtuple", plain_names,
                                                    {m for m in modules if mod_of[m] == "collections"})

    def is_typed_call(v: ast.expr) -> bool:
        return isinstance(v, ast.Call) and is_nt_base(v.func)

    out: list[ast.stmt] = []
    for s in tree.body:
        if isinstance(s, ast.ClassDef) and len(s.bases) == 1 and is_nt_base(s.bases[0]) and not s.keywords:
            fields: list[tuple[str, str | None, str | None]] = []
            rest: list[ast.stmt] = []
            for st in s.body:
                if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                    fields.append((st.target.id, ast.unparse(st.annotation),
                                   ast.unparse(st.value) if st.value is not None else None))
                else:
                    rest.append(st)
            out.append(build(s.name, fields, rest, s.lineno))
            facts.nt_fields[s.name] = [n for n, _, _ in fields]
            continue
        if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                and isinstance(s.value, ast.Call) and s.value.args
                and isinstance(s.value.args[0], ast.Constant) and isinstance(s.value.args[0].value, str)):
            call = s.value
            name = s.targets[0].id
            if is_plain_call(call) and len(call.args) >= 2:
                names = split_names(call.args[1])
                if names is not None:
                    defaults = next((k.value for k in call.keywords if k.arg == "defaults"), None)
                    dvals = [ast.unparse(e) for e in defaults.elts] if isinstance(defaults, (ast.List, ast.Tuple)) else []
                    pad = [None] * (len(names) - len(dvals)) + dvals
                    out.append(build(name, [(n, None, d) for n, d in zip(names, pad)], [], s.lineno))
                    facts.nt_fields[name] = list(names)
                    continue
            if is_typed_call(call) and len(call.args) == 2 and isinstance(call.args[1], (ast.List, ast.Tuple)):
                pairs = [e.elts for e in call.args[1].elts if isinstance(e, ast.Tuple) and len(e.elts) == 2]
                if len(pairs) == len(call.args[1].elts) and all(isinstance(p[0], ast.Constant) for p in pairs):
                    out.append(build(name, [(p[0].value, ast.unparse(p[1]), None) for p in pairs], [], s.lineno))  # type: ignore[attr-defined]
                    facts.nt_fields[name] = [p[0].value for p in pairs]  # type: ignore[attr-defined]
                    continue
        out.append(s)
    tree.body = out
    return tree
