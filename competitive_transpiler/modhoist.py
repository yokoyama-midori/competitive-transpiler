"""モジュール直下の `if` / `for` / `while` などの中にある `def` を、その文の直前へ移す（AST の書き換え）。

    for a, b in pairs:                    def func(p):
        def func(p):               →          return p * n
            return p * n                  for a, b in pairs:
        ...                                   ...

モジュール直下では、`def` の本体が参照する外側の変数は、すべてグローバル変数なので、定義を繰り返しても、
同じ関数になる。移すのは、次の条件を満たす `def` だけ（満たさないものは、そのまま残し、従来どおり変換エラー）。
  - 同じ名前が、モジュール内のほかの場所で、定義も代入もされていない（`if` の両側で別の本体を定義する形は、移せない）
  - デコレータがない、既定値がない（既定値は、`def` の実行時の値で決まるため）
"""

from __future__ import annotations

import ast
from collections import Counter

from .names import NameGen
from .scopes import COMPOUND, class_definition_loads, module_binding_counts
from .scopes import global_names as declared_global_names



def has_defaults(f: ast.FunctionDef) -> bool:
    a = f.args
    return bool(a.defaults) or any(d is not None for d in a.kw_defaults)


def hoist_module_defs(tree: ast.Module) -> ast.Module:
    if not any(isinstance(s, COMPOUND) for s in tree.body):
        return tree
    count = module_binding_counts(tree)

    def extract(body: list[ast.stmt], out: list[ast.stmt]) -> list[ast.stmt]:
        """body の中の、移せる def を out に集め、残りを返す。"""
        rest: list[ast.stmt] = []
        for s in body:
            if (isinstance(s, ast.FunctionDef) and not s.decorator_list and not has_defaults(s)
                    and count[s.name] == 1):
                out.append(s)
                continue
            if isinstance(s, COMPOUND):
                for field in ("body", "orelse", "finalbody"):
                    sub = getattr(s, field, None)
                    if isinstance(sub, list):
                        kept = extract(sub, out)
                        setattr(s, field, kept or ([ast.Pass()] if field == "body" else []))
                if isinstance(s, ast.Try):
                    for h in s.handlers:
                        h.body = extract(h.body, out) or [ast.Pass()]
            rest.append(s)
        return rest

    new_body: list[ast.stmt] = []
    for s in tree.body:
        if isinstance(s, COMPOUND):
            moved: list[ast.stmt] = []
            extract([s], moved)  # s 自身は残す（中身だけ書き換わる）
            new_body += moved
        new_body.append(s)
    tree.body = new_body
    ast.fix_missing_locations(tree)
    return tree


# ---------------------------------------------------------------------------------------------------------------------
# 関数の中の class を、関数の直前（モジュール直下）へ移す

def descendants(table: "symtable.SymbolTable"):  # type: ignore[name-defined]
    for c in table.get_children():
        yield c
        yield from descendants(c)


def hoist_local_classes(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    """関数の中の class を、モジュール直下へ移す。

    外側の関数の変数を参照するクラスは、次の条件を満たすときだけ移す（満たさないものは、そのまま残し、従来どおり
    変換エラー）。
      - 関数は、モジュール直下で定義され、呼び出しが 1 回以下で、自分自身を呼ばない（`main` のような関数）
      - 参照される外側の変数は、その関数の変数（引数か、代入される変数）で、モジュール直下に同じ名前がない
      - クラスの定義の時点（本体、基底クラス）では、その変数を読まない
    参照される変数は、関数の先頭に `global` を付けて、グローバル変数にする（関数が 1 回しか実行されないので、
    意味は変わらない）。引数は、別名のグローバル変数に代入して、クラスの中の参照を、その別名にする。
    """
    funcs = [s for s in tree.body if isinstance(s, ast.FunctionDef) and not s.decorator_list]
    if not any(isinstance(st, ast.ClassDef) for f in funcs for st in f.body):
        return tree
    gen = gen or NameGen(tree)
    import symtable

    try:
        mod_table = symtable.symtable(ast.unparse(tree), "<module>", "exec")
    except SyntaxError:
        return tree
    module_bound = module_binding_counts(tree)
    load_count: Counter[str] = Counter(
        n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load))
    func_tables = {t.get_name(): t for t in mod_table.get_children() if t.get_type() == "function"}
    new_body: list[ast.stmt] = []
    for s in tree.body:
        if not (isinstance(s, ast.FunctionDef) and s in funcs and s.name in func_tables):
            new_body.append(s)
            continue
        ftable = func_tables[s.name]
        if load_count[s.name] > 1:  # 2 回以上呼ばれる、または自分自身を呼ぶ
            new_body.append(s)
            continue
        params = {a.arg for a in s.args.args + s.args.kwonlyargs + s.args.posonlyargs}
        if s.args.vararg:
            params.add(s.args.vararg.arg)
        if s.args.kwarg:
            params.add(s.args.kwarg.arg)
        hoisted: list[ast.stmt] = []
        global_names: list[str] = []
        param_alias: dict[str, str] = {}
        prologue: list[ast.stmt] = []
        for st in list(s.body):
            if not isinstance(st, ast.ClassDef) or st.decorator_list:
                continue
            if module_bound[st.name] > 0:
                continue
            ctables = [t for t in ftable.get_children() if t.get_type() == "class" and t.get_name() == st.name]
            if len(ctables) != 1:
                continue
            all_tables = [ctables[0], *descendants(ctables[0])]
            # 外側の関数の変数を参照している名前
            captured: set[str] = set()
            nonlocal_used = False
            shadowed = False
            for t in all_tables:
                for sym in t.get_symbols():
                    name = sym.get_name()
                    if sym.is_nonlocal():
                        nonlocal_used = True
                    if sym.is_free():
                        captured.add(name)
            if nonlocal_used:
                continue
            ok = True
            for name in captured:
                try:
                    sym = ftable.lookup(name)
                except KeyError:  # クラスの中のメソッドの変数を、その中の関数が参照している（外側の関数のものではない）
                    continue
                if not (sym.is_local() or sym.is_parameter()) or module_bound[name] > 0 or name in declared_global_names(tree):
                    ok = False
                    break
                # 関数の中の def、class、import で束縛される名前は、グローバル変数にできない
                if any(isinstance(x, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom))
                       and (getattr(x, "name", None) == name
                            or (isinstance(x, (ast.Import, ast.ImportFrom))
                                and name in {(a.asname or a.name).split(".")[0] for a in x.names}))
                       for x in ast.walk(s)):
                    ok = False
                    break
                # クラスの中のメソッドなどが、同じ名前を、自分の変数として持つときは、改名できない
                for t in all_tables:
                    if t is not ctables[0] or True:
                        try:
                            if t.lookup(name).is_local() and not t.lookup(name).is_free():
                                shadowed = True
                        except KeyError:
                            pass
            if not ok or shadowed:
                continue
            if class_definition_loads(st) & captured:
                continue
            # 移す
            s.body.remove(st)
            for name in sorted(captured):
                if name in params:
                    alias = param_alias.get(name) or gen.fresh(f"__cap_{s.name}_{name}")
                    param_alias[name] = alias
                    if alias not in global_names:
                        global_names.append(alias)
                        prologue.append(ast.Assign(targets=[ast.Name(id=alias, ctx=ast.Store())],
                                                   value=ast.Name(id=name, ctx=ast.Load())))
                elif name not in global_names:
                    global_names.append(name)
            if param_alias:
                for n in ast.walk(st):
                    if isinstance(n, ast.Name) and n.id in param_alias:
                        n.id = param_alias[n.id]
            hoisted.append(st)
        if hoisted:
            decl = [ast.Global(names=global_names)] if global_names else []
            doc = s.body[:1] if (s.body and isinstance(s.body[0], ast.Expr)
                                 and isinstance(s.body[0].value, ast.Constant)
                                 and isinstance(s.body[0].value.value, str)) else []
            s.body = doc + decl + prologue + s.body[len(doc):]
            new_body += hoisted
        new_body.append(s)
    tree.body = new_body
    ast.fix_missing_locations(tree)
    return tree
