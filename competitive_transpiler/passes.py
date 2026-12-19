"""The list of AST rewrite passes and their execution order (`compile_source` runs them before type inference).

Each pass rewrites and returns the AST. The table below records each pass's preconditions (what holds before it)
and result (what holds after it). Ordering constraints are listed in `after` (passes that must run earlier), and
`check_order` verifies at import time that the table order is consistent. Information passed outside the AST
between passes goes in `PassFacts` (it is not attached to AST nodes as Python attributes). Markers passed by name
to later type inference are listed in `names.MARKERS` together with the creating pass and readers.

New names are created with `NameGen.fresh` (`names.py`). Name definition and reference checks use `scopes.py`.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass

from .bound_methods import rewrite_bound_methods, rewrite_partials
from .collections_abc import lower_collections_abc_annotations
from .conditional_classes import resolve_conditional_classes
from .dataclass_support import desugar_dataclasses
from .decctx import rewrite_decimal_context
from .decorator_desugar import desugar_decorators
from .defaults import hoist_defaults
from .generic_container_calls import lower_generic_container_calls
from .genexpr_lower import lower_generator_expressions
from .imports import (
    eliminate_builtin_aliases,
    hoist_aliases,
    hoist_imports,
    lower_static_import_calls,
)
from .iowrap import rewrite_io
from .itemgetter import lower_attrgetter, lower_itemgetter
from .lambda_def import rewrite_lambda_assignments
from .local_class_closure import lift_local_class_closures
from .match_desugar import desugar_match
from .memo import memoize_decorators
from .method_alias import alias_class_methods
from .minmax_star import lower_star_minmax
from .modhoist import hoist_local_classes, hoist_module_defs
from .namedtuple_support import desugar_namedtuples
from .names import NameGen
from .nested_classes import hoist_nested_classes
from .optional import narrow_none_checks
from .passes_facts import PassFacts
from .redefined import rewrite_redefined_functions
from .stdlib import BUILTINS
from .stmt_sugar import sugar
from .tryimport import rename_handler_vars, resolve_try_imports
from .typechecks import rewrite_type_checks
from .typing_cast import rewrite_typing_cast, rewrite_typing_isinstance
from .unused_imports import drop_unused_imports
from .unused_lambdas import drop_unused_lambdas
from .with_open import rewrite_with_open


@dataclass(frozen=True)
class Pass:
    name: str
    run: Callable[[ast.Module, NameGen, PassFacts], ast.Module]
    requires: str  # precondition
    ensures: str  # result
    after: tuple[str, ...] = ()


PASSES: list[Pass] = [
    Pass(
        "lower_collections_abc_annotations",
        lambda t, g, f: lower_collections_abc_annotations(t),
        "Only imported names used exclusively in annotations are lowered.",
        "Type-only collections.abc imports use the existing annotation support.",
    ),
    Pass(
        "resolve_conditional_classes",
        lambda t, g, f: resolve_conditional_classes(t),
        "Only module-level conditions with statically known boolean values are resolved.",
        "Class definitions in resolved branches remain at their execution position.",
    ),
    Pass(
        "lower_generic_container_calls",
        lambda t, g, f: lower_generic_container_calls(t, f),
        "none",
        "Calls to built-in containers with type arguments become ordinary calls",
    ),
    Pass(
        "sugar",
        lambda t, g, f: sugar(t),
        "none",
        "Statement-level conditional expressions become if statements; `list()` and `dict()` become `[]` and `{}`; `set([])` becomes `set()`; `zip(*x)` becomes `__zip_star(x)`; `enumerate(x, start=k)` becomes `enumerate(x, k)`; and `__debug__` is True",
    ),
    Pass(
        "rewrite_typing_cast",
        lambda t, g, f: rewrite_typing_cast(t),
        "none",
        "`cast(type, value)` (`from typing import cast`, `typing.cast`) becomes the value, and an unused `cast` import is removed",
    ),
    Pass(
        "rewrite_typing_isinstance",
        lambda t, g, f: rewrite_typing_isinstance(t),
        "none",
        "`List`, `Tuple`, `Dict`, and `Set` (typing aliases) in the second argument of `isinstance` become `list`, `tuple`, `dict`, and `set`",
    ),
    Pass(
        "lower_itemgetter",
        lambda t, g, f: lower_itemgetter(t, g),
        "none",
        "`operator.itemgetter(...)` becomes a lambda that returns the indexed item",
    ),
    Pass(
        "lower_attrgetter",
        lambda t, g, f: lower_attrgetter(t, g),
        "none",
        "`operator.attrgetter(...)` becomes a lambda that returns the attribute value(s)",
    ),
    Pass(
        "lower_star_minmax",
        lambda t, g, f: lower_star_minmax(t),
        "none",
        "Starred arguments to `max`/`min` become a single list of values",
    ),
    Pass(
        "alias_class_methods",
        lambda t, g, f: alias_class_methods(t),
        "none",
        "`alias = method_name` in a class body (a previously defined method) becomes a copy of that method (a def under the alias)",
    ),
    Pass(
        "drop_unused_lambdas",
        lambda t, g, f: drop_unused_lambdas(t),
        "none",
        "Assignments `name = lambda ...` (without defaults, outside class bodies) that are never read are removed",
    ),
    Pass(
        "rewrite_lambda_assignments",
        lambda t, g, f: rewrite_lambda_assignments(t),
        "none. Assignments in class bodies are not targeted",
        "Lambda assignments (`name = lambda ...`) with varargs, defaults, or keyword-only parameters become defs",
        after=("drop_unused_lambdas",),
    ),
    Pass(
        "rewrite_redefined_functions",
        lambda t, g, f: rewrite_redefined_functions(t, g),
        "none. Only undecorated defs at module level and name = lambda assignments are handled",
        "Definitions of a same-named function that are overwritten before being read are removed; if two or more remain, they become `f_v1`, `f_v2`, ... and an assignment `f = f_v1`",
    ),
    Pass(
        "desugar_match",
        lambda t, g, f: desugar_match(t, g),
        "none",
        "`match` statements become a chain of `if`/`elif` (the subject is evaluated once; unsupported patterns are a compile error)",
    ),
    Pass(
        "rewrite_type_checks",
        lambda t, g, f: rewrite_type_checks(t),
        "none",
        "Comparisons such as `type(x) is T` and `type(x) == T` become `__type_is(x, T)` (and its `not`)",
    ),
    Pass(
        "lower_static_import_calls",
        lambda t, g, f: lower_static_import_calls(t, g),
        "The built-in __import__ name is not rebound.",
        "Literal calls importing supported modules use ordinary module aliases.",
    ),
    Pass(
        "rewrite_io",
        lambda t, g, f: rewrite_io(t),
        "none",
        "Conditional self-assignments to sys.stdin are simplified, and unused io imports are removed.",
    ),
    Pass(
        "rewrite_with_open",
        lambda t, g, f: rewrite_with_open(t, g),
        "none",
        "`with` statements whose items are all `open(...)` become `f = open(...)` plus `try`/`finally` (`f.close()`)",
    ),
    Pass(
        "rewrite_decimal_context",
        lambda t, g, f: rewrite_decimal_context(t),
        "none",
        "`getcontext().prec = n` becomes `__dec_set_prec(n)`, `getcontext().rounding = r` becomes `__dec_set_rounding(r)`, and an unused getcontext import is removed",
    ),
    Pass(
        "rewrite_bound_methods",
        lambda t, g, f: rewrite_bound_methods(t, g),
        "none. Only a variable assigned once and used solely for calls",
        "`f(...)` for `f = expr.method` becomes a method call",
    ),
    Pass(
        "rewrite_partials",
        lambda t, g, f: rewrite_partials(t, g),
        "none. Only a variable assigned once and used solely for calls",
        "`p(...)` for `p = partial(f, ...)` becomes `f(fixed arguments..., ...)`, and an unused partial import is removed",
    ),
    Pass(
        "resolve_try_imports",
        lambda t, g, f: resolve_try_imports(t),
        "none",
        "`try: import X ... except ImportError` keeps only the branch that CPython can import",
    ),
    Pass(
        "rename_handler_vars",
        lambda t, g, f: rename_handler_vars(t, g),
        "none",
        "The variable in `except ... as e` has a distinct name for each except clause",
    ),
    Pass(
        "hoist_imports",
        lambda t, g, f: hoist_imports(t),
        "none. Imports inside functions or if statements are hoisted only when the same name is not bound elsewhere",
        "Imports that can be hoisted are at the top of the module",
        after=("resolve_try_imports",),
    ),
    Pass(
        "hoist_aliases",
        lambda t, g, f: hoist_aliases(t),
        "Imports are at the top of the module (after hoist_imports)",
        "Aliases of standard-library functions such as `input = sys.stdin.readline` inside functions are hoisted to the top of the module",
        after=("hoist_imports",),
    ),
    Pass(
        "eliminate_builtin_aliases",
        lambda t, g, f: eliminate_builtin_aliases(t, BUILTINS),
        "none",
        "Aliases of built-in functions such as `trange = range` at module level are replaced with the built-in name",
    ),
    Pass(
        "drop_unused_imports",
        lambda t, g, f: drop_unused_imports(t),
        "after hoist_imports (only imports that cannot be hoisted remain inside functions or if statements)",
        "Unsupported standard-library imports whose bound names are unused have been removed",
        after=("hoist_imports",),
    ),
    Pass(
        "hoist_nested_classes",
        lambda t, g, f: hoist_nested_classes(t),
        "none. Decorated classes are not moved (decorators are still visible before desugar_dataclasses)",
        "Nested classes that meet the conditions move to module level (just before the outer class), and references to `Outer.Inner` become `Inner`",
    ),
    Pass(
        "desugar_dataclasses",
        lambda t, g, f: desugar_dataclasses(t),
        "Imports are at the top of the module (`dataclasses` imports are looked up only at module level)",
        "Classes decorated with `@dataclass` become ordinary classes with generated methods",
        after=("hoist_imports",),
    ),
    Pass(
        "hoist_module_defs",
        lambda t, g, f: hoist_module_defs(t),
        "none",
        "Defs inside module-level if/for/while statements (undecorated, without defaults, with one name) move just before that statement",
    ),
    Pass(
        "hoist_local_classes",
        lambda t, g, f: hoist_local_classes(t, g),
        "none",
        "Classes inside functions that meet the conditions move to module level, and captured variables become globals",
    ),
    Pass(
        "lift_local_class_closures",
        lambda t, g, f: lift_local_class_closures(t, g),
        "after hoist_local_classes",
        "Variables referenced by a qualifying local class are stored on the instance",
        after=("hoist_local_classes",),
    ),
    Pass(
        "desugar_namedtuples",
        lambda t, g, f: desugar_namedtuples(t, f),
        "Imports are at the top of the module (`typing` and `collections` imports are looked up only at module level). NamedTuple classes inside functions have already been moved to module level by hoist_local_classes",
        "`NamedTuple` and `namedtuple` become ordinary classes with generated methods (the field order is in `facts.nt_fields`)",
        after=("hoist_imports", "hoist_local_classes"),
    ),
    Pass(
        "memoize_decorators",
        lambda t, g, f: memoize_decorators(t, g),
        "Only module-level defs are targeted, so defs inside if statements have already been hoisted (after hoist_module_defs)",
        "Functions decorated with `@lru_cache` or `@cache` become a memoizing wrapper and the original function (raw)",
        after=("hoist_module_defs",),
    ),
    Pass(
        "desugar_decorators",
        lambda t, g, f: desugar_decorators(t, g),
        "after memoize_decorators has rewritten @lru_cache/@cache (methods and classes keep their decorators)",
        "Remaining function decorators become assignments (`f = deco(f)`), keeping the original function under a fresh name",
        after=("memoize_decorators",),
    ),
    Pass(
        "hoist_defaults",
        lambda t, g, f: hoist_defaults(t, g),
        "after memoize_decorators has split functions with defaults into raw and wrapper (each with its own defaults)",
        "Non-constant defaults become `__default_...` assignments just before the def, and the defaults refer to those variables",
        after=("memoize_decorators", "desugar_decorators"),
    ),
    Pass(
        "lower_generator_expressions",
        lambda t, g, f: lower_generator_expressions(t, g),
        "none. Generator expressions in comprehensions, lambdas, and class bodies are not handled",
        "Generator expressions in assignments to names, return values, for iterables, zip/map/filter/enumerate/iter arguments, and user-defined function arguments become calls to generator functions (`__genexpr`)",
    ),
    Pass(
        "narrow_none_checks",
        lambda t, g, f: narrow_none_checks(t),
        "Function bodies are in their final form (after other passes have rewritten them)",
        "Uses of `x` after `if x is None: return` are expressed to type inference as a non-None value",
        after=("memoize_decorators", "hoist_defaults"),
    ),
]


def check_order() -> None:
    names = [p.name for p in PASSES]
    if len(set(names)) != len(names):
        raise RuntimeError("duplicate pass name")
    for i, p in enumerate(PASSES):
        for a in p.after:
            if a not in names[:i]:
                raise RuntimeError(f"pass {p.name} must come after {a}")


check_order()


def run_passes(tree: ast.Module) -> tuple[ast.Module, PassFacts]:
    gen = NameGen(
        tree
    )  # all names created by passes come from here (no collisions)
    facts = PassFacts()
    for p in PASSES:
        tree = p.run(tree, gen, facts)
    return tree, facts
