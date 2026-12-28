"""Variable splitting (def-use webs).

Even with the same name, variables can be treated separately when their value-flow ranges
(from an assignment to the uses that read it) do not overlap. In the following code, for example,
a is split into a str variable and an int variable:

    a = input()        # web 1: str
    n = int(a)
    a = n * 2          # web 2: int (the earlier a is no longer read)
    print(a)

Steps:
1. Analyze reaching definitions over structured statements (if / while / for / break / continue / return).
   A reaching definition is the set of assignments that may have decided a variable's value at each program point.
2. For each use (read of a variable), group all assignments reaching that use into one group (union-find).
   A use cannot distinguish which reaching assignment decided the value, so they must be the same variable.
3. Make each group (web) a distinct variable, with its own type.

If values of different types reach the same use at a merge point, the split is impossible (one web).
Type inference reports the resulting type conflict as before.
"""

from __future__ import annotations

import ast

from .ast_utils import is_main_guard

State = "dict[str, frozenset[int]] | None"


def merge(a, b):
    """Merge the states of two reaching definitions. None means "does not reach"."""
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
    def __init__(self, splittable: set[str], params: list[str]) -> None:
        self.splittable = set(splittable)
        self.captured: set[str] = set()
        self.params = list(params)
        self.parent: list[int] = []  # union-find (elements are assignment IDs)
        self.def_name: list[str] = []
        self.param_def: dict[
            int, str
        ] = {}  # assignment ID -> parameter name (assignment at function entry)
        self.undef: dict[
            str, int
        ] = {}  # variable name -> assignment ID representing "not assigned"
        self.use_defs: dict[
            int, tuple[ast.Name, set[int]]
        ] = {}  # read -> set of reaching assignments
        self.store_def: dict[int, int] = {}  # written Name -> assignment ID
        self.aug_targets: list[
            int
        ] = []  # x in x += ... (read and written x must be the same web)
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
            self.parent[max(ra, rb)] = min(
                ra, rb
            )  # the representative is the earliest assignment

    # ------------------------------------------------------------ execution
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
        # In list and set, x += ... mutates in place (visible through aliases), so the read x and
        # the written x must be the same variable.
        for nid in self.aug_targets:
            if nid in self.store_def and nid in self.use_defs:
                self.union(self.store_def[nid], min(self.use_defs[nid][1]))
        return self

    def result(self) -> tuple[dict[int, int], dict[int, int]]:
        """(id of a read Name -> web, id of a written Name -> web). A web is the representative assignment ID."""
        load_web = {
            nid: self.find(min(ids))
            for nid, (_, ids) in self.use_defs.items()
            if ids
        }
        store_web = {nid: self.find(d) for nid, d in self.store_def.items()}
        return load_web, store_web

    # ------------------------------------------------------------ expressions
    def dead_state(self) -> dict[str, frozenset[int]]:
        return {n: frozenset({d}) for n, d in self.undef.items()}

    def record_use(self, node: ast.Name, state: dict) -> None:
        ids = state.get(node.id)
        if ids is None:
            return
        prev = self.use_defs.get(id(node))
        self.use_defs[id(node)] = (node, (prev[1] | ids) if prev else set(ids))

    def loads(
        self, e, state: dict | None, shadow: frozenset = frozenset()
    ) -> None:
        """Record reads, using None for deferred reads in lambda bodies."""
        if e is None:
            return
        if isinstance(e, ast.Name):
            if (
                isinstance(e.ctx, ast.Load)
                and e.id in self.splittable
                and e.id not in shadow
            ):
                if state is None:
                    self.captured.add(e.id)
                else:
                    self.record_use(e, state)
            return
        if isinstance(e, ast.Lambda):
            for default in (*e.args.defaults, *e.args.kw_defaults):
                self.loads(default, state, shadow)
            params = frozenset(
                a.arg
                for a in ast.iter_child_nodes(e.args)
                if isinstance(a, ast.arg)
            )
            self.loads(e.body, None, shadow | params)
            return
        if isinstance(
            e, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
        ):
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
        """Record an assignment target. Mutates state. The assignment ID is fixed per Name (it does not grow on iteration)."""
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

    # ------------------------------------------------------------ statements
    def stmts(self, body: list[ast.stmt], state):
        for s in body:
            if state is None:
                # Unreachable code. Reaching definitions are meaningless, but process it with a provisional state so Names resolve.
                self.stmt(s, self.dead_state())
                continue
            state = self.stmt(s, state)
        return state

    def stmt(self, s: ast.stmt, state: dict):
        m = getattr(self, "w_" + type(s).__name__, None)
        if m is not None:
            return m(s, state)
        for child in ast.iter_child_nodes(
            s
        ):  # unsupported statement; record reads only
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
                self.record_use(s.target, state)  # x += 1 reads x and writes x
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
        if is_main_guard(s):
            return self.stmts(s.body, state)
        self.loads(s.test, state)
        a = self.stmts(s.body, dict(state))
        b = self.stmts(s.orelse, dict(state)) if s.orelse else dict(state)
        return merge(a, b)

    def _loop(self, entry: dict, head_fn):
        """Loop fixed point. head_fn(head) processes one iteration and returns (body exit state, _Loop)."""
        head = dict(entry)
        ctx = _Loop()
        for _ in range(50):
            body_out, ctx = head_fn(head)
            back = body_out
            for c in ctx.continues:
                back = merge(back, c)
            new_head = merge(entry, back)
            assert (
                new_head is not None
            )  # The entry state always reaches the loop head.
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
        if (
            s.orelse and exit_state is not None
        ):  # else runs only when the loop finished without break
            exit_state = self.stmts(s.orelse, exit_state)
        for b in ctx.breaks:
            exit_state = merge(exit_state, b)
        return exit_state

    def w_Try(self, s: ast.Try, state: dict):
        """Reaching definitions through try/except/finally.

        A handler may run after any prefix of the try body, so it starts from the
        merge of the entry state and the normal body exit. Break/continue/return
        inside a handler are recorded through the enclosing loop as usual.
        """
        body_out = self.stmts(s.body, dict(state))
        if body_out is not None and s.orelse:
            body_out = self.stmts(s.orelse, body_out)
        exits = [] if body_out is None else [body_out]
        for handler in s.handlers:
            start = (
                merge(dict(state), body_out)
                if body_out is not None
                else dict(state)
            )
            h_out = self.stmts(handler.body, start)
            if h_out is not None:
                exits.append(h_out)
        out = None
        for e in exits:
            out = merge(out, e)
        if s.finalbody:
            out = self.stmts(
                s.finalbody, out if out is not None else dict(state)
            )
        return out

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
        exit_state = dict(head)  # includes the case of zero iterations
        if s.orelse:
            exit_state = self.stmts(s.orelse, exit_state)
        for b in ctx.breaks:
            exit_state = merge(exit_state, b)
        return exit_state
