"""構文木の書き換えのパスの一覧と、実行の順序（`compile_source` が、型推論の前に、この順に実行する）。

各パスは、AST を書き換えて返す。パスの前提（そのパスの前に成り立っていること）と、結果（そのパスのあとに成り立つこと）を、下の表に書く。
順序の根拠は、`after`（このパスの前に実行されている必要があるパス）に書き、`check_order` が、表の順序と食い違わないことを、
読み込み時に確かめる。パスのあいだで、構文木の外へ渡す情報は、`PassFacts` に入れる（ノードに、Python の属性を付けない）。
構文木の中で、あとの型推論に、名前で伝える目印は、`names.MARKERS` に、作るパスと読む場所と一緒に書く。

新しい名前は、`NameGen.fresh` で作る（`names.py`）。名前の定義と参照の判定は、`scopes.py` の関数を使う。
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass

from .bound_methods import rewrite_bound_methods, rewrite_partials
from .collections_abc import lower_collections_abc_annotations
from .conditional_classes import resolve_conditional_classes
from .dataclass_support import desugar_dataclasses
from .defaults import hoist_defaults
from .genexpr_lower import lower_generator_expressions
from .generic_container_calls import lower_generic_container_calls
from .imports import eliminate_builtin_aliases, hoist_aliases, hoist_imports, lower_static_import_calls
from .decctx import rewrite_decimal_context
from .iowrap import rewrite_io
from .itemgetter import lower_itemgetter
from .lambda_def import rewrite_lambda_assignments
from .match_desugar import desugar_match
from .minmax_star import lower_star_minmax
from .method_alias import alias_class_methods
from .redefined import rewrite_redefined_functions
from .typechecks import rewrite_type_checks
from .with_open import rewrite_with_open
from .typing_cast import rewrite_typing_cast, rewrite_typing_isinstance
from .unused_imports import drop_unused_imports
from .unused_lambdas import drop_unused_lambdas
from .memo import memoize_decorators
from .modhoist import hoist_local_classes, hoist_module_defs
from .local_class_closure import lift_local_class_closures
from .names import NameGen
from .nested_classes import hoist_nested_classes
from .namedtuple_support import desugar_namedtuples
from .optional import narrow_none_checks
from .passes_facts import PassFacts
from .stdlib import BUILTINS
from .stmt_sugar import sugar
from .tryimport import rename_handler_vars, resolve_try_imports


@dataclass(frozen=True)
class Pass:
    name: str
    run: Callable[[ast.Module, NameGen, PassFacts], ast.Module]
    requires: str  # 前提
    ensures: str  # 結果
    after: tuple[str, ...] = ()


PASSES: list[Pass] = [
    Pass("lower_collections_abc_annotations", lambda t, g, f: lower_collections_abc_annotations(t),
         "Only imported names used exclusively in annotations are lowered.",
         "Type-only collections.abc imports use the existing annotation support."),
    Pass("resolve_conditional_classes", lambda t, g, f: resolve_conditional_classes(t),
         "Only module-level conditions with statically known boolean values are resolved.",
         "Class definitions in resolved branches remain at their execution position."),
    Pass("lower_generic_container_calls", lambda t, g, f: lower_generic_container_calls(t, f),
         "なし", "組み込みコンテナの型引数付き呼び出しを通常の呼び出しにする"),
    Pass("sugar", lambda t, g, f: sugar(t),
         "なし",
         "文の条件式は if 文に、`list()` と `dict()` は `[]` と `{}` に、`set([])` は `set()` に、`zip(*x)` は `__zip_star(x)` に、`enumerate(x, start=k)` は `enumerate(x, k)` に、`__debug__` は True になっている"),
    Pass("rewrite_typing_cast", lambda t, g, f: rewrite_typing_cast(t),
         "なし",
         "`cast(型, 値)`（`from typing import cast`、`typing.cast`）は、値になり、使われなくなった `cast` の import は、取り除かれている"),
    Pass("rewrite_typing_isinstance", lambda t, g, f: rewrite_typing_isinstance(t),
         "なし",
         "`isinstance` の第 2 引数の `List`、`Tuple`、`Dict`、`Set`（typing の別名）は、`list`、`tuple`、`dict`、`set` になっている"),
    Pass("lower_itemgetter", lambda t, g, f: lower_itemgetter(t, g),
         "なし",
         "`operator.itemgetter(...)` は、添字を返す lambda になっている"),
    Pass("lower_star_minmax", lambda t, g, f: lower_star_minmax(t),
         "なし",
         "`max` / `min` の星付き引数は、値を並べた list 1 個の形になっている"),
    Pass("alias_class_methods", lambda t, g, f: alias_class_methods(t),
         "なし",
         "class 本体の `別名 = メソッド名`（前に定義されたメソッド）は、そのメソッドの複製（別名の def）になっている"),
    Pass("drop_unused_lambdas", lambda t, g, f: drop_unused_lambdas(t),
         "なし",
         "どこからも読まれない `名前 = lambda ...`（既定値なし。クラス本体は除く）の代入は、取り除かれている"),
    Pass("rewrite_lambda_assignments", lambda t, g, f: rewrite_lambda_assignments(t),
         "なし。クラス本体の中の代入は対象にしない",
         "可変長引数、既定値、キーワード専用引数を持つ lambda の代入（`名前 = lambda ...`）は、def になっている",
         after=("drop_unused_lambdas",)),
    Pass("rewrite_redefined_functions", lambda t, g, f: rewrite_redefined_functions(t, g),
         "なし。モジュール直下の、デコレータのない def と、名前 = lambda だけを扱う",
         "同じ名前の関数の、一度も読まれずに上書きされる定義は取り除かれ、残った定義が 2 つ以上なら、`f_v1`、`f_v2` の関数と、`f = f_v1` の代入になっている"),
    Pass("desugar_match", lambda t, g, f: desugar_match(t, g),
         "なし",
         "`match` 文は、`if`、`elif` の連なりになっている（式は 1 回だけ評価する。対応しないパターンは変換エラー）"),
    Pass("rewrite_type_checks", lambda t, g, f: rewrite_type_checks(t),
         "なし",
         "`type(x) is T`、`type(x) == T` などの比較は、`__type_is(x, T)`（と、その `not`）になっている"),
    Pass("lower_static_import_calls", lambda t, g, f: lower_static_import_calls(t, g),
         "The built-in __import__ name is not rebound.",
         "Literal calls importing supported modules use ordinary module aliases."),
    Pass("rewrite_io", lambda t, g, f: rewrite_io(t),
         "なし",
         "Conditional self-assignments to sys.stdin are simplified, and unused io imports are removed."),
    Pass("rewrite_with_open", lambda t, g, f: rewrite_with_open(t, g),
         "なし",
         "すべての項目が `open(...)` の `with` 文は、`f = open(...)` と、`try`/`finally`（`f.close()`）になっている"),
    Pass("rewrite_decimal_context", lambda t, g, f: rewrite_decimal_context(t),
         "なし",
         "`getcontext().prec = n` は `__dec_set_prec(n)` に、`getcontext().rounding = r` は `__dec_set_rounding(r)` に、使われなくなった getcontext の import は、取り除かれている"),
    Pass("rewrite_bound_methods", lambda t, g, f: rewrite_bound_methods(t, g),
         "なし。変数が 1 回だけ代入され、呼び出しにだけ使われる形だけを扱う",
         "`f = 式.メソッド` の `f(...)` は、メソッドの呼び出しになっている"),
    Pass("rewrite_partials", lambda t, g, f: rewrite_partials(t, g),
         "なし。変数が 1 回だけ代入され、呼び出しにだけ使われる形だけを扱う",
         "`p = partial(f, ...)` の `p(...)` は、`f(固定した引数..., ...)` になり、使われない partial の import は、取り除かれている"),
    Pass("resolve_try_imports", lambda t, g, f: resolve_try_imports(t),
         "なし",
         "`try: import X ... except ImportError` は、CPython で、インポートできる側だけが残っている"),
    Pass("rename_handler_vars", lambda t, g, f: rename_handler_vars(t, g),
         "なし",
         "`except ... as e` の変数は、except ごとに、別の名前になっている"),
    Pass("hoist_imports", lambda t, g, f: hoist_imports(t),
         "なし。関数の中、if の中の import は、同じ名前を、ほかの場所で束縛していないものだけを移す",
         "移せる import は、モジュールの先頭にある",
         after=("resolve_try_imports",)),
    Pass("hoist_aliases", lambda t, g, f: hoist_aliases(t),
         "import は、モジュールの先頭にある（hoist_imports のあと）",
         "関数の中の `input = sys.stdin.readline` のような、標準ライブラリの別名は、モジュールの先頭へ移っている",
         after=("hoist_imports",)),
    Pass("eliminate_builtin_aliases", lambda t, g, f: eliminate_builtin_aliases(t, BUILTINS),
         "なし",
         "モジュール直下の `trange = range` のような、組み込み関数の別名は、組み込み関数の名前に置き換わっている"),
    Pass("drop_unused_imports", lambda t, g, f: drop_unused_imports(t),
         "hoist_imports のあと（移せない import だけが、関数や if の中に残る）",
         "対応していない標準ライブラリの import のうち、束縛される名前が使われないものは、取り除かれている",
         after=("hoist_imports",)),
    Pass("hoist_nested_classes", lambda t, g, f: hoist_nested_classes(t),
         "なし。デコレータのあるクラスは移さない（desugar_dataclasses の前に、デコレータが見える）",
         "条件を満たす、クラスの中のクラスは、モジュール直下（外側のクラスの直前）へ移り、`Outer.Inner` の参照は `Inner` になっている",
         ),
    Pass("desugar_dataclasses", lambda t, g, f: desugar_dataclasses(t),
         "import は、モジュールの先頭にある（`dataclasses` の import を、モジュール直下だけで探す）",
         "`@dataclass` のクラスは、生成したメソッドを持つ、普通のクラスになっている",
         after=("hoist_imports",)),
    Pass("hoist_module_defs", lambda t, g, f: hoist_module_defs(t),
         "なし",
         "モジュール直下の if、for、while の中の def（デコレータ、既定値なし、名前が 1 つだけ）は、その文の直前へ移っている"),
    Pass("hoist_local_classes", lambda t, g, f: hoist_local_classes(t, g),
         "なし",
         "条件を満たす関数の中の class は、モジュール直下へ移り、参照される変数は、global の変数になっている"),
    Pass("lift_local_class_closures", lambda t, g, f: lift_local_class_closures(t, g),
         "hoist_local_classes のあと",
         "条件を満たす関数内クラスの参照する変数はインスタンスに保持される",
         after=("hoist_local_classes",)),
    Pass("desugar_namedtuples", lambda t, g, f: desugar_namedtuples(t, f),
         "import は、モジュールの先頭にある（`typing` と `collections` の import を、モジュール直下だけで探す）。関数の中の NamedTuple のクラスは、hoist_local_classes が、モジュール直下へ移したあと",
         "`NamedTuple`、`namedtuple` は、生成したメソッドを持つ、普通のクラスになっている（フィールドの並びは `facts.nt_fields`）",
         after=("hoist_imports", "hoist_local_classes")),
    Pass("memoize_decorators", lambda t, g, f: memoize_decorators(t, g),
         "モジュール直下の def だけを対象にするので、if の中の def が、直下へ移っている（hoist_module_defs のあと）",
         "`@lru_cache`、`@cache` の関数は、辞書で記憶するラッパーと、元の関数（raw）の 2 つになっている",
         after=("hoist_module_defs",)),
    Pass("hoist_defaults", lambda t, g, f: hoist_defaults(t, g),
         "memoize_decorators が、既定値を持つ関数を、raw とラッパーに分けたあと（それぞれの既定値を、別々に出す）",
         "定数でない既定値は、def の直前の `__default_...` の代入になり、既定値は、その変数の参照になっている",
         after=("memoize_decorators",)),
    Pass("lower_generator_expressions", lambda t, g, f: lower_generator_expressions(t, g),
         "なし。内包表記、lambda、クラス本体の中のジェネレータ式は扱わない",
         "名前への代入、return、for の反復対象、zip、map、filter、enumerate、iter、ユーザー定義の関数の引数にあるジェネレータ式は、ジェネレータ関数（`__genexpr`）の呼び出しになっている"),
    Pass("narrow_none_checks", lambda t, g, f: narrow_none_checks(t),
         "関数の本体が、最終の形になっている（ほかのパスが、本体を書き換えたあと）",
         "`if x is None: return` のあとの `x` の使い方は、None でない値として、型推論に伝わる形になっている",
         after=("memoize_decorators", "hoist_defaults")),
]


def check_order() -> None:
    names = [p.name for p in PASSES]
    if len(set(names)) != len(names):
        raise RuntimeError("パスの名前が重複しています")
    for i, p in enumerate(PASSES):
        for a in p.after:
            if a not in names[:i]:
                raise RuntimeError(f"パス {p.name} は、{a} のあとでなければいけません")


check_order()


def run_passes(tree: ast.Module) -> tuple[ast.Module, PassFacts]:
    gen = NameGen(tree)  # パスが作る名前は、すべてここから（衝突しない）
    facts = PassFacts()
    for p in PASSES:
        tree = p.run(tree, gen, facts)
    return tree, facts
