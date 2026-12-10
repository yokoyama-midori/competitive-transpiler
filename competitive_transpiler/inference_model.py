"""Variables, scopes, and functions shared by inference and code generation."""

from __future__ import annotations

import ast

from .types import BOTTOM, Type, fill_holes


class Var:
    __slots__ = ("name", "raw", "ann", "kind", "cname")

    def __init__(self, name: str, kind: str):
        self.name = name
        self.raw: Type = BOTTOM  # type inferred from assignments and calls (joins are performed on this)
        self.ann: Type | None = None  # type annotation (only fills positions inference could not decide)
        self.kind = kind  # 'global' | 'local' | 'param' | 'comp'
        self.cname = name

    @property
    def ty(self) -> Type:
        """The type as seen by users: the inferred type with undecided positions filled by the annotation."""
        return self.raw if self.ann is None else fill_holes(self.raw, self.ann)

    @ty.setter
    def ty(self, t: Type) -> None:
        self.raw = t


class Scope:
    def __init__(self, kind: str, parent: "Scope | None" = None):
        self.kind = kind  # 'module' | 'func' | 'comp'
        self.parent = parent
        self.vars: dict[str, Var] = {}
        # Variables added by variable splitting (webs.py): the second and later webs for the same name, kept to emit declarations.
        self.web_vars: list[Var] = []
        self.global_names: set[str] = set()
        self.nonlocal_names: set[str] = set()  # names declared nonlocal (refer to enclosing-function variables)
        self.local_funcs: dict[str, "FuncInfo"] = {}  # functions defined inside this function
        self.cond_funcs: dict[str, list["FuncInfo"]] = {}  # conditional definitions of a name (in branches)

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
        self.defaults: list[ast.expr | None] = []  # same order as params; None when there is no default
        self.ret_raw: Type = BOTTOM  # type inferred from return statements
        self.ret_ann: Type | None = None  # return type annotation (only fills positions inference could not decide)
        self.n_pos = 0  # number of positional parameters (also passable by keyword), counted from the start of params
        self.kwonly_names: list[str] = []  # keyword-only parameters (after positional ones in params)
        self.vararg: Var | None = None  # *args (after keyword-only parameters in params)
        self.kwarg: Var | None = None  # **kwargs (last in params)
        self.has_value_return = False
        self.is_gen = False  # contains yield (a generator function)
        self.called = False
        self.cls = None  # for a method, its class (ClassInfo)
        self.kind = "func"  # method kind: method / static / classmethod / getter / setter
        self.virtual_root: FuncInfo | None = None  # when overriding a base method, the root of the override family
        self.overrides: list[FuncInfo] = []  # at the root, the overrides in this family (derived-class definitions)
        self.stub = False  # body is only pass, a docstring, or raise (e.g. abstract; its return type is excluded from the family type)
        self.cname: str | None = None  # C++ name of the method
        self.parent: FuncInfo | None = None  # for a nested function, the enclosing function
        self.children: list[FuncInfo] = []  # functions defined inside this function
        self.group: list[FuncInfo] | None = None  # conditional definitions of the same name; [0] is the representative for calls
        self.target_var: Var | None = None  # a conditional def assigning to an existing variable (mixed with an assignment in another branch)
        self.escapes = False  # a nested function used as a value outside the enclosing function (captured by value)

    @property
    def ret(self) -> Type:
        return self.ret_raw if self.ret_ann is None else fill_holes(self.ret_raw, self.ret_ann)

    @ret.setter
    def ret(self, t: Type) -> None:
        self.ret_raw = t
