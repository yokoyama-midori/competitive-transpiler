"""Type representation and composition (join).

Types are immutable values compared structurally. BOTTOM means "not decided yet".
A variable's type is the join of the types of all values assigned to it.
"""

from __future__ import annotations

import dataclasses
import threading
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
    """A library-defined opaque type (it has a C++ type name; methods and operations are determined by the libs registry)."""

    cpp: str = ""


@dataclass(frozen=True)
class TList(Type):
    elem: Type

    def __str__(self) -> str:
        return f"list[{self.elem}]"


QUEUE_KINDS = {"fifo": 0, "lifo": 1, "priority": 2}  # kind of rt::BasicQueue


@dataclass(frozen=True)
class TQueue(Type):
    """queue.Queue, LifoQueue, PriorityQueue, or SimpleQueue (kind: fifo, lifo, priority).

    Like list and deque, it cannot be used for iteration, indexing, len, or truthiness (only methods such as put, get, empty, qsize). In C++, rt::BasicQueue (runtime/45_queue.h).
    """

    elem: Type
    kind: str = "fifo"

    def __str__(self) -> str:
        return {
            "fifo": "queue.Queue",
            "lifo": "queue.LifoQueue",
            "priority": "queue.PriorityQueue",
        }[self.kind] + f"[{self.elem}]"


@dataclass(frozen=True)
class TArray(TList):
    """array.array (C++ uses the same rt::List as list; the element type is determined by the typecode). Only list methods available on array can be used."""

    code: str = "i"

    def __str__(self) -> str:
        return f"array[{self.code}]"


@dataclass(frozen=True)
class TRange(Type):
    """A range value. Unlike TArray it is not a list and keeps start/step/length."""

    def __str__(self) -> str:
        return "range"


@dataclass(frozen=True)
class TRangeFunc(Type):
    """The range builtin used as a value: callable with 1 to 3 int arguments."""

    def __str__(self) -> str:
        return "Callable[[int], range]"


def cap_titer_depth(t: Type, depth: int = 0) -> Type:
    """Truncate iterator nesting beyond two levels (recursive generators yield generators of their own type)."""
    if isinstance(t, TIter):
        if depth >= 2:
            return TIter(BOTTOM)
        return TIter(cap_titer_depth(t.elem, depth + 1))
    if dataclasses.is_dataclass(t):
        changes = {}
        for f in dataclasses.fields(t):
            v = getattr(t, f.name)
            if isinstance(v, Type):
                nv = cap_titer_depth(v, depth)
            elif isinstance(v, tuple):
                nv = tuple(
                    cap_titer_depth(x, depth) if isinstance(x, Type) else x
                    for x in v
                )
            else:
                continue
            if nv != v:
                changes[f.name] = nv
        return replace(t, **changes) if changes else t
    return t


def titer_depth(t: Type) -> int:
    """The maximum nesting depth of TIter inside t (through any container)."""
    if isinstance(t, TIter):
        return 1 + titer_depth(t.elem)
    if dataclasses.is_dataclass(t):
        best = 0
        for f in dataclasses.fields(t):
            v = getattr(t, f.name)
            if isinstance(v, Type):
                best = max(best, titer_depth(v))
            elif isinstance(v, tuple):
                for x in v:
                    if isinstance(x, Type):
                        best = max(best, titer_depth(x))
        return best
    return 0


@dataclass(frozen=True)
class TTuple(Type):
    elems: tuple

    def __str__(self) -> str:
        return "tuple[" + ", ".join(str(e) for e in self.elems) + "]"


@dataclass(frozen=True)
class TDict(Type):
    key: Type
    val: Type
    # "" is a normal dict, "default" is defaultdict (reading a missing key inserts the value type's default),
    # "counter" is Counter (reading a missing key returns 0). In C++, all use the same Dict with a different mode.
    kind: str = ""

    def __str__(self) -> str:
        name = {"": "dict", "default": "defaultdict", "counter": "Counter"}[
            self.kind
        ]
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
    """A tuple with a uniform element type and a length decided at runtime (results of permutations, tuple(list), etc.)."""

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
    """The class itself (the cls of a classmethod)."""

    name: str

    def __str__(self) -> str:
        return f"type[{self.name}]"


@dataclass(frozen=True)
class TIter(Type):
    """An iterator returned by iter(x). It shares its position (next and for continue from where it stopped)."""

    elem: Type

    def __str__(self) -> str:
        return f"iterator[{self.elem}]"


@dataclass(frozen=True)
class TUnion(Type):
    """A value that may be any of several types (arms: the possible types, flattened, deduplicated, and ordered; at least two).

    For a variable that can hold values of different types at runtime, such as list and int, or str and list. In C++ this is a tagged value (rt::UnionValue),
    dispatched to statically typed code per arm when used. Arms such as list hold references, so sharing is preserved.
    """

    arms: tuple[Type, ...]

    def __str__(self) -> str:
        return "union[" + " | ".join(str(a) for a in self.arms) + "]"


def union_arms(t: Type) -> tuple[Type, ...]:
    """Return the alternatives at the top level, preserving optional and container types."""
    return t.arms if isinstance(t, TUnion) else (t,)


def union_of(*types: Type) -> Type:
    """Union of types. Union types are split into arms, deduplicated, and ordered by type name. One arm means that type."""
    arms: list[Type] = []
    for t in types:
        for a in union_arms(t):
            if a not in arms:
                arms.append(a)
    arms.sort(key=str)
    return arms[0] if len(arms) == 1 else TUnion(tuple(arms))


def union_merge(a: Type, b: Type) -> Type:
    """Form the union of two types.

    If the added type merges exactly into an existing arm (the result equals one of the types, with no int-to-float conversion),
    merge it into that arm (`list[int]` and `list[not decided]` become one `list[int]`).
    """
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
                    r = join(
                        y,
                        x,
                        lambda lossy=lossy: lossy.append(True),
                        scalars=False,
                    )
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
    """One of the functions used as a value (a def function, lambda, or builtin), distinguished by its expression and scope."""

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
    """A function value.

    refs is the set of functions this value may be; all candidates are typed when called.
    params and ret are the argument types and return type (in C++, std::function<ret(params...)>).
    params is None while the arity is still unknown (e.g. builtins).
    """

    refs: frozenset
    params: tuple | None = None
    ret: Type = None  # type: ignore[assignment]  # __post_init__ sets this to BOTTOM

    def __post_init__(self) -> None:
        if self.ret is None:
            object.__setattr__(self, "ret", BOTTOM)

    def __str__(self) -> str:
        ps = (
            "..."
            if self.params is None
            else ", ".join(str(p) for p in self.params)
        )
        return f"function[({ps}) -> {self.ret}]"


BOTTOM = TPrim("<not decided>")
INT = TPrim("int")
FLOAT = TPrim("float")
COMPLEX = TPrim("complex")
BOOL = TPrim("bool")
STR = TPrim("str")
NONE = TPrim("None")
CLASS_REF = TOpaque("class reference", "rt::ClassRef")
EXC = TPrim(
    "Exception"
)  # an exception instance (in C++, rt::PyException; e.g. e in `except E as e`)
BYTES = TPrim(
    "bytes"
)  # bytes (in C++, rt::Bytes; inherits std::string; indexing and iteration yield int, repr is b'...')
FRACTION = TPrim(
    "Fraction"
)  # fractions.Fraction (in C++, rt::Fraction; numerator and denominator are 64-bit)
SCALAR_TYPES = (
    INT,
    FLOAT,
    COMPLEX,
    BOOL,
    STR,
)  # scalar mismatches are also combined into a union (scalar arms)
PYTHON_PRIMITIVES: dict[TPrim, type] = {
    INT: int,
    FLOAT: float,
    COMPLEX: complex,
    BOOL: bool,
    STR: str,
    BYTES: bytes,
}


def scalar_union() -> "TUnion":
    # Exception arguments use a fixed ABI (rt::ScalarUnion).
    return TUnion((BOOL, FLOAT, INT, STR))


def scalar_arms(t: Type) -> tuple[Type, ...] | None:
    """The arms of a scalar (int, float, bool, str) or of a union whose arms are all scalars; otherwise None."""
    if t in SCALAR_TYPES:
        return (t,)
    if isinstance(t, TUnion) and all(a in SCALAR_TYPES for a in t.arms):
        return t.arms
    return None


# Class inheritance (class name -> base class name, or None). Infer registers classes here.
# Compilation is confined to one thread (the test runner transpiles with several threads), so this is thread-local.
_class_state = threading.local()


class _ClassBase:
    """Thread-local accessor for the class inheritance table (CLASS_BASE[name] = base, CLASS_BASE.clear())."""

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
    """The chain of base classes from a class name (the class itself first)."""
    out = [name]
    while CLASS_BASE.get(out[-1]) is not None:
        out.append(CLASS_BASE[out[-1]])  # type: ignore[arg-type]
    return out


def is_subclass(name: str, base: str) -> bool:
    return base in class_chain(name)


def common_base(a: str, b: str) -> str | None:
    """The nearest common base class of two classes, or None."""
    chain_b = set(class_chain(b))
    return next((c for c in class_chain(a) if c in chain_b), None)


class JoinError(Exception):
    def __init__(self, a: Type, b: Type):
        super().__init__(f"{a} and {b}")
        self.a = a
        self.b = b


# A type with one element type (field elem). Rebuild with replace(t, elem=...) to keep other fields and the kind (e.g. typecode).
ELEM_TYPES = (TList, TSet, TDeque, TQueue, TVTuple, TIter)


def is_shared_ref(t: Type) -> bool:
    """A container type passed by reference, so assignment and arguments share the value; widening its element type refines the source (refine)."""
    return isinstance(t, (TList, TDict, TSet, TDeque, TQueue))


def is_unhashable(t: Type) -> bool:
    """A type that cannot be a dict key or set element (TypeError in Python). Queue values are hashable."""
    if isinstance(t, (TList, TDict, TDeque)) or (
        isinstance(t, TSet) and not isinstance(t, TFrozenSet)
    ):
        return True
    if isinstance(t, TVTuple):
        return is_unhashable(t.elem)
    if isinstance(t, TUnion):
        return any(is_unhashable(a) for a in t.arms)
    return isinstance(t, TTuple) and any(is_unhashable(e) for e in t.elems)


def is_complete(t: Type) -> bool:
    """Whether the type contains no BOTTOM anywhere."""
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
        return (
            t.params is not None
            and all(is_complete(p) for p in t.params)
            and is_complete(t.ret)
        )
    if isinstance(t, TUnion):
        return all(is_complete(a) for a in t.arms)
    return True


def fill_default(t: Type, top: bool = True) -> Type | None:
    """Fill undecided positions inside containers with int. Return None if impossible.

    An empty container whose elements are never observed behaves the same for any element type, so
    any type (int) is acceptable. Undecided positions outside containers (e.g. a variable never assigned) are not filled.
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
        es = [
            fill_default(e, True) for e in t.elems
        ]  # tuple elements are treated like values outside containers
        return None if any(e is None for e in es) else TTuple(tuple(es))
    if isinstance(t, TUnion):
        arms = [fill_default(a, False) for a in t.arms]
        return None if any(a is None for a in arms) else union_of(*arms)  # type: ignore[arg-type]
    if isinstance(t, TFunc):
        # An uncalled function value never has its arguments or return type observed. Since it is never used, any type works (assume int).
        if t.params is None:
            return None
        ps = [fill_default(p, False) for p in t.params]
        r = NONE if t.ret == BOTTOM else fill_default(t.ret, False)
        return (
            None
            if any(p is None for p in ps) or r is None
            else TFunc(t.refs, tuple(ps), r)
        )
    return t


def is_intlike(t: Type) -> bool:
    return t in (INT, BOOL)


def is_numeric(t: Type) -> bool:
    return t in (INT, BOOL, FLOAT)


def opt_of(t: Type) -> Type:
    """The type of t plus None."""
    if isinstance(t, TClass):
        return replace(t, nullable=True)
    if t in (NONE, BOTTOM) or isinstance(t, (TOpt, TClassObj)):
        return t
    return TOpt(t)


def unopt(t: Type) -> Type:
    """The type of an Optional value used as a non-None value."""
    return t.inner if isinstance(t, TOpt) else t


def fill_holes(t: Type, ann: Type | None) -> Type:
    """Fill only the undecided positions of inferred type t (BOTTOM or a None-only type) with the annotation type ann.

    Types decided by inference are not changed by annotations (Python does not check annotations at runtime, so annotations may be wrong).
    """
    if ann is None or t == ann:
        return t
    if t == BOTTOM:
        return ann
    if t == NONE:
        return opt_of(ann) if isinstance(ann, (TOpt, TClass)) else t
    if isinstance(t, TOpt):
        return TOpt(fill_holes(t.inner, unopt(ann)))
    if (
        isinstance(t, ELEM_TYPES)
        and isinstance(ann, type(t))
        and getattr(t, "kind", None) == getattr(ann, "kind", None)
    ):
        return replace(
            t, elem=fill_holes(t.elem, ann.elem)
        )  # TQueue only when the kind matches
    if isinstance(t, TDict) and isinstance(ann, TDict):
        return TDict(
            fill_holes(t.key, ann.key), fill_holes(t.val, ann.val), t.kind
        )
    if (
        isinstance(t, TTuple)
        and isinstance(ann, TTuple)
        and len(t.elems) == len(ann.elems)
    ):
        return TTuple(
            tuple(fill_holes(x, y) for x, y in zip(t.elems, ann.elems))
        )
    if isinstance(t, TUnion):
        arms = []
        targets = union_arms(ann)
        for arm in t.arms:
            match = match_union_arm(arm, targets)
            arms.append(arm if match is None else match[1])
        if tuple(arms) == t.arms:
            return t
        return union_of(*arms)
    return t


def match_union_arm(t: Type, arms: tuple[Type, ...]) -> tuple[int, Type] | None:
    """Find the arm of a union that type t corresponds to.

    An exact arm is preferred. If there is no exact arm, the unique arm that can be
    obtained by filling t's undecided positions is chosen. Returns None when no arm
    matches or when the choice is ambiguous (more than one arm fits).
    """
    for i, arm in enumerate(arms):
        if t == arm:
            return i, arm
    matches: list[tuple[int, Type]] = []
    for i, arm in enumerate(arms):
        if not is_complete(arm):
            continue
        filled = fill_holes(t, arm)
        if filled != t and filled == arm:
            matches.append((i, arm))
    return matches[0] if len(matches) == 1 else None


def value_type(t: Type) -> Type:
    """The type when the value itself is used (arithmetic, indexing, method calls, ...).

    Optional becomes its inner type. A None-only type may widen to a value type during composition, so it is treated as undecided
    (if it remains None, using the value would raise TypeError at runtime, which is not supported yet).
    """
    t = unopt(t)
    return BOTTOM if t == NONE else t


def join(
    a: Type,
    b: Type,
    on_lossy=None,
    scalars: bool = True,
    elem_union: bool = False,
    union: bool = False,
) -> Type:
    """Combine two types into one (see _join). If union is true, use a union when they cannot be combined (any of several value types)."""
    if not union:
        return _join(a, b, on_lossy, scalars, elem_union)
    try:
        return _join(a, b, on_lossy, scalars, elem_union)
    except JoinError:
        return union_merge(a, b)


MAX_TYPE_DEPTH = 24


def type_depth(t: Type, limit: int = MAX_TYPE_DEPTH) -> int:
    """Nesting depth of a type (list[list[int]] is 3). Values beyond limit are not counted, and a value greater than limit is returned."""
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


def join_elem(
    a: Type,
    b: Type,
    on_lossy=None,
    elem_union: bool = False,
    hashed: bool = False,
) -> Type:
    """Combine container element types.

    int and float are not unified to float but kept as a union
    (each element keeps whether the value is int or float: 0 in `[inf, 0]` is printed as int).
    A union is used only when elem_union is true; otherwise JoinError is raised and the caller retries with elem_union.
    Set elements and dict keys (hashed) unify to float because `1 == 1.0` makes them the same element (no union).
    """
    if {a, b} == {INT, FLOAT} and not hashed:
        if not elem_union:
            raise JoinError(a, b)
        return union_of(INT, FLOAT)
    return join(a, b, on_lossy, elem_union, elem_union)


def _join(
    a: Type,
    b: Type,
    on_lossy=None,
    scalars: bool = True,
    elem_union: bool = False,
) -> Type:
    """Combine two types into one, or raise JoinError.

    int and float combine to float; on_lossy is called because an int value printed as float may differ from Python.
    If scalars is true, mismatched int, float, bool, and str are combined into a union (scalar arms).
    Container element types use elem_union (default false: a list[int] value cannot be passed by reference to a list[union] variable).
    With elem_union, mismatched element types are also combined into a union (`list[int]` and `list[str]` become `list[union[int | str]]`).
    When updating a variable type fails, Infer.widen retries with this option.
    If union is true, two incompatible types become a union (any of several value types; not widened into elements).
    """
    if a == b:
        return a
    if a == BOTTOM:
        return b
    if b == BOTTOM:
        return a
    if (
        a == NONE
    ):  # with None: a class value may also be None (an empty reference); otherwise it becomes Optional
        return opt_of(b)
    if b == NONE:
        return opt_of(a)
    if isinstance(a, TOpt) or isinstance(b, TOpt):
        return opt_of(_join(unopt(a), unopt(b), on_lossy, scalars, elem_union))
    if (
        isinstance(a, TUnion) or isinstance(b, TUnion)
    ):  # union: an arm keeps the union; otherwise add arms only when union is true
        u = union_merge(a, b)
        if u == a or u == b:
            return u
        if (
            scalars
            and scalar_arms(a) is not None
            and scalar_arms(b) is not None
        ):
            return u  # add a scalar to a scalar-only union
        raise JoinError(a, b)
    if (
        isinstance(a, TArray) or isinstance(b, TArray)
    ):  # arrays combine only with arrays of the same typecode (a distinct type from list)
        if isinstance(a, TArray) and isinstance(b, TArray) and a.code == b.code:
            return TArray(
                join(a.elem, b.elem, on_lossy, False), a.code
            )  # array element type is fixed by the typecode
        raise JoinError(a, b)
    if isinstance(a, TQueue) or isinstance(
        b, TQueue
    ):  # only queues of the same kind combine
        if isinstance(a, TQueue) and isinstance(b, TQueue) and a.kind == b.kind:
            return TQueue(
                join_elem(a.elem, b.elem, on_lossy, elem_union), a.kind
            )
        raise JoinError(a, b)
    if type(a) is type(b) and isinstance(
        a, ELEM_TYPES
    ):  # list, set, deque, tuple[T, ...], iterator
        assert isinstance(b, ELEM_TYPES)
        if elem_union and not isinstance(a, (TQueue, TIter)):
            try:
                return replace(
                    a,
                    elem=join_elem(
                        a.elem, b.elem, on_lossy, True, isinstance(a, TSet)
                    ),
                )
            except JoinError:
                ea, eb = unopt(a.elem), unopt(b.elem)
                if (
                    all(
                        isinstance(
                            x,
                            (
                                TList,
                                TTuple,
                                TVTuple,
                                TDict,
                                TSet,
                                TDeque,
                                TClass,
                                TUnion,
                            ),
                        )
                        or x in (*SCALAR_TYPES, BYTES)
                        for x in (ea, eb)
                    )
                    and a.elem != BOTTOM
                    and b.elem != BOTTOM
                ):
                    return replace(
                        a, elem=union_merge(a.elem, b.elem)
                    )  # mismatched element types (e.g. list[int] and int): union the elements
                raise
        return replace(
            a,
            elem=join_elem(
                a.elem, b.elem, on_lossy, elem_union, isinstance(a, TSet)
            ),
        )
    if isinstance(a, TDict) and isinstance(b, TDict):
        if a.kind and b.kind and a.kind != b.kind:
            raise JoinError(a, b)
        # When only one side has a kind (combining with a plain dict created by type completion), use the known kind
        return TDict(
            join_elem(a.key, b.key, on_lossy, elem_union, True),
            join_elem(a.val, b.val, on_lossy, elem_union),
            a.kind or b.kind,
        )
    if (
        isinstance(a, TTuple)
        and isinstance(b, TTuple)
        and len(a.elems) == len(b.elems)
    ):
        return TTuple(
            tuple(
                join(x, y, on_lossy, scalars, elem_union)
                for x, y in zip(a.elems, b.elems)
            )
        )
    if (
        elem_union
        and isinstance(a, (TTuple, TVTuple))
        and isinstance(b, (TTuple, TVTuple))
    ):
        # Tuples of different lengths combine into a runtime-length tuple with a uniform element type (tuple[T, ...])
        elem: Type = BOTTOM
        for x in (
            *(a.elems if isinstance(a, TTuple) else (a.elem,)),
            *(b.elems if isinstance(b, TTuple) else (b.elem,)),
        ):
            elem = join(elem, x, on_lossy, True, True)
        return TVTuple(elem)
    if isinstance(a, TFunc) and isinstance(b, TFunc):
        if a.params is None or b.params is None:
            params = a.params if b.params is None else b.params
        elif len(a.params) == len(b.params):
            params = tuple(
                join(x, y, on_lossy, False) for x, y in zip(a.params, b.params)
            )
        else:
            raise JoinError(a, b)
        return TFunc(
            a.refs | b.refs, params, join(a.ret, b.ret, on_lossy, False)
        )
    if {a, b} == {INT, FLOAT}:
        if on_lossy is not None:
            on_lossy()
        return FLOAT
    if {a, b} <= {INT, BOOL, FRACTION} and FRACTION in (a, b):
        return FRACTION  # a variable mixing int and Fraction becomes Fraction (int values are treated as Fraction)
    if isinstance(a, TClass) and isinstance(
        b, TClass
    ):  # related classes combine into their nearest common base class
        c = common_base(a.name, b.name)
        if c is not None:
            return TClass(c, a.nullable or b.nullable)
    if scalars and a in SCALAR_TYPES and b in SCALAR_TYPES:
        return union_of(a, b)
    raise JoinError(a, b)


def ctype(t: Type) -> str:
    """The C++ type name for a type."""
    if isinstance(t, TOpaque):
        return t.cpp
    if t == INT:
        return "rt::Int"
    if t == FLOAT:
        return "double"
    if t == COMPLEX:
        return "rt::Complex"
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
    if isinstance(t, TRange):
        return "rt::Range"
    if isinstance(t, TRangeFunc):
        return "rt::RangeFunc"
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
    raise ValueError(f"type cannot be converted to C++: {t}")


def eq_family(t: Type) -> str | None:
    """The family name for types that compare equal with == only within the same family; None if undecidable.

    Numbers (int, float, bool) may equal each other. list and tuple, or str and bytes, are different families and == is always False.
    """
    if t in (INT, FLOAT, BOOL, COMPLEX):
        return "number"
    if t == NONE:
        return "none"
    if t == STR:
        return "str"
    if isinstance(t, TRange):
        return "range"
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


SCALAR_UNION = (
    scalar_union()
)  # bool | float | int | str (rt::ScalarUnion in C++)
EXC_ARG = TOpt(
    SCALAR_UNION
)  # e.args[i] of an exception: None, a number, or str (rt::ExcArg in C++)
