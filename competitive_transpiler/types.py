"""型の表現と、型の合成（join）。

型は不変の値で、構造的に比較できる。BOTTOM は「まだ決まっていない」を表す。
変数の型は、その変数に代入されるすべての値の型を join したものとする。
"""

from __future__ import annotations

import threading
import dataclasses
from dataclasses import dataclass, replace


class Type:
    pass


@dataclass(frozen=True)
class TPrim(Type):
    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class TOpaque(TPrim):
    """ライブラリが定義する、不透明な型（C++ の型名を持つ。メソッドと演算は、libs の登録表が決める）。"""

    cpp: str = ""


@dataclass(frozen=True)
class TList(Type):
    elem: Type

    def __str__(self) -> str:
        return f"list[{self.elem}]"


QUEUE_KINDS = {"fifo": 0, "lifo": 1, "priority": 2}  # rt::BasicQueue の Kind


@dataclass(frozen=True)
class TQueue(Type):
    """queue.Queue、LifoQueue、PriorityQueue、SimpleQueue（kind: fifo、lifo、priority）。
    list や deque のように、反復、添字、len、真偽値には使えない（put、get、empty、qsize などのメソッドだけ）。
    C++ では、rt::BasicQueue（runtime/45_queue.h）。"""

    elem: Type
    kind: str = "fifo"

    def __str__(self) -> str:
        return {"fifo": "queue.Queue", "lifo": "queue.LifoQueue", "priority": "queue.PriorityQueue"}[self.kind] + f"[{self.elem}]"


@dataclass(frozen=True)
class TArray(TList):
    """array.array（C++ では list と同じ rt::List。要素の型は、型コードで決まる）。list のメソッドのうち、array にあるものだけを使える。"""

    code: str = "i"

    def __str__(self) -> str:
        return f"array[{self.code}]"


@dataclass(frozen=True)
class TTuple(Type):
    elems: tuple

    def __str__(self) -> str:
        return "tuple[" + ", ".join(str(e) for e in self.elems) + "]"


@dataclass(frozen=True)
class TDict(Type):
    key: Type
    val: Type
    # "" は普通の dict、"default" は defaultdict（存在しないキーを読むと、値の型の初期値を挿入する）、
    # "counter" は Counter（存在しないキーを読むと 0）。C++ では、どれも同じ Dict で、動作モードだけが違う。
    kind: str = ""

    def __str__(self) -> str:
        name = {"": "dict", "default": "defaultdict", "counter": "Counter"}[self.kind]
        return f"{name}[{self.key}, {self.val}]"


@dataclass(frozen=True)
class TSet(Type):
    elem: Type

    def __str__(self) -> str:
        return f"set[{self.elem}]"


@dataclass(frozen=True)
class TFrozenSet(TSet):
    """An immutable, hashable set."""

    def __str__(self) -> str:
        return f"frozenset[{self.elem}]"


@dataclass(frozen=True)
class TVTuple(Type):
    """要素の型がそろった、長さが実行時に決まる tuple（permutations の結果、tuple(list) など）。"""
    elem: Type

    def __str__(self) -> str:
        return f"tuple[{self.elem}, ...]"


@dataclass(frozen=True)
class TClass(Type):
    """A user-defined instance, with explicit nullability for inference."""
    name: str
    nullable: bool = False

    def __str__(self) -> str:
        return f"Optional[{self.name}]" if self.nullable else self.name


@dataclass(frozen=True)
class TOpt(Type):
    """A nullable value represented by std::optional in generated C++."""
    inner: Type

    def __str__(self) -> str:
        return f"Optional[{self.inner}]"


@dataclass(frozen=True)
class TClassObj(Type):
    """クラスそのもの（classmethod の cls）。"""
    name: str

    def __str__(self) -> str:
        return f"type[{self.name}]"


@dataclass(frozen=True)
class TIter(Type):
    """iter(x) が返すイテレータ。位置を共有する（next や for で、続きから読む）。"""
    elem: Type

    def __str__(self) -> str:
        return f"iterator[{self.elem}]"


@dataclass(frozen=True)
class TUnion(Type):
    """型の違う値のどれかを取り得る値（arms: 取り得る型。平坦で、重複がなく、決まった順に並ぶ。2 つ以上）。

    list と int、str と list など、1 つの変数が、実行中に、型の違う値を持つ場合。C++ では、タグつきの値（rt::UnionValue）で、
    使うときに、arm（取り得る型）ごとに、静的に型付けした処理へ振り分ける。list などの arm は、参照を持つので、共有は保たれる。
    """
    arms: tuple[Type, ...]

    def __str__(self) -> str:
        return "union[" + " | ".join(str(a) for a in self.arms) + "]"


def union_of(*types: Type) -> Type:
    """型の和。ユニオン型は、arm に分けて、重複を除き、決まった順（型の名前）に並べる。arm が 1 つなら、その型。"""
    arms: list[Type] = []
    for t in types:
        for a in (t.arms if isinstance(t, TUnion) else (t,)):
            if a not in arms:
                arms.append(a)
    arms.sort(key=str)
    return arms[0] if len(arms) == 1 else TUnion(tuple(arms))


def union_merge(a: Type, b: Type) -> Type:
    """型の和。足す型が、既存の arm にちょうど合成できる（結果が、どちらかの型と同じで、int から float への変換を伴わない）なら、
    その arm と併合する（`list[int]` と `list[未決定]` は、`list[int]` 1 つ）。"""
    arms: list[Type] = []
    nullable = False
    def alternatives(t: Type):
        nonlocal nullable
        if t == NONE:
            nullable = True
        elif isinstance(t, TOpt):
            nullable = True
            yield from alternatives(t.inner)
        elif isinstance(t, TUnion):
            for arm in t.arms:
                yield from alternatives(arm)
        else:
            yield t
    for t in (a, b):
        for x in alternatives(t):
            for i, y in enumerate(arms):
                lossy: list[bool] = []
                try:
                    r = join(y, x, lambda: lossy.append(True), scalars=False)
                except JoinError:
                    continue
                if not lossy and (r == y or r == x):
                    arms[i] = r
                    break
            else:
                arms.append(x)
    if not arms:
        return NONE
    result = union_of(*arms)
    return opt_of(result) if nullable else result


@dataclass(frozen=True)
class TDeque(Type):
    elem: Type

    def __str__(self) -> str:
        return f"deque[{self.elem}]"


class FuncRef:
    """値として扱う関数の 1 つ（def で定義した関数、lambda、組み込み関数）。式の構文木と、その式がある範囲で区別する。"""

    def __init__(self, node, scope):
        self.node = node
        self.scope = scope

    def __eq__(self, other) -> bool:
        return isinstance(other, FuncRef) and self.node is other.node

    def __hash__(self) -> int:
        return id(self.node)


@dataclass(frozen=True)
class BoundFuncRef:
    """A Python function bound to an instance through a class attribute."""

    function: FuncRef
    receiver: Type


@dataclass(frozen=True)
class TFunc(Type):
    """関数の値。refs は、この型の値になり得る関数の集まり（呼び出すときは、すべての候補を型付けする）。
    params と ret は、呼び出される引数の型と、戻り値の型（C++ では std::function<ret(params...)>）。
    params が None のときは、引数の個数がまだ決まっていない（組み込み関数など）。"""
    refs: frozenset
    params: tuple | None = None
    ret: Type = None  # type: ignore[assignment]  # __post_init__ で BOTTOM にする

    def __post_init__(self) -> None:
        if self.ret is None:
            object.__setattr__(self, "ret", BOTTOM)

    def __str__(self) -> str:
        ps = "..." if self.params is None else ", ".join(str(p) for p in self.params)
        return f"function[({ps}) -> {self.ret}]"


BOTTOM = TPrim("<未決定>")
INT = TPrim("int")
FLOAT = TPrim("float")
BOOL = TPrim("bool")
STR = TPrim("str")
NONE = TPrim("None")
CLASS_REF = TOpaque("class reference", "rt::ClassRef")
EXC = TPrim("Exception")  # 例外のインスタンス（C++ では rt::PyException。`except E as e` の e など）
BYTES = TPrim("bytes")  # bytes（C++ では rt::Bytes。std::string を継承し、添字と反復は int、repr は b'...'）
FRACTION = TPrim("Fraction")  # fractions.Fraction（C++ では rt::Fraction。分子と分母は 64 ビット）
SCALAR_TYPES = (INT, FLOAT, BOOL, STR)  # スカラーの食い違いも、ユニオン型（arm がスカラー）にまとめる


def scalar_union() -> "TUnion":
    return TUnion(tuple(sorted(SCALAR_TYPES, key=str)))  # type: ignore[arg-type]


def scalar_arms(t: Type) -> tuple[Type, ...] | None:
    """スカラー（int、float、bool、str）か、arm がスカラーだけのユニオン型の、arm。それ以外は None。"""
    if t in SCALAR_TYPES:
        return (t,)
    if isinstance(t, TUnion) and all(a in SCALAR_TYPES for a in t.arms):
        return t.arms
    return None


# クラスの継承関係（クラス名 -> 基底クラスの名前。基底がなければ None）。Infer が、クラスを集めるときに登録する。
# 変換は、1 つのスレッドの中で完結する（テスト実行器は、複数のスレッドで同時に変換する）ので、スレッドごとに持つ
_class_state = threading.local()


class _ClassBase:
    """スレッドごとの、クラスの継承関係の表への窓口（CLASS_BASE[名前] = 基底、CLASS_BASE.clear()）。"""

    @staticmethod
    def _table() -> dict[str, str | None]:
        if not hasattr(_class_state, "bases"):
            _class_state.bases = {}
        return _class_state.bases

    def __setitem__(self, name: str, base: str | None) -> None:
        self._table()[name] = base

    def get(self, name: str, default=None):
        return self._table().get(name, default)

    def __getitem__(self, name: str):
        return self._table()[name]

    def clear(self) -> None:
        self._table().clear()


CLASS_BASE = _ClassBase()


def class_chain(name: str) -> list[str]:
    """クラス名から、基底クラスをたどった並び（自分が先頭）。"""
    out = [name]
    while CLASS_BASE.get(out[-1]) is not None:
        out.append(CLASS_BASE[out[-1]])  # type: ignore[arg-type]
    return out


def is_subclass(name: str, base: str) -> bool:
    return base in class_chain(name)


def common_base(a: str, b: str) -> str | None:
    """2 つのクラスの、共通の基底クラスのうち、最も近いもの。なければ None。"""
    chain_b = set(class_chain(b))
    return next((c for c in class_chain(a) if c in chain_b), None)


class JoinError(Exception):
    def __init__(self, a: Type, b: Type):
        super().__init__(f"{a} と {b}")
        self.a = a
        self.b = b


# 要素の型を 1 つ持つ型（フィールド elem）。作り直しは、replace(t, elem=...) で行う（kind や型コードなど、ほかのフィールドと型そのものを保つ）
ELEM_TYPES = (TList, TSet, TDeque, TQueue, TVTuple, TIter)


def is_shared_ref(t: Type) -> bool:
    """代入や引数で、実体を共有する（参照として渡る）コンテナの型か。要素の型が広がったら、渡し元にも戻す対象（refine）。"""
    return isinstance(t, (TList, TDict, TSet, TDeque, TQueue))


def is_unhashable(t: Type) -> bool:
    """dict のキーや set の要素にできない型か（Python では TypeError）。Queue は、ハッシュできる。"""
    if isinstance(t, (TList, TDict, TDeque)) or (isinstance(t, TSet) and not isinstance(t, TFrozenSet)):
        return True
    if isinstance(t, TVTuple):
        return is_unhashable(t.elem)
    if isinstance(t, TUnion):
        return any(is_unhashable(a) for a in t.arms)
    return isinstance(t, TTuple) and any(is_unhashable(e) for e in t.elems)


def is_complete(t: Type) -> bool:
    """型の中に BOTTOM を含まないか。"""
    if t == BOTTOM:
        return False
    if isinstance(t, ELEM_TYPES):
        return is_complete(t.elem)
    if isinstance(t, TOpt):
        return is_complete(t.inner)
    if isinstance(t, TDict):
        return is_complete(t.key) and is_complete(t.val)
    if isinstance(t, TTuple):
        return all(is_complete(e) for e in t.elems)
    if isinstance(t, TFunc):
        return t.params is not None and all(is_complete(p) for p in t.params) and is_complete(t.ret)
    if isinstance(t, TUnion):
        return all(is_complete(a) for a in t.arms)
    return True


def fill_default(t: Type, top: bool = True) -> Type | None:
    """コンテナの中の「未決定」を int で埋める。埋められなければ None。

    要素が一度も観測されない空のコンテナは、要素の型が何であっても動作が変わらないため、
    任意の型（int）に決めてよい。コンテナの外にある未決定（値が一度も代入されない変数など）は埋めない。
    """
    if t == BOTTOM:
        return None if top else INT
    if isinstance(t, ELEM_TYPES):
        e = fill_default(t.elem, False)
        return None if e is None else replace(t, elem=e)
    if isinstance(t, TOpt):
        e = fill_default(t.inner, False)
        return None if e is None else TOpt(e)
    if isinstance(t, TDict):
        k, v = fill_default(t.key, False), fill_default(t.val, False)
        return None if k is None or v is None else TDict(k, v, t.kind)
    if isinstance(t, TTuple):
        es = [fill_default(e, True) for e in t.elems]  # タプルの要素は、コンテナの外と同じ扱い
        return None if any(e is None for e in es) else TTuple(tuple(es))
    if isinstance(t, TUnion):
        arms = [fill_default(a, False) for a in t.arms]
        return None if any(a is None for a in arms) else union_of(*arms)  # type: ignore[arg-type]
    if isinstance(t, TFunc):
        # 呼ばれない関数の値は、引数と戻り値の型が観測されない。値を使わないので、何でもよい（int と仮定する）
        if t.params is None:
            return None
        ps = [fill_default(p, False) for p in t.params]
        r = NONE if t.ret == BOTTOM else fill_default(t.ret, False)
        return None if any(p is None for p in ps) or r is None else TFunc(t.refs, tuple(ps), r)
    return t


def is_intlike(t: Type) -> bool:
    return t in (INT, BOOL)


def is_numeric(t: Type) -> bool:
    return t in (INT, BOOL, FLOAT)


def opt_of(t: Type) -> Type:
    """t の値に None も加えた型。"""
    if isinstance(t, TClass):
        return replace(t, nullable=True)
    if t in (NONE, BOTTOM) or isinstance(t, (TOpt, TClassObj)):
        return t
    return TOpt(t)


def unopt(t: Type) -> Type:
    """Optional の値を、None でないものとして使うときの型。"""
    return t.inner if isinstance(t, TOpt) else t


def fill_holes(t: Type, ann: Type | None) -> Type:
    """推論した型 t の、未決定の位置（BOTTOM、None だけの型）だけを、注釈の型 ann で補う。

    推論が決めた型は、注釈で変えない（Python は注釈を実行時に検査しないので、注釈は間違っていてもよい）。
    """
    if ann is None or t == ann:
        return t
    if t == BOTTOM:
        return ann
    if t == NONE:
        return opt_of(ann) if isinstance(ann, (TOpt, TClass)) else t
    if isinstance(t, TOpt):
        return TOpt(fill_holes(t.inner, unopt(ann)))
    if isinstance(t, ELEM_TYPES) and isinstance(ann, type(t)) and getattr(t, "kind", None) == getattr(ann, "kind", None):
        return replace(t, elem=fill_holes(t.elem, ann.elem))  # TQueue は、種類（kind）が同じときだけ
    if isinstance(t, TDict) and isinstance(ann, TDict):
        return TDict(fill_holes(t.key, ann.key), fill_holes(t.val, ann.val), t.kind)
    if isinstance(t, TTuple) and isinstance(ann, TTuple) and len(t.elems) == len(ann.elems):
        return TTuple(tuple(fill_holes(x, y) for x, y in zip(t.elems, ann.elems)))
    return t


def value_type(t: Type) -> Type:
    """値そのものを使う（計算、添字、メソッドの呼び出しなど）ときの型。

    Optional は中身の型にする。None だけの型は、型の合成の途中では、あとで値の型に広がり得るので、未決定とみなす
    （最後まで None のままなら、その値を使う式は実行時に TypeError になるが、変換はまだ対応していない）。
    """
    t = unopt(t)
    return BOTTOM if t == NONE else t


def join(a: Type, b: Type, on_lossy=None, scalars: bool = True, elem_union: bool = False, union: bool = False) -> Type:
    """2 つの型を 1 つにまとめる（詳細は _join）。union が真のときは、まとめられなければ、ユニオン型（型の違う値のどれか）にする。"""
    if not union:
        return _join(a, b, on_lossy, scalars, elem_union)
    try:
        return _join(a, b, on_lossy, scalars, elem_union)
    except JoinError:
        return union_merge(a, b)


MAX_TYPE_DEPTH = 24


def type_depth(t: Type, limit: int = MAX_TYPE_DEPTH) -> int:
    """型の入れ子の深さ（list[list[int]] は 3）。limit を超えるところは、数えずに打ち切る（その場合、limit より大きい値を返す）。"""
    if limit < 0:
        return 1
    best = 0
    for f in dataclasses.fields(t) if dataclasses.is_dataclass(t) else ():
        v = getattr(t, f.name)
        for c in v if isinstance(v, tuple) else (v,):
            if isinstance(c, Type):
                best = max(best, type_depth(c, limit - 1))
        if best > limit:
            break
    return 1 + best


def join_elem(a: Type, b: Type, on_lossy=None, elem_union: bool = False, hashed: bool = False) -> Type:
    """コンテナの要素の型を合成する。int と float は、float にそろえずに、ユニオン型にする
    （要素ごとに、値が int か float かが決まる: `[inf, 0]` の 0 は、int のまま出力される）。
    ユニオン型にするのは elem_union が真のときだけ。偽のときは、JoinError（呼び出し側が elem_union で、もう一度合成する）。
    set の要素と dict のキー（hashed）は、`1 == 1.0` で同じ要素になるので、float にそろえる（ユニオン型にしない）。"""
    if {a, b} == {INT, FLOAT} and not hashed:
        if not elem_union:
            raise JoinError(a, b)
        return union_of(INT, FLOAT)
    return join(a, b, on_lossy, elem_union, elem_union)


def _join(a: Type, b: Type, on_lossy=None, scalars: bool = True, elem_union: bool = False) -> Type:
    """2 つの型を 1 つにまとめる。まとめられなければ JoinError。

    int と float は float にまとめる。このとき on_lossy が呼ばれる
    （int の値が float として出力され、Python と表示が変わる場合があるため）。
    scalars が真のとき、int、float、bool、str の食い違いは、ユニオン型（arm がスカラー）にまとめる。
    コンテナの要素の型を合成するときは、elem_union にする（既定は偽: list[int] の値を、list[ユニオン型] の変数へは、参照のまま渡せないため）。
    elem_union が真のときは、要素の型の食い違いも、ユニオン型にまとめる（`list[int]` と `list[str]` は `list[union[int | str]]`）。
    変数などの型の更新で、合成できなかったときだけ、この指定で、もう一度合成する（`Infer.widen`）。
    union が真のときは、合成できない 2 つの型を、ユニオン型（型の違う値のどれか）にする（要素には広げない: 値そのものの型の和）。
    """
    if a == b:
        return a
    if a == BOTTOM:
        return b
    if b == BOTTOM:
        return a
    if a == NONE:  # None との合成: クラスの値は、None（空の参照）も取り得る。それ以外は Optional にする
        return opt_of(b)
    if b == NONE:
        return opt_of(a)
    if isinstance(a, TOpt) or isinstance(b, TOpt):
        return opt_of(_join(unopt(a), unopt(b), on_lossy, scalars, elem_union))
    if isinstance(a, TUnion) or isinstance(b, TUnion):  # ユニオン型: 片方の arm なら、そのユニオン。それ以外は、union が真のときだけ、arm を足す
        u = union_merge(a, b)
        if u == a or u == b:
            return u
        if scalars and scalar_arms(a) is not None and scalar_arms(b) is not None:
            return u  # スカラーだけのユニオン型に、スカラーを足す
        raise JoinError(a, b)
    if isinstance(a, TArray) or isinstance(b, TArray):  # array は、同じ型コードの array とだけ合成できる（list とは別の型）
        if isinstance(a, TArray) and isinstance(b, TArray) and a.code == b.code:
            return TArray(join(a.elem, b.elem, on_lossy, False), a.code)  # array の要素の型は、型コードで決まる
        raise JoinError(a, b)
    if isinstance(a, TQueue) or isinstance(b, TQueue):  # 同じ種類の Queue どうしだけ合成できる
        if isinstance(a, TQueue) and isinstance(b, TQueue) and a.kind == b.kind:
            return TQueue(join_elem(a.elem, b.elem, on_lossy, elem_union), a.kind)
        raise JoinError(a, b)
    if type(a) is type(b) and isinstance(a, ELEM_TYPES):  # list、set、deque、tuple[T, ...]、iterator
        if elem_union and not isinstance(a, (TQueue, TIter)):
            try:
                return replace(a, elem=join_elem(a.elem, b.elem, on_lossy, True, isinstance(a, TSet)))
            except JoinError:
                ea, eb = unopt(a.elem), unopt(b.elem)
                if all(isinstance(x, (TList, TTuple, TVTuple, TDict, TSet, TDeque, TClass, TUnion)) or x in (INT, FLOAT, BOOL, STR, BYTES)
                       for x in (ea, eb)) and a.elem != BOTTOM and b.elem != BOTTOM:
                    return replace(a, elem=union_merge(a.elem, b.elem))  # 要素の型が食い違う（list[int] と int など）: 要素をユニオン型にする
                raise
        return replace(a, elem=join_elem(a.elem, b.elem, on_lossy, elem_union, isinstance(a, TSet)))
    if isinstance(a, TDict) and isinstance(b, TDict):
        if a.kind and b.kind and a.kind != b.kind:
            raise JoinError(a, b)
        # 種類が片方だけ決まっている場合（値の型の補完で作られた普通の dict との合成）は、決まっている種類にそろえる
        return TDict(join_elem(a.key, b.key, on_lossy, elem_union, True), join_elem(a.val, b.val, on_lossy, elem_union), a.kind or b.kind)
    if isinstance(a, TTuple) and isinstance(b, TTuple) and len(a.elems) == len(b.elems):
        return TTuple(tuple(join(x, y, on_lossy, scalars, elem_union) for x, y in zip(a.elems, b.elems)))
    if elem_union and isinstance(a, (TTuple, TVTuple)) and isinstance(b, (TTuple, TVTuple)):
        # 長さの違う tuple は、要素の型をそろえた、長さが実行時に決まる tuple（tuple[T, ...]）にまとめる
        elem: Type = BOTTOM
        for x in (*(a.elems if isinstance(a, TTuple) else (a.elem,)), *(b.elems if isinstance(b, TTuple) else (b.elem,))):
            elem = join(elem, x, on_lossy, True, True)
        return TVTuple(elem)
    if isinstance(a, TFunc) and isinstance(b, TFunc):
        if a.params is None or b.params is None:
            params = a.params if b.params is None else b.params
        elif len(a.params) == len(b.params):
            params = tuple(join(x, y, on_lossy, False) for x, y in zip(a.params, b.params))
        else:
            raise JoinError(a, b)
        return TFunc(a.refs | b.refs, params, join(a.ret, b.ret, on_lossy, False))
    if {a, b} == {INT, FLOAT}:
        if on_lossy is not None:
            on_lossy()
        return FLOAT
    if {a, b} <= {INT, BOOL, FRACTION} and FRACTION in (a, b):
        return FRACTION  # int と Fraction が混在する変数は、Fraction にそろえる（int の値も、Fraction として扱う）
    if isinstance(a, TClass) and isinstance(b, TClass):  # 継承関係のあるクラスは、共通の基底クラスにまとめる
        c = common_base(a.name, b.name)
        if c is not None:
            return TClass(c, a.nullable or b.nullable)
    if scalars and a in SCALAR_TYPES and b in SCALAR_TYPES:
        return union_of(a, b)
    raise JoinError(a, b)


def ctype(t: Type) -> str:
    """型に対応する C++ の型名。"""
    if isinstance(t, TOpaque):
        return t.cpp
    if t == INT:
        return "rt::Int"
    if t == FLOAT:
        return "double"
    if t == BOOL:
        return "bool"
    if t == STR:
        return "rt::Str"
    if t == NONE:
        return "rt::NoneType"
    if t == FRACTION:
        return "rt::Fraction"
    if t == BYTES:
        return "rt::Bytes"
    if t == EXC:
        return "rt::PyException"
    if isinstance(t, TList):
        return f"rt::List<{ctype(t.elem)}>"
    if isinstance(t, TFrozenSet):
        return f"rt::FrozenSet<{ctype(t.elem)}>"
    if isinstance(t, TSet):
        return f"rt::Set<{ctype(t.elem)}>"
    if isinstance(t, TDeque):
        return f"rt::Deque<{ctype(t.elem)}>"
    if isinstance(t, TQueue):
        return f"rt::BasicQueue<{ctype(t.elem)}, {QUEUE_KINDS[t.kind]}>"
    if isinstance(t, TVTuple):
        return f"rt::VTuple<{ctype(t.elem)}>"
    if isinstance(t, TIter):
        return f"rt::Iter<{ctype(t.elem)}>"
    if isinstance(t, TClass):
        return f"std::shared_ptr<{t.name}>"
    if isinstance(t, TOpt):
        return f"std::optional<{ctype(t.inner)}>"
    if isinstance(t, TDict):
        return f"rt::Dict<{ctype(t.key)}, {ctype(t.val)}>"
    if isinstance(t, TTuple):
        return "std::tuple<" + ", ".join(ctype(e) for e in t.elems) + ">"
    if isinstance(t, TUnion):
        return "rt::UnionValue<" + ", ".join(ctype(a) for a in t.arms) + ">"
    if isinstance(t, TFunc):
        ret = "void" if t.ret == NONE else ctype(t.ret)
        return f"std::function<{ret}({', '.join(ctype(p) for p in (t.params or ()))})>"
    raise ValueError(f"C++ の型にできない型: {t}")


def eq_family(t: Type) -> str | None:
    """== で、同じ家族の値としか等しくならない型の、家族の名前。決められない型は None。

    数値（int、float、bool）は、互いに等しくなりうる。list と tuple、str と bytes などは、別の家族で、== は常に False になる。
    """
    if t in (INT, FLOAT, BOOL):
        return "number"
    if t == NONE:
        return "none"
    if t == STR:
        return "str"
    if t == BYTES:
        return "bytes"
    if isinstance(t, TList) and not isinstance(t, TArray):
        return "list"
    if isinstance(t, (TTuple, TVTuple)):
        return "tuple"
    if isinstance(t, TSet):
        return "set"
    if isinstance(t, TDict):
        return "dict"
    return None


SCALAR_UNION = scalar_union()  # bool | float | int | str（C++ では rt::ScalarUnion）
EXC_ARG = TOpt(SCALAR_UNION)  # 例外の引数 e.args[i]: None か、数、str（C++ では rt::ExcArg）
