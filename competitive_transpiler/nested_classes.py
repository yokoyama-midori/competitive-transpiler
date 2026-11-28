"""クラスの中のクラス（`Outer.Inner`）を、モジュール直下へ移す（AST の書き換え）。

`Outer.Inner` の参照を、`Inner` に書き換えて、`class Inner` を、`class Outer` の直前へ移す。名前（`Inner`）は、そのまま保つ
（`NamedTuple` の表示 `Inner(x=1)` や、`type(x).__name__` が、変わらないため）。次の条件をすべて満たすときだけ移す
（満たさないものは、そのまま残し、従来どおり変換エラー）。
  - 外側のクラスは、モジュール直下にあり、その名前は、モジュールの中で、1 回だけ束縛される。
  - 内側のクラスに、デコレータがない（`@dataclass` の表示は、`Outer.Inner(...)` になるため、移すと出力が変わる）。
  - 内側のクラスの名前は、プログラムのどこでも、ほかに束縛されない（クラス、関数、変数、引数、import）。
  - 属性としての `.Inner` は、すべて `Outer.Inner` の形か、`Outer` のメソッドの受け手（第 1 引数。`self.Inner(...)`）の形である。
    受け手の形は、`Outer` を継承するクラスがないときだけ移す（継承したクラスが、`Inner` を上書きし得るため）。
  - 内側のクラスの定義の時点（本体、基底クラス）で、外側のクラスの名前と、外側のクラス本体の名前を読まない。
    （兄弟のクラスを基底クラスにする場合は、兄弟を先に移す）
外側のクラスの本体で、`-> Inner` のように、名前だけで内側のクラスを参照している箇所は、移したあとも、モジュールの名前として解決される。
内側のクラスの中に、さらにクラスがある場合は、繰り返して移す。
"""

from __future__ import annotations

import ast

from .scopes import class_definition_loads, module_binding_counts


def binds_name(tree: ast.Module, name: str, own: ast.ClassDef) -> bool:
    """own 以外に、name を束縛する文や引数があるか。"""
    for n in ast.walk(tree):
        if n is own:
            continue
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return True
        if isinstance(n, ast.Name) and n.id == name and not isinstance(n.ctx, ast.Load):
            return True
        if isinstance(n, ast.arg) and n.arg == name:
            return True
        if isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split(".")[0]) == name for a in n.names):
            return True
        if isinstance(n, ast.ExceptHandler) and n.name == name:
            return True
    return False


def class_scope_names(outer: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for s in outer.body:
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(s.name)
        for n in ast.walk(s) if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else ():
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                names.add(n.id)
    return names


def method_receivers(outer: ast.ClassDef) -> dict[int, str]:
    """outer のメソッド（staticmethod を除く）の中の、受け手（第 1 引数）の属性のノードの id -> 受け手の名前。"""
    out: dict[int, str] = {}
    for m in outer.body:
        if not isinstance(m, ast.FunctionDef) or not m.args.args:
            continue
        if any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in m.decorator_list):
            continue
        recv = m.args.args[0].arg
        for n in ast.walk(m):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == recv:
                out[id(n)] = recv
    return out


def try_hoist(tree: ast.Module, index: int, outer: ast.ClassDef, inner: ast.ClassDef, counts) -> bool:
    if inner.decorator_list or counts[outer.name] != 1 or binds_name(tree, inner.name, inner):
        return False
    receivers = method_receivers(outer)  # 属性 `.Inner` のノード -> そのメソッドの受け手の名前
    subclassed = any(isinstance(c, ast.ClassDef) and c is not outer
                     and any(isinstance(b, ast.Name) and b.id == outer.name for b in c.bases) for c in ast.walk(tree))
    attrs = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == inner.name]
    for a in attrs:
        if not (isinstance(a.value, ast.Name) and isinstance(a.ctx, ast.Load)):
            return False
        if a.value.id == outer.name:
            continue
        if subclassed or receivers.get(id(a)) != a.value.id:  # メソッドの受け手の形でない
            return False
    siblings = class_scope_names(outer) - {inner.name}
    if class_definition_loads(inner) & (siblings | {outer.name}):
        return False
    # 書き換える（`Outer.Inner` → `Inner`）
    class Rewrite(ast.NodeTransformer):
        def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
            self.generic_visit(node)
            if node.attr == inner.name and isinstance(node.value, ast.Name):  # 上の検査で、Outer か、受け手だけが残っている
                return ast.copy_location(ast.Name(id=inner.name, ctx=node.ctx), node)
            return node

    Rewrite().visit(tree)
    outer.body.remove(inner)
    if not outer.body:
        outer.body.append(ast.copy_location(ast.Pass(), inner))
    tree.body.insert(index, inner)
    return True


def hoist_nested_classes(tree: ast.Module) -> ast.Module:
    changed = True
    while changed:
        changed = False
        counts = module_binding_counts(tree)
        for index, outer in enumerate(tree.body):
            if not isinstance(outer, ast.ClassDef):
                continue
            for inner in [s for s in outer.body if isinstance(s, ast.ClassDef)]:
                if try_hoist(tree, index, outer, inner, counts):
                    changed = True
                    break
            if changed:
                break
    ast.fix_missing_locations(tree)
    return tree
