"""遅延評価が必要な位置のジェネレータ式を、ジェネレータ関数の呼び出しに書き換える（AST の書き換え）。

型推論は、ジェネレータ式を、リスト内包表記と同じ内容として、先にリストへ評価する。CPython は、要素が取り出されるたびに 1 つずつ計算するので、
要素の計算が副作用を持つ場合や、取り出す側の処理が、要素の元のデータを書き換える場合に、結果が変わる。

  `(式 for 変数 in 反復 if 条件)` を、次の関数と、その呼び出しに書き換える。
      def __genexpr(__it):
          for 変数 in __it:
              if 条件:
                  yield 式
      __genexpr(反復)
  最初の反復対象は、ジェネレータを作った時点で評価する（CPython と同じ）。ほかの反復対象と条件は、要素を取り出すときに評価する。

対象にする位置（これ以外の位置のジェネレータ式は、そのまま残す。すぐに最後まで取り出す消費者（sum、min、list など）では、先にリストへ評価しても、結果が同じため）:
  - 名前への代入（`g = (...)`）と、型注釈つきの代入の右辺
  - return の値
  - for 文の反復対象
  - zip、map、filter、enumerate、iter と、ユーザー定義の関数の引数
内包表記、lambda、クラス本体の中にあるものは、その変数を参照できなくなるので、対象にしない。
`:=`、yield、await を含むものも、対象にしない。

書き換えた関数は、その位置を含む、関数（かモジュール）の本体の直下の文の前に置く。ジェネレータ式の中にあるジェネレータ式は、
書き換えた関数の本体に入るので、書き換えを繰り返して、外側から順に処理する。
"""

from __future__ import annotations

import ast

from .names import NameGen

LAZY_CALLEES = {"zip", "map", "filter", "enumerate", "iter"}
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def lowerable(g: ast.GeneratorExp) -> bool:
    if any(c.is_async for c in g.generators):
        return False
    return not any(isinstance(n, (ast.NamedExpr, ast.Yield, ast.YieldFrom, ast.Await)) for n in ast.walk(g))


class Lowerer:
    def __init__(self, tree: ast.Module, names: NameGen) -> None:
        self.names = names
        self.changed = False
        self.pending: list[ast.stmt] = []  # いま処理している文の前に置く関数
        self.user_funcs: set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.user_funcs.add(n.name)
            elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda):
                self.user_funcs |= {t.id for t in n.targets if isinstance(t, ast.Name)}

    # ------------------------------------------------------------ 文
    def block(self, body: list[ast.stmt]) -> None:
        """関数（かモジュール）の本体の、直下の文ごとに処理して、必要な関数を、その文の前に置く。"""
        out: list[ast.stmt] = []
        for s in body:
            self.pending = []
            self.stmt(s)
            out += self.pending
            out.append(s)
        body[:] = out

    def stmt(self, s: ast.stmt) -> None:
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            saved = self.pending
            self.block(s.body)  # 関数の本体は、別の範囲として処理する
            self.pending = saved
            return
        if isinstance(s, ast.ClassDef):
            for m in s.body:  # クラス本体の文は、そのまま。メソッドの本体だけ処理する
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.stmt(m)
            return
        lazy_fields: set[str] = set()
        if isinstance(s, ast.Assign) and all(isinstance(t, ast.Name) for t in s.targets):
            lazy_fields.add("value")
        elif isinstance(s, (ast.AnnAssign, ast.Return)):
            lazy_fields.add("value")
        elif isinstance(s, ast.For):
            lazy_fields.add("iter")
        for field, value in ast.iter_fields(s):
            if isinstance(value, list):
                for i, v in enumerate(value):
                    if isinstance(v, ast.stmt):
                        self.stmt(v)
                    elif isinstance(v, ast.expr):
                        value[i] = self.expr(v, False)
                    elif isinstance(v, ast.AST):  # with の項目、except の節など
                        self.generic(v)
            elif isinstance(value, ast.expr):
                setattr(s, field, self.expr(value, field in lazy_fields))
            elif isinstance(value, ast.AST):
                self.generic(value)

    def generic(self, n: ast.AST) -> None:
        """文でも式でもない節（except、with の項目、match の場合）の中を処理する。"""
        for field, value in ast.iter_fields(n):
            if isinstance(value, list):
                for i, v in enumerate(value):
                    if isinstance(v, ast.stmt):
                        self.stmt(v)
                    elif isinstance(v, ast.expr):
                        value[i] = self.expr(v, False)
                    elif isinstance(v, ast.AST):
                        self.generic(v)
            elif isinstance(value, ast.expr):
                setattr(n, field, self.expr(value, False))
            elif isinstance(value, ast.AST):
                self.generic(value)

    # ------------------------------------------------------------ 式
    def expr(self, e: ast.expr, lazy: bool) -> ast.expr:
        if isinstance(e, ast.GeneratorExp):
            if lazy and lowerable(e):
                return self.lower(e)
            return e  # 内側は、書き換えた関数の本体に入ってから処理する（残す場合は、そのまま）
        if isinstance(e, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp)):
            return e
        if isinstance(e, ast.Call):
            callee_lazy = isinstance(e.func, ast.Name) and (e.func.id in LAZY_CALLEES or e.func.id in self.user_funcs)
            e.func = self.expr(e.func, False)
            e.args = [self.expr(a, callee_lazy) for a in e.args]
            for k in e.keywords:
                k.value = self.expr(k.value, callee_lazy)
            return e
        for field, value in ast.iter_fields(e):
            if isinstance(value, list):
                value[:] = [self.expr(v, False) if isinstance(v, ast.expr) else v for v in value]
            elif isinstance(value, ast.expr):
                setattr(e, field, self.expr(value, False))
        return e

    def lower(self, g: ast.GeneratorExp) -> ast.expr:
        fname = self.names.fresh("__genexpr")
        param = self.names.fresh("__it")
        body: list[ast.stmt] = [ast.Expr(value=ast.Yield(value=g.elt))]
        for i in range(len(g.generators) - 1, -1, -1):
            gen = g.generators[i]
            for cond in reversed(gen.ifs):
                body = [ast.If(test=cond, body=body, orelse=[])]
            src: ast.expr = ast.Name(id=param, ctx=ast.Load()) if i == 0 else gen.iter
            body = [ast.For(target=gen.target, iter=src, body=body, orelse=[])]
        fn = ast.FunctionDef(
            name=fname,
            args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=param)], kwonlyargs=[], kw_defaults=[], defaults=[]),
            body=body, decorator_list=[], returns=None, type_params=[])
        ast.copy_location(fn, g)
        ast.fix_missing_locations(fn)
        self.pending.append(fn)
        self.changed = True
        call = ast.Call(func=ast.Name(id=fname, ctx=ast.Load()), args=[g.generators[0].iter], keywords=[])
        return ast.copy_location(call, g)


def lower_generator_expressions(tree: ast.Module, names: NameGen) -> ast.Module:
    for _ in range(10):
        lw = Lowerer(tree, names)
        lw.block(tree.body)
        if not lw.changed:
            break
    ast.fix_missing_locations(tree)
    return tree
