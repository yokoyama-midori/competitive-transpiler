"""Variables, scopes, and functions shared by inference and code generation."""

from __future__ import annotations

import ast

from .types import BOTTOM, Type, fill_holes


class Var:
    __slots__ = ("name", "raw", "ann", "kind", "cname")

    def __init__(self, name: str, kind: str):
        self.name = name
        self.raw: Type = BOTTOM  # 代入と呼び出しから推論した型（型の合成は、これに対して行う）
        self.ann: Type | None = None  # 型注釈（推論が決められなかった位置を補うだけ）
        self.kind = kind  # 'global' | 'local' | 'param' | 'comp'
        self.cname = name

    @property
    def ty(self) -> Type:
        """使う側から見た型。推論した型の、未決定の位置を、型注釈で補ったもの。"""
        return self.raw if self.ann is None else fill_holes(self.raw, self.ann)

    @ty.setter
    def ty(self, t: Type) -> None:
        self.raw = t


class Scope:
    def __init__(self, kind: str, parent: "Scope | None" = None):
        self.kind = kind  # 'module' | 'func' | 'comp'
        self.parent = parent
        self.vars: dict[str, Var] = {}
        # 変数の分割（webs.py）で増えた変数。同じ名前の 2 つ目以降の web。宣言を出力するために持つ。
        self.web_vars: list[Var] = []
        self.global_names: set[str] = set()
        self.nonlocal_names: set[str] = set()  # nonlocal 宣言された名前（外側の関数の変数を指す）
        self.local_funcs: dict[str, "FuncInfo"] = {}  # この関数の中で定義された関数

    def all_vars(self) -> list[Var]:
        return list(self.vars.values()) + self.web_vars

    def lookup(self, name: str) -> Var | None:
        if name in self.vars:
            return self.vars[name]
        if self.kind == "func":
            return self.parent.lookup(name) if self.parent else None
        if self.kind == "comp":
            return self.parent.lookup(name) if self.parent else None
        return None


class FuncInfo:
    def __init__(self, node: ast.FunctionDef):
        self.node = node
        self.name = node.name
        self.scope: Scope | None = None
        self.params: list[Var] = []
        self.defaults: list[ast.expr | None] = []  # params と同じ並び。既定値がなければ None
        self.ret_raw: Type = BOTTOM  # return から推論した型
        self.ret_ann: Type | None = None  # 戻り値の型注釈（推論が決められなかった位置を補うだけ）
        self.n_pos = 0  # 位置引数（キーワードでも渡せる引数）の個数。params の先頭から数える
        self.kwonly_names: list[str] = []  # キーワード専用引数（params で、位置引数の次に並ぶ）
        self.vararg: Var | None = None  # *args（params の、キーワード専用引数の次）
        self.kwarg: Var | None = None  # **kwargs（params の最後）
        self.has_value_return = False
        self.is_gen = False  # yield を含む（ジェネレータ関数）
        self.called = False
        self.cls = None  # メソッドのとき、そのクラス（ClassInfo）
        self.kind = "func"  # メソッドの種類: method / static / classmethod / getter / setter
        self.virtual_root: FuncInfo | None = None  # 基底クラスのメソッドを上書きするとき、上書きの系列の根
        self.overrides: list[FuncInfo] = []  # 根のとき、この系列の上書き（派生クラスの定義）
        self.stub = False  # 本体が pass、docstring、raise だけ（抽象メソッドなど。戻り値の型を、系列の型に含めない）
        self.cname: str | None = None  # メソッドの C++ での名前
        self.parent: FuncInfo | None = None  # 入れ子の関数のとき、外側の関数
        self.children: list[FuncInfo] = []  # この関数の中で定義された関数

    @property
    def ret(self) -> Type:
        return self.ret_raw if self.ret_ann is None else fill_holes(self.ret_raw, self.ret_ann)

    @ret.setter
    def ret(self, t: Type) -> None:
        self.ret_raw = t

