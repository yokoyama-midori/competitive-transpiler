"""Move `def` statements inside module-level `if` / `for` / `while` etc. to just before that statement (an AST rewrite).

    for a, b in pairs:                    def func(p):
        def func(p):               →          return p * n
            return p * n                  for a, b in pairs:
        ...                                   ...

At module level, variables referenced by a `def` body are all globals, so repeating the definition still yields the
same function. Only defs satisfying the following conditions are moved (others are left as-is and still produce a
compile error):
  - The same name is not defined or assigned elsewhere in the module (different bodies on both sides of an `if`
    cannot be moved).
  - There are no decorators and no defaults (defaults depend on the value at def execution time).
"""

from __future__ import annotations

import ast
from collections import Counter

from .names import NameGen
from .scopes import COMPOUND, class_definition_loads, module_binding_counts
from .scopes import global_names as declared_global_names



def has_defaults(f: ast.FunctionDef) -> bool:
    a = f.args
    return bool(a.defaults) or any(d is not None for d in a.kw_defaults)


def hoist_module_defs(tree: ast.Module) -> ast.Module:
    if not any(isinstance(s, COMPOUND) for s in tree.body):
        return tree
    count = module_binding_counts(tree)

    def extract(body: list[ast.stmt], out: list[ast.stmt]) -> list[ast.stmt]:
        """Collect movable defs from body into out and return the rest."""
        rest: list[ast.stmt] = []
        for s in body:
            if (isinstance(s, ast.FunctionDef) and not s.decorator_list and not has_defaults(s)
                    and count[s.name] == 1):
                out.append(s)
                continue
            if isinstance(s, COMPOUND):
                for field in ("body", "orelse", "finalbody"):
                    sub = getattr(s, field, None)
                    if isinstance(sub, list):
                        kept = extract(sub, out)
                        setattr(s, field, kept or ([ast.Pass()] if field == "body" else []))
                if isinstance(s, ast.Try):
                    for h in s.handlers:
                        h.body = extract(h.body, out) or [ast.Pass()]
            rest.append(s)
        return rest

    new_body: list[ast.stmt] = []
    for s in tree.body:
        if isinstance(s, COMPOUND):
            moved: list[ast.stmt] = []
            extract([s], moved)  # keep s itself (only its contents are rewritten)
            new_body += moved
        new_body.append(s)
    tree.body = new_body
    ast.fix_missing_locations(tree)
    return tree


# ---------------------------------------------------------------------------------------------------------------------
# Move classes inside functions to just before the function (module level)

def descendants(table: "symtable.SymbolTable"):  # type: ignore[name-defined]
    for c in table.get_children():
        yield c
        yield from descendants(c)


def hoist_local_classes(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    """Move classes inside functions to module level.

    A class that references variables of the enclosing function is moved only when all of the following hold
    (otherwise it is left as-is and still produces a compile error):
      - The function is defined at module level, is called at most once, and does not call itself (e.g. main).
      - Each referenced outer variable is that function's variable (a parameter or an assigned variable) and there
        is no module-level variable with the same name.
      - The variable is not read at class definition time (body or base classes).
    Referenced variables are made global by adding `global` at the start of the function (behavior is unchanged
    because the function runs at most once). Parameters are assigned to aliased globals, and references inside the
    class use the aliases.
    """
    funcs = [s for s in tree.body if isinstance(s, ast.FunctionDef) and not s.decorator_list]
    if not any(isinstance(st, ast.ClassDef) for f in funcs for st in f.body):
        return tree
    gen = gen or NameGen(tree)
    import symtable

    try:
        mod_table = symtable.symtable(ast.unparse(tree), "<module>", "exec")
    except SyntaxError:
        return tree
    module_bound = module_binding_counts(tree)
    load_count: Counter[str] = Counter(
        n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load))
    func_tables = {t.get_name(): t for t in mod_table.get_children() if t.get_type() == "function"}
    new_body: list[ast.stmt] = []
    for s in tree.body:
        if not (isinstance(s, ast.FunctionDef) and s in funcs and s.name in func_tables):
            new_body.append(s)
            continue
        ftable = func_tables[s.name]
        if load_count[s.name] > 1:  # called more than once, or calls itself
            new_body.append(s)
            continue
        params = {a.arg for a in s.args.args + s.args.kwonlyargs + s.args.posonlyargs}
        if s.args.vararg:
            params.add(s.args.vararg.arg)
        if s.args.kwarg:
            params.add(s.args.kwarg.arg)
        hoisted: list[ast.stmt] = []
        global_names: list[str] = []
        param_alias: dict[str, str] = {}
        prologue: list[ast.stmt] = []
        for st in list(s.body):
            if not isinstance(st, ast.ClassDef) or st.decorator_list:
                continue
            if module_bound[st.name] > 0:
                continue
            ctables = [t for t in ftable.get_children() if t.get_type() == "class" and t.get_name() == st.name]
            if len(ctables) != 1:
                continue
            all_tables = [ctables[0], *descendants(ctables[0])]
            # names that reference variables of the enclosing function
            captured: set[str] = set()
            nonlocal_used = False
            shadowed = False
            for t in all_tables:
                for sym in t.get_symbols():
                    name = sym.get_name()
                    if sym.is_nonlocal():
                        nonlocal_used = True
                    if sym.is_free():
                        captured.add(name)
            if nonlocal_used:
                continue
            ok = True
            for name in captured:
                try:
                    sym = ftable.lookup(name)
                except KeyError:  # a nested function references a method variable of the class, not an outer-function variable
                    continue
                if not (sym.is_local() or sym.is_parameter()) or module_bound[name] > 0 or name in declared_global_names(tree):
                    ok = False
                    break
                # names bound by def, class, or import inside the function cannot become globals
                if any(isinstance(x, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom))
                       and (getattr(x, "name", None) == name
                            or (isinstance(x, (ast.Import, ast.ImportFrom))
                                and name in {(a.asname or a.name).split(".")[0] for a in x.names}))
                       for x in ast.walk(s)):
                    ok = False
                    break
                # renaming is impossible when a method in the class has the same name as its own variable
                for t in all_tables:
                    if t is not ctables[0] or True:
                        try:
                            if t.lookup(name).is_local() and not t.lookup(name).is_free():
                                shadowed = True
                        except KeyError:
                            pass
            if not ok or shadowed:
                continue
            if class_definition_loads(st) & captured:
                continue
            # move
            s.body.remove(st)
            for name in sorted(captured):
                if name in params:
                    alias = param_alias.get(name) or gen.fresh(f"__cap_{s.name}_{name}")
                    param_alias[name] = alias
                    if alias not in global_names:
                        global_names.append(alias)
                        prologue.append(ast.Assign(targets=[ast.Name(id=alias, ctx=ast.Store())],
                                                   value=ast.Name(id=name, ctx=ast.Load())))
                elif name not in global_names:
                    global_names.append(name)
            if param_alias:
                for n in ast.walk(st):
                    if isinstance(n, ast.Name) and n.id in param_alias:
                        n.id = param_alias[n.id]
            hoisted.append(st)
        if hoisted:
            decl = [ast.Global(names=global_names)] if global_names else []
            doc = s.body[:1] if (s.body and isinstance(s.body[0], ast.Expr)
                                 and isinstance(s.body[0].value, ast.Constant)
                                 and isinstance(s.body[0].value.value, str)) else []
            s.body = doc + decl + prologue + s.body[len(doc):]
            new_body += hoisted
        new_body.append(s)
    tree.body = new_body
    ast.fix_missing_locations(tree)
    return tree
