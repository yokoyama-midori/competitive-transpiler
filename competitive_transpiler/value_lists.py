"""Use inline (std::vector) storage for lists that the program cannot share.

The rewrite runs after inference and is all-or-nothing for a program: if any
list could be observed through an alias, escape, or an operation that needs the
shared handle, the program keeps the shared representation.
"""

from __future__ import annotations

import ast
import dataclasses

from .inference_model import FuncInfo, Scope
from .types import INT, TList, TValueList, Type


def _eligible(t: Type) -> bool:
    """Whether a type can use the inline representation (int, or nested such lists)."""
    if t == INT:
        return True
    return type(t) is TList and _eligible(t.elem)


def _eligible_list(t: Type | None) -> bool:
    return t is not None and type(t) is TList and _eligible(t)


def _subtypes(t: Type):
    """Yield the Type values directly inside t."""
    if not dataclasses.is_dataclass(t):
        return
    for f in dataclasses.fields(t):
        v = getattr(t, f.name)
        for c in v if isinstance(v, tuple) else (v,):
            if isinstance(c, Type):
                yield c


def _has_list(t: Type) -> bool:
    return isinstance(t, TList) or any(_has_list(c) for c in _subtypes(t))


def _only_eligible_lists(t: Type) -> bool:
    """Whether every list inside t is an eligible list and lists are not nested in other containers."""
    if t == INT:
        return True
    if type(t) is TList:
        return _eligible(t) and _only_eligible_lists(t.elem)
    return not _has_list(t)


def _rewrite(t: Type) -> Type:
    if type(t) is TList and _eligible(t):
        return TValueList(_rewrite(t.elem))
    return t


def _creation(e: ast.expr) -> bool:
    """Whether e creates a new list (instead of aliasing an existing one)."""
    if isinstance(e, (ast.List, ast.ListComp)):
        return True
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mult):
        return True  # list repetition creates a new list
    return False


def _allowed(e: ast.expr, parent: ast.AST | None, parents: dict[int, ast.AST]) -> bool:
    if isinstance(parent, ast.Subscript) and parent.value is e:
        return not isinstance(parent.slice, ast.Slice)
    if isinstance(parent, ast.For) and parent.iter is e:
        return True
    if isinstance(parent, ast.comprehension) and parent.iter is e:
        return True
    if isinstance(parent, ast.Call):
        if isinstance(parent.func, ast.Name) and parent.func.id == "len" and len(parent.args) == 1 and parent.args[0] is e:
            return True
        return False
    if isinstance(parent, ast.Starred):
        call = parents.get(id(parent))
        return isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "print"
    if isinstance(parent, ast.Compare) and (parent.left is e or any(x is e for x in parent.comparators)):
        # Identity only: the address of an unshared value list is its identity.
        return all(isinstance(op, (ast.Is, ast.IsNot)) for op in parent.ops)
    if isinstance(parent, ast.Assign):
        if any(target is e for target in parent.targets):
            return True
        if parent.value is e:
            return isinstance(parent.targets[0], ast.Name) and _creation(e)
        return False
    if isinstance(parent, ast.AnnAssign):
        if parent.target is e:
            return True
        if parent.value is e:
            return isinstance(parent.target, ast.Name) and _creation(e)
        return False
    if isinstance(parent, ast.For) and parent.target is e:
        return False  # an iteration target copies the element: only safe for scalar elements
    if isinstance(parent, ast.ListComp) and parent.elt is e:
        return True
    if isinstance(parent, ast.List) and any(x is e for x in parent.elts):
        return True
    if isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Mult) and (parent.left is e or parent.right is e):
        return True
    return False


def _safe(tree: ast.Module, inf) -> bool:
    if inf.classes:
        return False
    for fi in inf.funcs.values():
        if any(_eligible_list(p.ty) for p in fi.params) or _eligible_list(fi.ret):
            return False
    types: set[Type] = set(inf.expr_types.values())
    for scope in _all_scopes(inf):
        for v in scope.all_vars():
            types.add(v.ty)
    for fi in inf.funcs.values():
        types.add(fi.ret)
        types.update(p.ty for p in fi.params)
    for t in types:
        if _has_list(t) and not _only_eligible_lists(t):
            return False
    parents: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node

    def type_of(e: ast.expr):
        return inf.expr_types.get(id(e))

    for e in ast.walk(tree):
        if not isinstance(e, ast.expr):
            continue
        t = type_of(e)
        if t is None or not _eligible_list(t):
            continue
        if not _allowed(e, parents.get(id(e)), parents):
            return False
    return True


def _all_scopes(inf) -> list[Scope]:
    scopes = [inf.module_scope]
    for fi in inf.funcs.values():
        if fi.scope is not None:
            scopes.append(fi.scope)
    scopes.extend(inf.comp_scopes.values())
    return scopes


def apply_value_lists(tree: ast.Module, inf) -> bool:
    """Rewrite eligible list types to TValueList when the program is safe.

    Returns whether the rewrite was applied.
    """
    if not _safe(tree, inf):
        return False
    source_exprs = {id(node) for node in ast.walk(tree) if isinstance(node, ast.expr)}
    for key, t in list(inf.expr_types.items()):
        if key in source_exprs:  # types of synthesized nodes stay shared
            inf.expr_types[key] = _rewrite(t)
    for scope in _all_scopes(inf):
        for v in scope.all_vars():
            v.ty = _rewrite(v.ty)
    for fi in inf.funcs.values():
        fi.ret = _rewrite(fi.ret)
        for p in fi.params:
            p.ty = _rewrite(p.ty)
    return True
