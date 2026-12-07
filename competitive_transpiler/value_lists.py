"""Use inline (std::vector) storage for lists that the program cannot share.

The rewrite runs after inference and is all-or-nothing for the lists it
converts: a list type becomes TValueList only when the program never aliases,
escapes, copies, or moves that list. Shared lists of other element types (for
example list[str] from input().split()) may coexist with value lists as long as
the two representations never mix in one expression or variable.
"""

from __future__ import annotations

import ast
import dataclasses

from .inference_model import Scope
from .types import BYTES, BOOL, FLOAT, INT, STR, TList, TValueList, Type

# Element types that may keep the shared representation while int lists use the
# inline one. Lists of these values never interact with the int-list rewrite.
_SHARED_LEAVES = (STR, FLOAT, BYTES, BOOL)


def _eligible(t: Type) -> bool:
    """Whether a type can use the inline representation (int, or nested such lists)."""
    if t == INT:
        return True
    return type(t) is TList and _eligible(t.elem)


def _eligible_list(t: Type | None) -> bool:
    return t is not None and type(t) is TList and _eligible(t)


def _value_outer(t: Type | None) -> bool:
    return _eligible_list(t) and isinstance(t.elem, TList) and _eligible_list(t.elem)


def _rewrite(t: Type) -> Type:
    if type(t) is TList and _eligible(t):
        return TValueList(_rewrite(t.elem))
    return t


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
    """Whether lists inside t are either eligible or shared lists of leaf values."""
    if t == INT:
        return True
    if type(t) is TList:
        if _eligible(t):
            return _only_eligible_lists(t.elem)
        return t.elem in _SHARED_LEAVES
    return not _has_list(t)


def _creation(e: ast.expr) -> bool:
    """Whether e creates a new list (instead of aliasing an existing one)."""
    if isinstance(e, (ast.List, ast.ListComp)):
        return True
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mult):
        return True  # list repetition creates a new list
    return False


def _direct_body_assigns(node: ast.For):
    for st in node.body:
        if (isinstance(st, ast.Assign) and len(st.targets) == 1
                and isinstance(st.targets[0], ast.Name)
                and isinstance(st.value, ast.Subscript)
                and not isinstance(st.value.slice, ast.Slice)):
            yield st


def _bound_names(root: ast.AST) -> set[str]:
    names: set[str] = set()
    for n in ast.walk(root):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, (ast.For, ast.AsyncFor)) and isinstance(n.target, ast.Name):
            names.add(n.target.id)
        elif isinstance(n, ast.comprehension) and isinstance(n.target, ast.Name):
            names.add(n.target.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for alias in n.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        elif isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            names.add(n.target.id)
    return names


def _binds(root: ast.AST, name: str, exclude: ast.AST | None = None) -> bool:
    skipped = {id(x) for x in ast.walk(exclude)} if exclude is not None else set()
    for n in ast.walk(root):
        if id(n) in skipped:
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id == name:
            return True
        if isinstance(n, (ast.For, ast.AsyncFor)) and isinstance(n.target, ast.Name) and n.target.id == name:
            return True
        if isinstance(n, ast.comprehension) and isinstance(n.target, ast.Name) and n.target.id == name:
            return True
        if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name) and n.target.id == name:
            return True
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for alias in n.names:
                if (alias.asname or alias.name.split(".")[0]) == name:
                    return True
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == name:
            return True
        if isinstance(n, ast.ExceptHandler) and n.name == name:
            return True
    return False


def _mutates_or_escapes(body: list[ast.stmt], base: str, slot_types: dict[int, Type]) -> bool:
    """Whether body can rebind, resize, or pass |base| away."""
    for n in ast.walk(ast.Module(body=body, type_ignores=[])):
        if isinstance(n, (ast.Assign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in targets:
                if isinstance(t, ast.Name) and t.id == base:
                    return True
                if (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == base
                        and isinstance(n, ast.Assign) and _eligible_list(slot_types.get(id(n.value)))):
                    return True  # may replace an element, invalidating an alias into it
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == base:
                return True  # a method on the list may resize it
            for a in [*n.args, *(k.value for k in n.keywords)]:
                for x in ast.walk(a):
                    if isinstance(x, ast.Name) and x.id == base:
                        return True  # passing the list to a call may retain or resize it
    return False


def _uses_outside(root: ast.AST, node: ast.AST, name: str) -> bool:
    inside = {id(x) for x in ast.walk(node)}
    for x in ast.walk(root):
        if isinstance(x, ast.Name) and x.id == name and id(x) not in inside:
            return True
    return False


def _collect_aliases(tree: ast.Module, inf) -> tuple[set[int], set[int]] | None:
    """Find element alias assignments and iteration aliases that can be substituted."""
    assigns: set[int] = set()
    iters: set[int] = set()
    slot_types = inf.expr_types

    def type_of(e: ast.expr):
        return inf.expr_types.get(id(e))

    for node in ast.walk(tree):
        if not isinstance(node, ast.For):
            continue
        # `for row in c`: the target aliases an element of a value list.
        if (isinstance(node.target, ast.Name) and isinstance(node.iter, ast.Name)
                and _value_outer(type_of(node.iter))):
            row = node.target.id
            body = ast.Module(body=node.body, type_ignores=[])
            if (not _binds(body, row) and not _uses_outside(tree, node, row)
                    and not _mutates_or_escapes(node.body, node.iter.id, slot_types)):
                iters.add(id(node))
        for st in _direct_body_assigns(node):
            target = st.targets[0]
            name = target.id
            sub = st.value
            if not isinstance(sub, ast.Subscript):
                continue
            if not _eligible_list(type_of(sub)) or not _value_outer(type_of(sub.value)):
                continue
            if not isinstance(sub.value, ast.Name) or not isinstance(sub.slice, (ast.Name, ast.Constant)):
                continue
            base = sub.value.id
            body = ast.Module(body=node.body, type_ignores=[])
            if isinstance(sub.slice, ast.Name) and _binds(body, sub.slice.id):
                continue
            if _binds(body, name, exclude=st):
                continue  # the alias is rebound
            if _uses_outside(tree, node, name):
                continue
            if _mutates_or_escapes(node.body, base, slot_types):
                continue
            assigns.add(id(st))
    return assigns, iters


def _allowed(e: ast.expr, parent: ast.AST | None, parents: dict[int, ast.AST],
             aliases: set[int], iter_aliases: set[int], slot_types: dict[int, Type]) -> bool:
    if isinstance(parent, ast.Subscript) and parent.value is e:
        return not isinstance(parent.slice, ast.Slice)
    if isinstance(parent, ast.For) and parent.iter is e:
        return True
    if isinstance(parent, ast.For) and parent.target is e:
        return id(parent) in iter_aliases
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
            return isinstance(parent.targets[0], ast.Name) and (_creation(e) or id(parent) in aliases)
        return False
    if isinstance(parent, ast.AnnAssign):
        if parent.target is e:
            return True
        if parent.value is e:
            return isinstance(parent.target, ast.Name) and _creation(e)
        return False
    if isinstance(parent, ast.ListComp) and parent.elt is e:
        return True
    if isinstance(parent, ast.List) and any(x is e for x in parent.elts):
        return True
    if isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Mult) and (parent.left is e or parent.right is e):
        return True
    return False


def _safe(tree: ast.Module, inf, aliases: set[int], iter_aliases: set[int]) -> bool:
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
    # A value list must not flow into a shared list variable or slot.
    name_types: dict[str, list[Type]] = {}
    for scope in _all_scopes(inf):
        for v in scope.all_vars():
            name_types.setdefault(v.name, []).append(v.ty)
    for node in ast.walk(tree):
        value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
        if value is None or not _eligible_list(inf.expr_types.get(id(value))):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for t in targets:
            if isinstance(t, ast.Name):
                target_type = inf.expr_types.get(id(t))
                if target_type is not None:
                    if not _eligible_list(target_type):
                        return False
                elif any(isinstance(vt, TList) and not _eligible(vt) for vt in name_types.get(t.id, ())):
                    return False
            elif isinstance(t, ast.Subscript):
                if not _eligible_list(inf.expr_types.get(id(t))):
                    return False
    parents: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
    for e in ast.walk(tree):
        if not isinstance(e, ast.expr):
            continue
        t = inf.expr_types.get(id(e))
        if t is None or not _eligible_list(t):
            continue
        if not _allowed(e, parents.get(id(e)), parents, aliases, iter_aliases, inf.expr_types):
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
    """Rewrite eligible list types to TValueList when the program is safe."""
    found = _collect_aliases(tree, inf)
    if found is None:
        return False
    aliases, iter_aliases = found
    if not _safe(tree, inf, aliases, iter_aliases):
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
    inf.value_aliases = aliases
    inf.value_iter_aliases = iter_aliases
    return True
