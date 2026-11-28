"""束縛されたメソッドを変数に入れて、呼ぶだけの形を、メソッドの呼び出しに書き換える（AST の書き換え）。

    input = io.BytesIO(os.read(0, 1 << 16)).readline        __bm_input = io.BytesIO(os.read(0, 1 << 16))
    x = input()                                      →       x = __bm_input.readline()
    push = stack.append
    push(1)                                          →       stack.append(1)

対象は、スコープ（モジュール、関数）の直下の文 `f = 式.メソッド` で、次のすべてを満たすもの。
  - f は、そのスコープのどこでも、ほかに代入されず、引数や global、nonlocal の名前でもない
  - f を読む場所は、すべて呼び出しの関数の位置（`f(...)`）である
  - 式は、呼び出し（1 回だけ評価して、一時変数に入れる）か、そのスコープで 1 回だけ代入される名前である
    （名前なら、そのまま `名前.メソッド(...)` にする。あとで名前が別の値になると、意味が変わるため）
標準ライブラリのモジュールの属性（`x = math.sqrt` など）は、別の仕組みで扱うので、ここでは扱わない。
条件を満たさないものは、そのまま残す（`map(f, ...)` のように、値として渡す形は、未対応のまま）。
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import count_binds


def scope_nodes(scope: ast.AST) -> list[ast.AST]:
    return list(ast.walk(scope))


def rewrite_scope(scope: ast.Module | ast.FunctionDef, imported: set[str], gen: NameGen) -> bool:
    body = scope.body
    nodes = scope_nodes(scope)
    changed = False
    for stmt in list(body):
        if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name)
                and isinstance(stmt.value, ast.Attribute)):
            continue
        f = stmt.targets[0].id
        obj, method = stmt.value.value, stmt.value.attr
        if count_binds(nodes, f) != 1:
            continue
        # 式: 呼び出しか、1 回だけ代入される名前（標準ライブラリのモジュールの名前ではない）
        if isinstance(obj, ast.Call):
            temp: str | None = gen.fresh(f"__bm_{f}")
        elif isinstance(obj, ast.Name) and obj.id not in imported and count_binds(nodes, obj.id) == 1:
            temp = None
        else:
            continue
        callee_ids = {id(c.func) for c in nodes if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                      and c.func.id == f}
        loads = [x for x in nodes if isinstance(x, ast.Name) and x.id == f and isinstance(x.ctx, ast.Load)]
        if any(id(x) not in callee_ids for x in loads):
            continue  # 値として使われている
        if temp is None and not isinstance(obj, ast.Name):
            continue
        for c in nodes:
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == f:
                base: ast.expr = ast.Name(id=temp, ctx=ast.Load()) if temp is not None else ast.copy_location(
                    ast.Name(id=obj.id, ctx=ast.Load()), c)  # type: ignore[union-attr]
                c.func = ast.copy_location(ast.Attribute(value=base, attr=method, ctx=ast.Load()), c.func)
        i = body.index(stmt)
        if temp is not None:
            body[i] = ast.copy_location(
                ast.Assign(targets=[ast.Name(id=temp, ctx=ast.Store())], value=obj), stmt)
        else:
            del body[i]
            if not body:
                body.append(ast.Pass())
        changed = True
    return changed


def rewrite_bound_methods(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    gen = gen or NameGen(tree)
    if not any(isinstance(s, ast.Assign) and isinstance(s.value, ast.Attribute) for s in ast.walk(tree)):
        return tree
    imported: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imported |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            imported |= {a.asname or a.name for a in n.names}
    scopes: list[ast.Module | ast.FunctionDef] = [tree]
    scopes += [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for sc in scopes:
        rewrite_scope(sc, imported, gen)
    ast.fix_missing_locations(tree)
    return tree


# ---------------------------------------------------------------------------------------------------------------------
# functools.partial

import copy  # noqa: E402


def is_stable(e: ast.expr, imported: set[str]) -> bool:
    """評価のたびに、同じ値になる式（定数と、sys.stderr、sys.stdout）。呼び出しの場所へ、そのまま書き写せる。"""
    if isinstance(e, ast.Constant):
        return True
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, (ast.USub, ast.UAdd)) and isinstance(e.operand, ast.Constant):
        return True
    return (isinstance(e, ast.Attribute) and e.attr in ("stderr", "stdout") and isinstance(e.value, ast.Name)
            and e.value.id == "sys" and "sys" in imported)


def partial_names(tree: ast.Module) -> tuple[set[str], set[str]]:
    """functools.partial を指す名前（from functools import partial）と、functools を指す名前（import functools）。"""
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
        # 呼ぶ関数は、名前が 1 通りに決まるもの（組み込み関数、モジュール直下の関数、標準ライブラリの名前）
        if isinstance(fn, ast.Name):
            if count_binds(list(ast.walk(whole)), fn.id) > 0 and fn.id not in module_funcs and fn.id not in imported:
                continue
        elif not (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in imported):
            continue
        callee_ids = {id(c.func) for c in nodes if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                      and c.func.id == p}
        loads = [x for x in nodes if isinstance(x, ast.Name) and x.id == p and isinstance(x.ctx, ast.Load)]
        if any(id(x) not in callee_ids for x in loads):
            continue  # 値として使われている
        # 固定する引数: 安定した式は、そのまま。それ以外は、ここで 1 回だけ評価して、一時変数に入れる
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
    # partial が、もう使われないなら、import から外す（未対応のモジュールの名前として、エラーにしないため）
    used = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "functools" and not n.level:
            n.names = [a for a in n.names if not (a.name == "partial" and (a.asname or a.name) not in used)]
    tree.body = [s for s in tree.body if not (isinstance(s, ast.ImportFrom) and s.module == "functools"
                                              and not s.level and not s.names)] or [ast.Pass()]
    ast.fix_missing_locations(tree)
    return tree
