"""Rewrite the pattern of storing a bound method in a variable and only calling it into a method call (an AST rewrite).

    input = io.BytesIO(os.read(0, 1 << 16)).readline        __bm_input = io.BytesIO(os.read(0, 1 << 16))
    x = input()                                      →       x = __bm_input.readline()
    push = stack.append
    push(1)                                          →       stack.append(1)

Targets are statements `f = expr.method` in a scope (module or function) that satisfy all of the following:
  - f is not assigned elsewhere in the scope and is not a parameter or a global/nonlocal name.
  - Every read of f is in function-call position (`f(...)`).
  - expr is a call (evaluated once into a temporary) or a name assigned exactly once in that scope
    (for a name, rewrite to `name.method(...)`; otherwise a later different value would change the meaning).
Tuple assignments capture each receiver at assignment time.
Attributes of standard-library modules (`x = math.sqrt`, etc.) are handled elsewhere and are not handled here.
Statements that do not satisfy the conditions are left as-is (passing the function as a value, e.g. `map(f, ...)`,
remains unsupported).
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import count_binds, stmt_lists


def scope_nodes(scope: ast.AST) -> list[ast.AST]:
    return list(ast.walk(scope))


def parameter_names(scope: ast.AST) -> set[str]:
    """Names bound as parameters of a function scope."""
    if not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return set()
    a = scope.args
    return {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]}


def stable_receiver(scope: ast.AST, bindings: list[ast.AST], name: str) -> bool:
    """Whether name keeps one value for the whole call: a local assigned once, or a parameter never rebound."""
    n = count_binds(bindings, name)
    return n == 1 or (n == 2 and name in parameter_names(scope))


def method_aliases(stmt: ast.stmt) -> list[tuple[ast.Name, ast.Attribute]]:
    if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
        return []
    target = stmt.targets[0]
    if isinstance(target, ast.Name) and isinstance(stmt.value, ast.Attribute):
        return [(target, stmt.value)]
    if isinstance(target, ast.Tuple) and isinstance(stmt.value, ast.Tuple):
        if len(target.elts) != len(stmt.value.elts) or not all(isinstance(x, ast.Name) for x in target.elts):
            return []
        return [(name, value) for name, value in zip(target.elts, stmt.value.elts)
                if isinstance(name, ast.Name) and isinstance(value, ast.Attribute)]
    return []


def scope_bodies(scope: ast.Module | ast.FunctionDef) -> list[list[ast.stmt]]:
    """Return statement lists in this scope, including control-flow blocks."""
    result = []

    def visit(body: list[ast.stmt]) -> None:
        result.append(body)
        for stmt in body:
            if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for child in stmt_lists(stmt):
                    visit(child)

    visit(scope.body)
    return result


def rewrite_scope(scope: ast.Module | ast.FunctionDef, imported: set[str],
                  class_attrs: set[str], gen: NameGen) -> bool:
    nodes = scope_nodes(scope)
    # A method declaration binds its name in the class, outside this scope.
    class_methods = {id(member) for node in nodes if isinstance(node, ast.ClassDef)
                     for member in node.body if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))}
    bindings = [node for node in nodes if id(node) not in class_methods]
    changed = False
    for body in scope_bodies(scope):
        for stmt in list(body):
            aliases = method_aliases(stmt)
            aliases = [(name, value) for name, value in aliases
                       if any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                              and node.func.id == name.id for node in nodes)]
            if not aliases:
                continue
            if isinstance(stmt.targets[0], ast.Tuple):
                target_names = [t.id for t in stmt.targets[0].elts if isinstance(t, ast.Name)]
                if len(target_names) != len(set(target_names)):
                    continue
            plans = []
            for name, value in aliases:
                obj = value.value
                # A class attribute can be rebound after the method is captured.
                if value.attr in class_attrs:
                    break
                if count_binds(bindings, name.id) != 1:
                    break
                if isinstance(obj, ast.Call):
                    capture = True
                elif isinstance(obj, ast.Name) and obj.id not in imported:
                    capture = isinstance(stmt.value, ast.Tuple) or body is not scope.body
                    if not capture and not stable_receiver(scope, bindings, obj.id):
                        break
                else:
                    break
                calls = [node for node in nodes if isinstance(node, ast.Call)
                         and isinstance(node.func, ast.Name) and node.func.id == name.id]
                callee_ids = {id(call.func) for call in calls}
                if any(isinstance(node, ast.Name) and node.id == name.id and isinstance(node.ctx, ast.Load)
                       and id(node) not in callee_ids for node in nodes):
                    break
                plans.append((name, value, calls, capture))
            else:
                captures = []
                receivers = {}
                if isinstance(stmt.targets[0], ast.Tuple) and isinstance(stmt.value, ast.Tuple):
                    # Evaluate every RHS before assigning any target, preserving Python's
                    # left-to-right order and the receiver captured by each bound method.
                    by_name = {name.id: (value, capture) for name, value, _, capture in plans}
                    assignments = []
                    for target, value in zip(stmt.targets[0].elts, stmt.value.elts):
                        assert isinstance(target, ast.Name)
                        receiver = gen.fresh(f"__bm_{target.id}")
                        if target.id in by_name:
                            method, _ = by_name[target.id]
                            expr = method.value
                            receivers[target.id] = receiver
                        else:
                            expr = value
                            assignments.append(ast.copy_location(ast.Assign(
                                targets=[target], value=ast.Name(id=receiver, ctx=ast.Load())), stmt))
                        captures.append(ast.copy_location(ast.Assign(
                            targets=[ast.Name(id=receiver, ctx=ast.Store())], value=expr), stmt))
                    captures.extend(assignments)
                for name, value, calls, capture in plans:
                    if name.id in receivers:
                        receiver = receivers[name.id]
                    elif capture:
                        receiver = gen.fresh(f"__bm_{name.id}")
                        binding = ast.Assign(targets=[ast.Name(id=receiver, ctx=ast.Store())], value=value.value)
                        captures.append(ast.copy_location(binding, stmt))
                    else:
                        assert isinstance(value.value, ast.Name)
                        receiver = value.value.id
                    for call in calls:
                        base = ast.copy_location(ast.Name(id=receiver, ctx=ast.Load()), call.func)
                        call.func = ast.copy_location(ast.Attribute(value=base, attr=value.attr, ctx=ast.Load()), call.func)
                index = body.index(stmt)
                body[index:index + 1] = captures
                if not body:
                    body.append(ast.copy_location(ast.Pass(), stmt))
                changed = True
    return changed


def rewrite_bound_methods(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    gen = gen or NameGen(tree)
    if not any(method_aliases(s) for s in ast.walk(tree) if isinstance(s, ast.stmt)):
        return tree
    imported: set[str] = set()
    class_attrs: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, (ast.Store, ast.Del)):
            class_attrs.add(n.attr)
        if isinstance(n, ast.Import):
            imported |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            imported |= {a.asname or a.name for a in n.names}
        elif isinstance(n, ast.ClassDef):
            for stmt in n.body:
                if isinstance(stmt, ast.Assign):
                    targets = stmt.targets
                elif isinstance(stmt, ast.AnnAssign):
                    targets = [stmt.target]
                else:
                    continue
                class_attrs.update(t.id for t in targets if isinstance(t, ast.Name))
    scopes: list[ast.Module | ast.FunctionDef] = [tree]
    scopes += [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for sc in scopes:
        rewrite_scope(sc, imported, class_attrs, gen)
    ast.fix_missing_locations(tree)
    return tree


# ---------------------------------------------------------------------------------------------------------------------
# functools.partial

import copy  # noqa: E402


def is_stable(e: ast.expr, imported: set[str]) -> bool:
    """Expressions that evaluate to the same value every time (constants, sys.stderr, sys.stdout); they can be copied to the call site."""
    if isinstance(e, ast.Constant):
        return True
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, (ast.USub, ast.UAdd)) and isinstance(e.operand, ast.Constant):
        return True
    return (isinstance(e, ast.Attribute) and e.attr in ("stderr", "stdout") and isinstance(e.value, ast.Name)
            and e.value.id == "sys" and "sys" in imported)


def partial_names(tree: ast.Module) -> tuple[set[str], set[str]]:
    """The name referring to functools.partial (from functools import partial) and the name referring to functools (import functools)."""
    direct: set[str] = set()
    modules: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "functools" and not n.level:
            direct |= {a.asname or a.name for a in n.names if a.name == "partial"}
        elif isinstance(n, ast.Import):
            modules |= {a.asname or a.name for a in n.names if a.name == "functools"}
    return direct, modules


def rewrite_partial_scope(scope: ast.Module | ast.FunctionDef, direct: set[str], modules: set[str],
                          imported: set[str], module_funcs: set[str], whole: ast.Module, gen: NameGen) -> bool:
    body = scope.body
    nodes = scope_nodes(scope)
    changed = False

    def is_partial_call(v: ast.expr) -> bool:
        if not isinstance(v, ast.Call):
            return False
        f = v.func
        return (isinstance(f, ast.Name) and f.id in direct) or (
            isinstance(f, ast.Attribute) and f.attr == "partial" and isinstance(f.value, ast.Name)
            and f.value.id in modules)

    for stmt in list(body):
        if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name)
                and is_partial_call(stmt.value)):
            continue
        p = stmt.targets[0].id
        call: ast.Call = stmt.value  # type: ignore[assignment]
        if count_binds(nodes, p) != 1 or not call.args:
            continue
        if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
            continue
        fn, fixed = call.args[0], call.args[1:]
        # The called function must be uniquely determined (builtin, module-level function, standard-library name)
        if isinstance(fn, ast.Name):
            if count_binds(list(ast.walk(whole)), fn.id) > 0 and fn.id not in module_funcs and fn.id not in imported:
                continue
        elif not (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in imported):
            continue
        callee_ids = {id(c.func) for c in nodes if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                      and c.func.id == p}
        loads = [x for x in nodes if isinstance(x, ast.Name) and x.id == p and isinstance(x.ctx, ast.Load)]
        if any(id(x) not in callee_ids for x in loads):
            continue  # used as a value
        # Fixed arguments: stable expressions are copied as-is; others are evaluated once here into a temporary
        temps: list[ast.stmt] = []
        pos: list[ast.expr] = []
        kws: list[ast.keyword] = []

        def fix(e: ast.expr, name: str) -> ast.expr:
            if is_stable(e, imported):
                return e
            name = gen.fresh(name)
            temps.append(ast.copy_location(ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=e), stmt))
            return ast.Name(id=name, ctx=ast.Load())

        for i, a in enumerate(fixed):
            pos.append(fix(a, f"__pt_{p}_{i}"))
        for k in call.keywords:
            kws.append(ast.keyword(arg=k.arg, value=fix(k.value, f"__pt_{p}_{k.arg}")))
        for c in nodes:
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == p:
                given = {k.arg for k in c.keywords}
                c.func = copy.deepcopy(fn)
                c.args = [copy.deepcopy(a) for a in pos] + list(c.args)
                c.keywords = [copy.deepcopy(k) for k in kws if k.arg not in given] + list(c.keywords)
        i = body.index(stmt)
        body[i:i + 1] = temps or [ast.copy_location(ast.Pass(), stmt)]
        changed = True
    return changed


def rewrite_partials(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    gen = gen or NameGen(tree)
    direct, modules = partial_names(tree)
    if not direct and not modules:
        return tree
    imported: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imported |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            imported |= {a.asname or a.name for a in n.names}
    module_funcs = {s.name for s in tree.body if isinstance(s, ast.FunctionDef)}
    scopes: list[ast.Module | ast.FunctionDef] = [tree]
    scopes += [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for sc in scopes:
        rewrite_partial_scope(sc, direct, modules, imported, module_funcs, tree, gen)
    # Remove partial from imports if it is no longer used (so it is not treated as an unsupported module name)
    used = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "functools" and not n.level:
            n.names = [a for a in n.names if not (a.name == "partial" and (a.asname or a.name) not in used)]
    tree.body = [s for s in tree.body if not (isinstance(s, ast.ImportFrom) and s.module == "functools"
                                              and not s.level and not s.names)] or [ast.Pass()]
    ast.fix_missing_locations(tree)
    return tree
