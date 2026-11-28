"""変数の分割（def-use の web）。

同じ名前の変数でも、値が流れる範囲（代入から、その値を読む使用まで）が重ならなければ、
別の変数として扱える。たとえば次のコードでは、a は str の変数と int の変数に分けられる:

    a = input()        # web 1: str
    n = int(a)
    a = n * 2          # web 2: int（ここより前の a は、もう読まれない）
    print(a)

手順:
1. 構造化された文（if / while / for / break / continue / return）の上で、到達定義を解析する。
   到達定義: プログラムの各地点で、変数の値を決めた可能性のある代入の集合。
2. 使用（変数の読み出し）ごとに、その使用に届く代入をすべて同じグループにまとめる（union-find）。
   1 つの使用は、届く代入のどれが値を決めたかを区別できないので、同じ変数でなければならない。
3. グループ（web）ごとに、別の変数にする。型も web ごとに決める。

分岐の合流点で、型の違う値が同じ使用に届く場合は、分割できない（1 つの web になる）。
その場合の型の衝突は、これまでどおり、型推論がエラーにする。
"""

from __future__ import annotations

import ast

State = "dict[str, frozenset[int]] | None"


def merge(a, b):
    """2 つの到達定義の状態を合流させる。None は「到達しない」。"""
    if a is None:
        return None if b is None else dict(b)
    if b is None:
        return dict(a)
    out = dict(a)
    for k, v in b.items():
        out[k] = out[k] | v if k in out else v
    return out


class _Loop:
    def __init__(self) -> None:
        self.breaks: list = []
        self.continues: list = []


def _names_of(target: ast.expr) -> set[str]:
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        out: set[str] = set()
        for e in target.elts:
            out |= _names_of(e)
        return out
    if isinstance(target, ast.Starred):
        return _names_of(target.value)
    return set()


class WebAnalysis:
    def __init__(self, splittable: set[str], params: list[str], is_main_guard) -> None:
        self.splittable = set(splittable)
        self.params = list(params)
        self.is_main_guard = is_main_guard
        self.parent: list[int] = []  # union-find（代入の ID を要素とする）
        self.def_name: list[str] = []
        self.param_def: dict[int, str] = {}  # 代入 ID -> 引数名（関数の入口での代入）
        self.undef: dict[str, int] = {}  # 変数名 -> 「未代入」を表す代入 ID
        self.use_defs: dict[int, tuple[ast.Name, set[int]]] = {}  # 読み出し -> 届く代入の集合
        self.store_def: dict[int, int] = {}  # 書き込みの Name -> 代入 ID
        self.aug_targets: list[int] = []  # x += ... の x（読む変数と書く変数は同じ web にする）
        self.loops: list[_Loop] = []

    # ------------------------------------------------------------ union-find
    def new_def(self, name: str) -> int:
        i = len(self.parent)
        self.parent.append(i)
        self.def_name.append(name)
        return i

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)  # 代表は、最も早い代入にする

    # ------------------------------------------------------------ 実行
    def run(self, body: list[ast.stmt]) -> "WebAnalysis":
        state: dict[str, frozenset[int]] = {}
        for n in sorted(self.splittable):
            d = self.new_def(n)
            self.undef[n] = d
            state[n] = frozenset({d})
        for p in self.params:
            d = self.new_def(p)
            self.param_def[d] = p
            state[p] = frozenset({d})
        self.stmts(body, state)
        for _, ids in self.use_defs.values():
            ids_list = sorted(ids)
            for x in ids_list[1:]:
                self.union(ids_list[0], x)
        # x += ... は、list や set ではその場で更新する（別名を通して見える）ので、
        # 読む x と書く x は、同じ変数でなければならない。
        for nid in self.aug_targets:
            if nid in self.store_def and nid in self.use_defs:
                self.union(self.store_def[nid], min(self.use_defs[nid][1]))
        return self

    def result(self) -> tuple[dict[int, int], dict[int, int]]:
        """(読み出しの Name の id -> web, 書き込みの Name の id -> web)。web は代表の代入 ID。"""
        load_web = {nid: self.find(min(ids)) for nid, (_, ids) in self.use_defs.items() if ids}
        store_web = {nid: self.find(d) for nid, d in self.store_def.items()}
        return load_web, store_web

    # ------------------------------------------------------------ 式
    def dead_state(self) -> dict[str, frozenset[int]]:
        return {n: frozenset({d}) for n, d in self.undef.items()}

    def record_use(self, node: ast.Name, state: dict) -> None:
        ids = state.get(node.id)
        if ids is None:
            return
        prev = self.use_defs.get(id(node))
        self.use_defs[id(node)] = (node, (prev[1] | ids) if prev else set(ids))

    def loads(self, e, state: dict, shadow: frozenset = frozenset()) -> None:
        """式の中の、変数の読み出しを記録する。内包表記の変数は、外側の変数を隠す。"""
        if e is None:
            return
        if isinstance(e, ast.Name):
            if isinstance(e.ctx, ast.Load) and e.id in self.splittable and e.id not in shadow:
                self.record_use(e, state)
            return
        if isinstance(e, ast.Lambda):
            self.loads(e.body, state, shadow | frozenset(a.arg for a in e.args.args))
            return
        if isinstance(e, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            targets: set[str] = set()
            for g in e.generators:
                targets |= _names_of(g.target)
            inner = shadow | frozenset(targets)
            for i, g in enumerate(e.generators):
                self.loads(g.iter, state, shadow if i == 0 else inner)
                for c in g.ifs:
                    self.loads(c, state, inner)
            if isinstance(e, ast.DictComp):
                self.loads(e.key, state, inner)
                self.loads(e.value, state, inner)
            else:
                self.loads(e.elt, state, inner)
            return
        for child in ast.iter_child_nodes(e):
            self.loads(child, state, shadow)

    def store(self, target: ast.expr, state: dict) -> None:
        """代入先の記録。state を書き換える。代入 ID は Name ごとに固定する（反復しても増えない）。"""
        if isinstance(target, ast.Name):
            if target.id in self.splittable:
                d = self.store_def.get(id(target))
                if d is None:
                    d = self.new_def(target.id)
                    self.store_def[id(target)] = d
                state[target.id] = frozenset({d})
        elif isinstance(target, (ast.Tuple, ast.List)):
            for el in target.elts:
                self.store(el, state)
        elif isinstance(target, ast.Starred):
            self.store(target.value, state)
        elif isinstance(target, ast.Subscript):
            self.loads(target.value, state)
            self.loads(target.slice, state)
        elif isinstance(target, ast.Attribute):
            self.loads(target.value, state)

    # ------------------------------------------------------------ 文
    def stmts(self, body: list[ast.stmt], state):
        for s in body:
            if state is None:
                # 到達しないコード。到達定義は意味を持たないが、Name を解決できるよう、仮の状態で処理する。
                self.stmt(s, self.dead_state())
                continue
            state = self.stmt(s, state)
        return state

    def stmt(self, s: ast.stmt, state: dict):
        m = getattr(self, "w_" + type(s).__name__, None)
        if m is not None:
            return m(s, state)
        for child in ast.iter_child_nodes(s):  # 未対応の文。読み出しだけ記録する
            if isinstance(child, ast.expr):
                self.loads(child, state)
        return state

    def w_Expr(self, s: ast.Expr, state: dict):
        self.loads(s.value, state)
        return state

    def w_Assign(self, s: ast.Assign, state: dict):
        self.loads(s.value, state)
        for t in s.targets:
            self.store(t, state)
        return state

    def w_AnnAssign(self, s: ast.AnnAssign, state: dict):
        if s.value is not None:
            self.loads(s.value, state)
        self.store(s.target, state)
        return state

    def w_AugAssign(self, s: ast.AugAssign, state: dict):
        self.loads(s.value, state)
        if isinstance(s.target, ast.Name):
            if s.target.id in self.splittable:
                self.record_use(s.target, state)  # x += 1 は、x を読み、x に書く
                self.aug_targets.append(id(s.target))
        else:
            self.loads(s.target, state)
        self.store(s.target, state)
        return state

    def w_Assert(self, s: ast.Assert, state: dict):
        self.loads(s.test, state)
        self.loads(s.msg, state)
        return state

    def w_Delete(self, s: ast.Delete, state: dict):
        for t in s.targets:
            self.loads(t, state)
        return state

    def w_Return(self, s: ast.Return, state: dict):
        self.loads(s.value, state)
        return None

    def w_Break(self, s, state: dict):
        if self.loops:
            self.loops[-1].breaks.append(dict(state))
        return None

    def w_Continue(self, s, state: dict):
        if self.loops:
            self.loops[-1].continues.append(dict(state))
        return None

    def w_Pass(self, s, state: dict):
        return state

    def w_Global(self, s, state: dict):
        return state

    def w_If(self, s: ast.If, state: dict):
        if self.is_main_guard(s):
            return self.stmts(s.body, state)
        self.loads(s.test, state)
        a = self.stmts(s.body, dict(state))
        b = self.stmts(s.orelse, dict(state)) if s.orelse else dict(state)
        return merge(a, b)

    def _loop(self, entry: dict, head_fn):
        """ループの不動点。head_fn(head) が、1 周分を処理して (本体の終了状態, _Loop) を返す。"""
        head = dict(entry)
        ctx = _Loop()
        for _ in range(50):
            body_out, ctx = head_fn(head)
            back = body_out
            for c in ctx.continues:
                back = merge(back, c)
            new_head = merge(entry, back)
            if new_head == head:
                break
            head = new_head
        return head, ctx

    def w_While(self, s: ast.While, state: dict):
        def one(head: dict):
            ctx = _Loop()
            self.loops.append(ctx)
            self.loads(s.test, head)
            out = self.stmts(s.body, dict(head))
            self.loops.pop()
            return out, ctx

        head, ctx = self._loop(state, one)
        always = isinstance(s.test, ast.Constant) and bool(s.test.value)
        exit_state = None if always else dict(head)
        if s.orelse and exit_state is not None:  # else は、break なしで終わったときだけ実行される
            exit_state = self.stmts(s.orelse, exit_state)
        for b in ctx.breaks:
            exit_state = merge(exit_state, b)
        return exit_state

    def w_For(self, s: ast.For, state: dict):
        self.loads(s.iter, state)

        def one(head: dict):
            ctx = _Loop()
            self.loops.append(ctx)
            body_state = dict(head)
            self.store(s.target, body_state)
            out = self.stmts(s.body, body_state)
            self.loops.pop()
            return out, ctx

        head, ctx = self._loop(state, one)
        exit_state = dict(head)  # 反復が 0 回の場合を含む
        if s.orelse:
            exit_state = self.stmts(s.orelse, exit_state)
        for b in ctx.breaks:
            exit_state = merge(exit_state, b)
        return exit_state
