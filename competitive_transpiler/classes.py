"""Type inference and code generation for classes (user-defined classes).

Design:
- Instances are held as std::shared_ptr<struct> (reference sharing like Python). The type is TClass.
- Attribute types are the join of all `self.x = ...` assignments in methods (like variables).
- Combining None with a class type yields a nullable class type; `x is None` tests whether the pointer is empty.
- Methods are emitted as free functions whose first parameter is self (`Node_m_push(self, x)`). Parameter and
  return types are decided by joining types across calls, as for ordinary functions.
- Special methods (__str__, __len__, __getitem__, __add__, __lt__, ...) are analyzed at operator and builtin
  use sites by the same mechanism.
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .inference_model import FuncInfo, Scope, Var
from .stdlib import MODULE_PATHS
from .types import (
    BOOL, BOTTOM, CLASS_BASE, EXC_ARG, FLOAT, INT, NONE, STR, TVTuple, scalar_arms, JoinError, TClass, TClassObj, TFunc, TList, TTuple, TUnion, Type, class_chain, is_complete, join,
)

BINOP_DUNDERS = {
    ast.Add: "__add__", ast.Sub: "__sub__", ast.Mult: "__mul__", ast.Div: "__truediv__",
    ast.FloorDiv: "__floordiv__", ast.Mod: "__mod__", ast.Pow: "__pow__", ast.BitAnd: "__and__",
    ast.BitOr: "__or__", ast.BitXor: "__xor__", ast.LShift: "__lshift__", ast.RShift: "__rshift__",
    ast.MatMult: "__matmul__",
}
UNARY_DUNDERS = {ast.USub: "__neg__", ast.UAdd: "__pos__", ast.Invert: "__invert__"}
COMPARE_DUNDERS = {
    ast.Eq: "__eq__", ast.NotEq: "__ne__", ast.Lt: "__lt__", ast.LtE: "__le__", ast.Gt: "__gt__", ast.GtE: "__ge__",
}
# Special methods with no arguments, analyzed when a class instance is created
ZERO_ARG_DUNDERS = ("__str__", "__repr__", "__len__", "__bool__", "__hash__", "__iter__", "__neg__", "__pos__",
                    "__invert__")
SYMBOLS = {
    ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
    ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>", ast.MatMult: "@",
    ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=",
}


def inert_class_value(expr: ast.expr) -> bool:
    if isinstance(expr, ast.Constant):
        return True
    if isinstance(expr, (ast.List, ast.Tuple)):
        return all(inert_class_value(item) for item in expr.elts)
    if isinstance(expr, ast.Set):
        return not expr.elts
    if isinstance(expr, ast.Dict):
        return not expr.keys
    return False


class ClassInfo:
    def __init__(self, name: str, node: ast.ClassDef) -> None:
        self.name = name
        self.node = node
        self.methods: dict[str, object] = {}  # instance methods (including special methods)
        self.statics: dict[str, object] = {}
        self.classmethods: dict[str, object] = {}
        self.props: dict[str, list] = {}  # property name -> [getter, setter]
        self.fields: dict[str, object] = {}  # instance attribute -> Var
        self.class_vars: dict[str, object] = {}  # class variable -> Var
        self.field_defaults: dict[str, object] = {}  # instance attributes initialized from class variable values
        self.body_scope = None
        self.body_stmts: list[ast.stmt] = []  # class-body assignments (execution order)
        self.base: "ClassInfo | None" = None  # base class (user-defined; single inheritance only)
        self.children: list["ClassInfo"] = []  # derived classes
        self.own_fields: set[str] = set()  # attributes newly defined by this class (not inherited)
        self.own_methods: set[str] = set()  # instance methods defined by this class (not inherited)
        self.own_class_vars: set[str] = set()  # class variables defined by this class (not inherited)
        self.live = False  # instantiated, or a base of an instantiated class (__init__ has been analyzed)
        self.nt_fields: list[str] | None = None  # field names of a class generated from NamedTuple / namedtuple
        self.exc_base: str | None = None  # when a base class is a built-in exception (Exception, ValueError, ...), its type name

    @property
    def is_exc(self) -> bool:
        """Whether this is an exception class (has a built-in exception as a direct or indirect base)."""
        return self.exc_base is not None or (self.base is not None and self.base.is_exc)


# Built-in exception types (same as the rt::ExcParents table). Aliases map to the canonical type.
EXC_NAMES = {
    "BaseException", "Exception", "SystemExit", "KeyboardInterrupt", "GeneratorExit", "ArithmeticError",
    "ZeroDivisionError", "OverflowError", "FloatingPointError", "AssertionError", "AttributeError", "BufferError",
    "EOFError", "ImportError", "ModuleNotFoundError", "LookupError", "IndexError", "KeyError", "MemoryError",
    "NameError", "UnboundLocalError", "OSError", "IOError", "EnvironmentError", "FileNotFoundError",
    "PermissionError", "IsADirectoryError", "NotADirectoryError", "FileExistsError", "InterruptedError", "ConnectionError",
    "BrokenPipeError", "ReferenceError", "RuntimeError", "NotImplementedError", "RecursionError", "StopIteration",
    "SyntaxError", "SystemError", "TypeError", "ValueError", "UnicodeError", "UnicodeDecodeError",
    "UnicodeEncodeError",
}
EXC_ALIASES = {"IOError": "OSError", "EnvironmentError": "OSError"}

# Bases that are ignored when written as base classes (only type annotations or abstract-class markers)
IGNORED_BASES = {"object", "ABC", "Generic", "Protocol", "IOBase"}


def base_class_name(b: ast.expr) -> str | None:
    """The name a base-class expression refers to (Base in Base[int], ABC in abc.ABC)."""
    if isinstance(b, ast.Subscript):
        b = b.value
    if isinstance(b, ast.Name):
        return b.id
    if isinstance(b, ast.Attribute):
        return b.attr
    return None


def is_stub(node: ast.FunctionDef) -> bool:
    """A function whose body is only pass, a docstring, `...`, or raise (e.g. an abstract method)."""
    return all(isinstance(s, (ast.Pass, ast.Raise)) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
               for s in node.body)


def method_cname(cls: str, kind: str, name: str) -> str:
    safe = name.replace("__", "D")
    prefix = {"method": "m", "static": "s", "classmethod": "c", "getter": "get", "setter": "set"}[kind]
    return f"{cls}_{prefix}_{safe}"


class ClassInfer:
    """Class type inference mixed into Infer."""

    # ------------------------------------------------------------ collection
    def collect_class(self, s: ast.ClassDef) -> None:
        if s.name in self.classes or s.name in self.funcs:
            raise CompileError(f"class {s.name} is defined more than once", s.lineno)
        if s.keywords:
            raise CompileError("class keyword arguments (e.g. metaclass) are not supported", s.lineno)
        if s.decorator_list:
            raise CompileError("class decorators are not supported", s.lineno)
        user_bases = []
        exc_bases: list[str] = []
        for b in s.bases:
            name = base_class_name(b)
            if isinstance(b, ast.Name) and b.id in self.native:
                name = self.native[b.id].rsplit(".", 1)[-1]
            elif isinstance(b, ast.Attribute) and isinstance(b.value, ast.Name):
                module = self.native.get(b.value.id)
                if module is not None:
                    name = b.attr
            if name in IGNORED_BASES and name not in self.classes:
                continue
            if name in self.classes:
                user_bases.append(self.classes[name])
            elif name in EXC_NAMES:
                exc_bases.append(EXC_ALIASES.get(name, name))
            else:
                raise CompileError(f"base class {ast.unparse(b)} is not supported (only user-defined classes and built-in exceptions)", s.lineno)
        if len(user_bases) + len(exc_bases) > 1:
            raise CompileError("multiple inheritance is not supported", s.lineno)
        ci = ClassInfo(s.name, s)
        ci.nt_fields = self.facts.nt_fields.get(s.name)  # type: ignore[attr-defined]
        ci.body_scope = Scope("func", self.module_scope)
        self.classes[s.name] = ci
        CLASS_BASE[s.name] = user_bases[0].name if user_bases else None
        if user_bases:
            self.inherit(ci, user_bases[0])
        if exc_bases:  # root exception class: has the args attribute (a tuple of constructor arguments)
            ci.exc_base = exc_bases[0]
            args_var = Var("args", "field")
            args_var.raw = TVTuple(EXC_ARG)
            ci.fields["args"] = args_var
            ci.own_fields.add("args")
        for item in s.body:
            if isinstance(item, ast.FunctionDef) and item.name == "__del__":
                raise CompileError("__del__ is not supported (the point when CPython calls it, after the last reference is dropped, cannot be reproduced)", item.lineno)
            if isinstance(item, ast.FunctionDef):
                self.collect_method(ci, item, FuncInfo)
            elif isinstance(item, (ast.Assign, ast.AnnAssign)):
                targets = item.targets if isinstance(item, ast.Assign) else [item.target]
                if isinstance(item, ast.AnnAssign) and item.value is None:
                    continue  # `x: int`: does nothing at runtime (attributes are created by assignments in methods)
                for t in targets:
                    if not isinstance(t, ast.Name):
                        raise CompileError("class variable assignment only supports assigning to a name", item.lineno)
                    if t.id not in ci.own_class_vars:  # same name as a base-class variable: a new derived-class variable (override)
                        ci.own_class_vars.add(t.id)
                        v = Var(t.id, "global")
                        v.cname = f"{ci.name}::cv_{t.id}"
                        ci.class_vars[t.id] = v
                        ci.body_scope.vars[t.id] = v
                ci.body_stmts.append(item)
            elif isinstance(item, ast.Pass) or (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant)):
                continue  # pass and docstrings
            else:
                raise CompileError(
                    "a class body may contain only methods, class variable assignments, and a docstring", item.lineno)
        self.collect_fields(ci, Var)
        for name in ci.own_methods:  # overrides of base methods form a family (__init__ is not a family)
            if name == "__init__":
                continue
            parent = ci.base.methods.get(name) if ci.base is not None else None
            if parent is not None:
                fi = ci.methods[name]
                parent_root = parent.virtual_root or parent
                fi.virtual_root = parent_root
                parent_root.overrides.append(fi)

    def inherit(self, ci: ClassInfo, base: ClassInfo) -> None:
        """Copy base-class members into the derived-class tables (sharing the same FuncInfo / Var)."""
        ci.base = base
        base.children.append(ci)
        ci.methods.update(base.methods)
        ci.statics.update(base.statics)
        ci.classmethods.update(base.classmethods)
        ci.props.update({k: list(v) for k, v in base.props.items()})
        ci.fields.update(base.fields)
        ci.class_vars.update(base.class_vars)
        ci.field_defaults.update(base.field_defaults)

    def collect_method(self, ci: ClassInfo, node: ast.FunctionDef, FuncInfo) -> None:
        kind = "method"
        names = [ast.unparse(d) for d in node.decorator_list if ast.unparse(d) not in ("abstractmethod", "abc.abstractmethod")]
        if len(names) != len(node.decorator_list):
            node.decorator_list = [d for d in node.decorator_list
                                   if ast.unparse(d) not in ("abstractmethod", "abc.abstractmethod")]
        if names:
            if names == ["staticmethod"]:
                kind = "static"
            elif names == ["classmethod"]:
                kind = "classmethod"
            elif names == ["property"]:
                kind = "getter"
            elif len(names) == 1 and names[0] == f"{node.name}.setter":
                kind = "setter"
            else:
                raise CompileError(f"method decorator @{names[0]} is not supported", node.lineno)
            node.decorator_list = []  # the kind is recorded in kind (setup_func does not accept decorators)
        fi = FuncInfo(node)
        fi.cls = ci
        fi.kind = kind
        fi.cname = method_cname(ci.name, kind, node.name)
        table = {"method": ci.methods, "static": ci.statics, "classmethod": ci.classmethods}
        fi.stub = is_stub(node)
        if kind in table:
            own = ci.own_methods if kind == "method" else {k for k, v in table[kind].items() if v.cls is ci}
            if node.name in own:
                raise CompileError(f"method {node.name} is defined more than once", node.lineno)
            table[kind][node.name] = fi
            if kind == "method":
                ci.own_methods.add(node.name)
        else:
            slot = ci.props.setdefault(node.name, [None, None])
            slot[0 if kind == "getter" else 1] = fi
        self.func_order.append(fi)
        self.func_by_node[id(node)] = fi

    def collect_fields(self, ci: ClassInfo, Var) -> None:
        """Build the list of instance attributes from `self.x = ...` assignments in methods."""
        for fi in list(ci.methods.values()) + [x for pair in ci.props.values() for x in pair if x is not None]:
            args = fi.node.args.args
            if not args:
                raise CompileError(f"method {fi.node.name} has no self (the first argument)", fi.node.lineno)
            me = args[0].arg
            for n in ast.walk(fi.node):
                targets: list[ast.expr] = []
                if isinstance(n, ast.Assign):
                    targets = list(n.targets)
                elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
                    targets = [n.target]
                stack = list(targets)
                while stack:
                    t = stack.pop()
                    if isinstance(t, (ast.Tuple, ast.List)):
                        stack.extend(t.elts)
                    elif isinstance(t, ast.Starred):
                        stack.append(t.value)
                    elif (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == me
                          and t.attr not in ci.props and t.attr not in ci.fields):
                        if isinstance(n, ast.Assign) and self.native_path(n.value, None) in MODULE_PATHS:
                            continue
                        ci.fields[t.attr] = Var(t.attr, "field")
                        ci.own_fields.add(t.attr)
        for name in ci.fields:
            if name in ci.class_vars:  # the class variable value becomes the initial value of an instance attribute
                ci.field_defaults[name] = ci.class_vars[name]

    # ------------------------------------------------------------ references
    def class_ref(self, e: ast.expr, scope) -> ClassInfo | None:
        """If the expression refers to the class itself (class name or classmethod cls), that class."""
        if isinstance(e, ast.Name):
            v = self.var_of(e, scope)
            if v is None:
                return self.classes.get(e.id)
            if isinstance(v.ty, TClassObj):
                return self.classes[v.ty.name]
        return None

    def dunder(self, t: Type, name: str):
        if isinstance(t, TClass):
            return self.classes[t.name].methods.get(name)
        return None

    def field_var(self, target: ast.Attribute, scope):
        """The instance attribute variable that `obj.attr` refers to, or None."""
        if self.class_ref(target.value, scope) is not None:
            return None
        bt = self.ty(target.value, scope)
        if isinstance(bt, TClass):
            return self.classes[bt.name].fields.get(target.attr)
        return None

    def use_method(self, fi, arg_types: list[Type], node, skip: int = 1) -> Type:
        """Call method fi with the argument types arg_types (excluding self); join argument types, analyze, and return the result type."""
        family = self.family_of(fi)
        if len(family) > 1:  # an overridden method may resolve to any definition, so treat all as called with these arguments
            ret: Type = BOTTOM
            for member in family:
                r = self.use_method_one(member, arg_types, node, skip)
                if member.stub and any(not m.stub for m in family):
                    continue  # abstract method return types are not included in the family type
                try:
                    ret = join(ret, r)
                except JoinError:
                    raise CompileError(f"overridden definitions of method {fi.node.name} have incompatible return types: {ret} and {r}",
                                       getattr(node, "lineno", None))
            return ret
        return self.use_method_one(fi, arg_types, node, skip)

    def descendants(self, ci: ClassInfo) -> list[ClassInfo]:
        out: list[ClassInfo] = []
        for c in ci.children:
            out.append(c)
            out += self.descendants(c)
        return out

    def cv_overriders(self, ci: ClassInfo, attr: str) -> list[ClassInfo]:
        """Derived classes of ci that newly redefine class variable attr."""
        return [d for d in self.descendants(ci) if attr in d.own_class_vars]

    def family_of(self, fi) -> list:
        """The override family of a method (the root and all overrides), or just the method if it is not overridden."""
        root = fi.virtual_root or fi
        return [root] + list(root.overrides)

    def use_method_one(self, fi, arg_types: list[Type], node, skip: int = 1) -> Type:
        params = fi.params[skip:]
        defaults = fi.defaults[skip:]
        if len(arg_types) > len(params) or any(d is None for d in defaults[len(arg_types):]):
            raise CompileError(
                f"method {fi.node.name} takes {len(params)} arguments but {len(arg_types)} values were passed",
                getattr(node, "lineno", None))
        if not self.final:
            for p, at in zip(params, arg_types):
                new = self.widen(p.raw, at, node, f"argument {p.name} of method {fi.node.name}",
                                 f"the type of argument {p.name} of method {fi.node.name} differs between calls")
                if new != p.raw:
                    p.raw = new
                    self.mark_changed()
            if not fi.called:
                fi.called = True
                self.mark_changed()
        return fi.ret

    def touch(self, ci: ClassInfo, name: str) -> None:
        fi = ci.methods.get(name)
        if fi is not None and not self.final:
            for member in self.family_of(fi):
                if not member.called:
                    member.called = True
                    self.mark_changed()

    def touch_cmp(self, t: Type, name: str, node, required: bool = False) -> None:
        """Analyze the special method used to compare values of element type t (sorting, set keys, etc.)."""
        if not isinstance(t, TClass):
            return
        fi = self.classes[t.name].methods.get(name)
        if fi is not None:
            self.use_method(fi, [t], node)
        elif required:
            raise CompileError(f"comparing (sorting) {t} requires {name}", getattr(node, "lineno", None))

    # ------------------------------------------------------------ attributes
    def attr_type(self, ci: ClassInfo, attr: str, node, via_class: bool = False) -> Type:
        if not via_class and attr in ci.fields:
            return ci.fields[attr].ty
        if attr in ci.props:
            getter = ci.props[attr][0]
            if getter is None:
                raise CompileError(f"property {attr} has no getter", getattr(node, "lineno", None))
            return self.use_method(getter, [], node)
        if attr in ci.class_vars:
            if via_class:
                return ci.class_vars[attr].ty
            t: Type = ci.class_vars[attr].ty  # when read from an instance, include types from derived-class overrides
            for d in self.cv_overriders(ci, attr):
                try:
                    t = join(t, d.class_vars[attr].ty)
                except JoinError:
                    raise CompileError(f"the type of class variable {attr} is incompatible with an override in a derived class", getattr(node, "lineno", None))
            return t
        if attr in ci.methods or attr in ci.statics or attr in ci.classmethods:
            raise CompileError(f"using method {attr} as a value is not supported (only calls are supported)",
                               getattr(node, "lineno", None))
        raise CompileError(
            f"class {ci.name} has no attribute {attr} (define it by assigning to self in a method)",
            getattr(node, "lineno", None))

    def assign_attr(self, target: ast.Attribute, t: Type, scope, node) -> None:
        ci = self.class_ref(target.value, scope)
        if ci is not None:  # Class.variable = value
            v = ci.class_vars.get(target.attr)
            if v is None:
                raise CompileError(f"class variable {target.attr} must be defined in the class body", target.lineno)
            self.join_var(v, t, node)
            return
        bt = self.ty(target.value, scope)
        if bt == BOTTOM or bt == NONE:
            return
        if not isinstance(bt, TClass):
            raise CompileError(f"attribute assignment on {bt} is not supported", target.lineno)
        ci = self.classes[bt.name]
        if target.attr in ci.props:
            setter = ci.props[target.attr][1]
            if setter is None:
                raise CompileError(f"property {target.attr} has no setter (AttributeError in Python)",
                                   target.lineno)
            self.use_method(setter, [t], node)
            return
        f = ci.fields.get(target.attr)
        if f is None:
            raise CompileError(
                f"attribute {target.attr} of class {ci.name} is not defined; define it by assigning to self in a method",
                target.lineno)
        self.join_var(f, t, node)

    # ------------------------------------------------------------ calls
    def construct(self, ci: ClassInfo, e: ast.Call, scope) -> Type:
        c: ClassInfo | None = ci
        while c is not None:  # this class and its bases are used
            c.live = True
            c = c.base
        init = ci.methods.get("__init__")
        if init is None and ci.is_exc:  # exception classes accept arguments even without __init__ (they become args)
            if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
                raise CompileError("exception arguments only support positional arguments", e.lineno)
            for a in e.args:
                t = self.tyv(a, scope)
                if t not in (BOTTOM, INT, BOOL, FLOAT, STR, NONE) and scalar_arms(t) is None:
                    raise CompileError(f"exception arguments only support numbers, strings, and None ({t})", e.lineno)
            self.bound[id(e)] = list(e.args)
        elif init is None:
            if e.args or e.keywords:
                raise CompileError(f"class {ci.name} takes no arguments (it has no __init__)", e.lineno)
            self.bound[id(e)] = []
        else:
            self.call_user(init, e, scope, skip=1)
        for name in ZERO_ARG_DUNDERS:
            if name == "__iter__" and ci.nt_fields is not None:
                continue  # namedtuple __iter__ cannot be analyzed until field types are uniform, so analyze only when used
            self.touch(ci, name)
        return TClass(ci.name)

    def class_call(self, e: ast.Call, scope) -> Type | None:
        """`obj.method(...)` and `Class.static(...)`; None if this is not a class-related call."""
        f = e.func
        assert isinstance(f, ast.Attribute)
        self.recv_ty = None
        ci = self.class_ref(f.value, scope)
        via_class = ci is not None
        if ci is None:
            bt = self.ty(f.value, scope)
            if bt == NONE:  # may widen to a class type during composition; if it stays None, AttributeError at runtime
                for a in e.args:
                    self.ty(a, scope)
                return BOTTOM
            if not isinstance(bt, TClass):
                self.recv_ty = (f.value, bt)  # cache the receiver type for call_method (avoids exponential work in chained methods)
                return None
            ci = self.classes[bt.name]
        name = f.attr
        fi = (ci.statics.get(name) or ci.classmethods.get(name)) if via_class else (
            ci.methods.get(name) or ci.statics.get(name) or ci.classmethods.get(name))
        if fi is None:
            if name in ci.methods and via_class:
                raise CompileError(f"calling instance method {name} through the class is not supported", e.lineno)
            if name in ci.fields or name in ci.class_vars:  # Callable attributes.
                return self.call_value(e, scope)
            raise CompileError(f"class {ci.name} has no method {name}", e.lineno)
        if fi.kind == "method" and not via_class and len(self.family_of(fi)) > 1:
            # Overridden method: type every definition in the family as called with these arguments (runtime decides which runs)
            ret: Type = BOTTOM
            for member in [m for m in self.family_of(fi) if m is not fi] + [fi]:  # bound keeps the last definition (as seen from the receiver type)
                r = self.call_user(member, e, scope, skip=1)
                if member.stub and any(not m.stub for m in self.family_of(fi)):
                    continue
                try:
                    ret = join(ret, r)
                except JoinError:
                    raise CompileError(f"overridden definitions of method {name} have incompatible return types: {ret} and {r}", e.lineno)
            return ret
        return self.call_user(fi, e, scope, skip=0 if fi.kind == "static" else 1)

    def call_super(self, e: ast.Call, scope, name: str) -> Type:
        """super().method(...): call the base-class definition directly (not the overriding definition)."""
        cur = self.cur_func
        ci = cur.cls if cur is not None else None
        if ci is None:
            raise CompileError("super() can only be used inside a method of a class", e.lineno)
        fi = ci.base.methods.get(name) if ci.base is not None else None
        if fi is None:
            if name == "__init__" and not e.keywords and not any(isinstance(a, ast.Starred) for a in e.args):
                for a in e.args:
                    t = self.tyv(a, scope)
                    if ci.is_exc and t not in (BOTTOM, INT, BOOL, FLOAT, STR, NONE) and scalar_arms(t) is None:
                        raise CompileError(f"exception arguments only support numbers, strings, and None ({t})", e.lineno)
                self.bound[id(e)] = list(e.args)
                return NONE  # the base has no __init__ (object or a built-in exception)
            raise CompileError(f"base class has no method {name}", e.lineno)
        return self.call_user(fi, e, scope, skip=1)

    # ------------------------------------------------------------ operators
    def binop_method(self, op, lt: Type, rt: Type):
        """The method called by binary operation `lt op rt` and its argument type (excluding self): (method, argument type), or (None, None).

        If the left side is a class and has a forward method (__add__, etc.), use it. Otherwise, when the right side is a class, use the right class's reflected method
        (__radd__, etc.) with the right side as self and the left side as other. Reflected methods are used only when the left side is int, float, bool, or a class
        (other left-side types may involve Python-specific behavior before trying their own operation, so they are not handled)."""
        name = BINOP_DUNDERS.get(type(op))
        if name is None:
            return None, None
        if isinstance(lt, TClass):
            fi = self.classes[lt.name].methods.get(name)
            if fi is not None:
                return fi, rt
        if isinstance(rt, TClass) and (isinstance(lt, TClass) or lt in (INT, FLOAT, BOOL)):
            fi = self.classes[rt.name].methods.get("__r" + name[2:])
            if fi is not None:
                return fi, lt
        return None, None

    def class_binop(self, op, lt: Type, rt: Type, node) -> Type:
        fi, arg = self.binop_method(op, lt, rt)
        if fi is None:
            sym = SYMBOLS.get(type(op), type(op).__name__)
            name = BINOP_DUNDERS.get(type(op))
            raise CompileError(f"operation {sym} on {lt} and {rt} is not supported (no {name}, and the right operand's reflected method is missing)",
                               getattr(node, "lineno", None))
        return self.use_method(fi, [arg], node)

    def class_inplace(self, op, lt: TClass, rt: Type, node) -> Type | None:
        """__iadd__ and similar for `x += y`; returns its result type if present."""
        name = BINOP_DUNDERS.get(type(op))
        fi = self.classes[lt.name].methods.get("__i" + name[2:]) if name else None
        return self.use_method(fi, [rt], node) if fi is not None else None

    def class_unary(self, op, t: TClass, node) -> Type:
        name = UNARY_DUNDERS[type(op)]
        fi = self.classes[t.name].methods.get(name)
        if fi is None:
            raise CompileError(f"unary operation on {t} is not supported (no {name})", getattr(node, "lineno", None))
        return self.use_method(fi, [], node)

    def class_compare(self, op, lt: Type, rt: Type, node) -> None:
        if isinstance(op, (ast.Is, ast.IsNot)):
            return
        if isinstance(op, (ast.In, ast.NotIn)):
            if isinstance(rt, TClass):
                fi = self.dunder(rt, "__contains__")
                if fi is None:
                    raise CompileError(f"in is not supported for {rt} (no __contains__)", getattr(node, "lineno", None))
                self.use_method(fi, [lt], node)
            else:
                lv = self.as_list_type(rt) if rt != BOTTOM else None
                if lv is not None:
                    self.touch_cmp(lv.elem, "__eq__", node)
            return
        name = COMPARE_DUNDERS[type(op)]
        if isinstance(lt, TClass):
            fi = self.dunder(lt, name)
            if fi is not None:
                self.use_method(fi, [rt], node)
                return
            if name == "__ne__":
                self.touch_cmp(lt, "__eq__", node)
                return
            if name == "__eq__":
                return  # without __eq__, compare object identity
            # Ordering comparisons may use the counterpart's opposite special method (a > b uses b.__lt__(a))
            opposite = {"__gt__": "__lt__", "__lt__": "__gt__", "__ge__": "__le__", "__le__": "__ge__"}[name]
            if isinstance(rt, TClass) and self.dunder(rt, opposite) is not None:
                self.use_method(self.dunder(rt, opposite), [lt], node)
                return
            raise CompileError(
                f"{lt} cannot be compared with {SYMBOLS[type(op)]} (no {name})", getattr(node, "lineno", None))
        if isinstance(rt, TClass):
            if isinstance(op, (ast.Eq, ast.NotEq)):
                return
            opposite = {"__gt__": "__lt__", "__lt__": "__gt__", "__ge__": "__le__", "__le__": "__ge__"}[name]
            fi = self.dunder(rt, opposite)
            if fi is None:
                raise CompileError(f"{rt} cannot be compared with {SYMBOLS[type(op)]}", getattr(node, "lineno", None))
            self.use_method(fi, [lt], node)

    # ------------------------------------------------------------ indexing, len, iteration
    def class_getitem(self, t: TClass, it: Type, node) -> Type:
        fi = self.dunder(t, "__getitem__")
        if fi is None:
            raise CompileError(f"{t} does not support indexing (no __getitem__)", getattr(node, "lineno", None))
        return self.use_method(fi, [it], node)

    def class_setitem(self, t: TClass, it: Type, value: Type, node) -> None:
        fi = self.dunder(t, "__setitem__")
        if fi is None:
            raise CompileError(f"{t} does not support item assignment (no __setitem__)", getattr(node, "lineno", None))
        self.use_method(fi, [it, value], node)

    def class_len(self, t: TClass, node) -> Type:
        fi = self.dunder(t, "__len__")
        if fi is None:
            raise CompileError(f"len({t}) is not supported (no __len__)", getattr(node, "lineno", None))
        r = self.use_method(fi, [], node)
        if r not in (BOTTOM, INT, BOOL):
            # In Python, the len() call raises TypeError at runtime
            raise CompileError(f"__len__ returned {r}, not int; len({t}) would raise TypeError at runtime",
                               getattr(node, "lineno", None))
        return INT

    def class_iter(self, t: TClass):
        """The iteration type of the value returned by __iter__, or None without __iter__."""
        fi = self.dunder(t, "__iter__")
        if fi is None:
            return None
        self.use_method(fi, [], None)
        if fi.ret == BOTTOM:
            return TList(BOTTOM)
        return self.as_list_type(fi.ret)

    # ------------------------------------------------------------ class body
    def st_ClassDef(self, s: ast.ClassDef, scope) -> None:
        ci = self.classes.get(s.name)
        if ci is None or ci.node is not s:
            raise CompileError("classes inside conditional branches are not supported", s.lineno)
        for st in ci.body_stmts:
            self.stmt(st, ci.body_scope)
        for name, cv in ci.field_defaults.items():
            # A class variable value initializes an instance attribute; C++ assigns values of the same type, so join the types
            self.join_var(ci.fields[name], cv.ty, s)
            self.join_var(cv, ci.fields[name].ty, s)


class ClassCodegen:
    """Class code generation mixed into CodeGen."""

    # ------------------------------------------------------------ emitting definitions
    def live_classes(self) -> list[ClassInfo]:
        """Classes to emit. Classes never instantiated (__init__ not analyzed) with undecidable attribute types are not emitted."""
        return [ci for ci in self.inf.classes.values()
                if ci.live or all(is_complete(self.inf.resolve_funcs(v.ty)) for v in ci.fields.values())]

    def gen_class_decls(self) -> list[str]:
        """Definition of the struct (attributes and class variables)."""
        out: list[str] = []
        classes = self.live_classes()
        if not classes:
            return out
        out.append("// ---- classes")
        for ci in classes:
            out.append(f"struct {self.cref(ci.name)};")
        for ci in sorted(classes, key=lambda c: len(class_chain(c.name))):  # base classes first
            heading = f"struct {self.cref(ci.name)}"
            if ci.base is not None:
                heading += f" : {self.cref(ci.base.name)}"
            elif ci.children:  # inheritance root: allow virtual functions (overridden methods) to extract self as shared_ptr
                heading += f" : std::enable_shared_from_this<{self.cref(ci.name)}>"
            out.append(heading + " {")
            if ci.base is None and ci.children:
                out.append(f"    virtual ~{self.cref(ci.name)}() = default;")
            if ci.base is None and ci.children:
                out.append(f'    virtual const char* PyClassName() const {{ return "{ci.name}"; }}')
            elif ci.base is not None:
                out.append(f'    const char* PyClassName() const override {{ return "{ci.name}"; }}')
            for name, v in ci.fields.items():
                if name in ci.own_fields:  # base-class attributes live in the base struct
                    out.append(
                        f"    {self.ct(v.ty, ci.node, f': attribute {name} of class {ci.name}')} {self.field_name(name)}{{}};")
                    if isinstance(v.ty, TFunc) and name in ci.class_vars:
                        out.append(f"    bool {self.cvset_ref(name)} = false;")
            own_cvs = {n: v for n, v in ci.class_vars.items() if v.cname == f"{ci.name}::cv_{n}"}
            for name, v in own_cvs.items():
                out.append(f"    static {self.ct(v.ty, ci.node, f': class variable {ci.name}.{name}')} {self.cv_ref_of(ci, name)};")
            for name in sorted(ci.own_class_vars):  # accessors for class variables overridden by (or overriding) derived classes
                if self.cv_in_family(ci, name):
                    kw = "virtual " if ci.base is None or name not in ci.base.class_vars else ""
                    ov = " override" if kw == "" else ""
                    out.append(f"    {kw}{self.cv_ctype(ci, name)} {self.cvname(name)}() const{ov};")
            for name in sorted(ci.own_methods):  # virtual functions for overridden methods
                fi = ci.methods[name]
                if self.is_virtual(fi):
                    params, ret = self.virtual_sig(fi)
                    kw = "virtual " if fi.virtual_root is None else ""
                    ov = " override" if fi.virtual_root is not None else ""
                    out.append(f"    {kw}{ret} {self.vname(fi)}({params}){ov};")
            out.append("};")
            for name, v in own_cvs.items():
                out.append(f"{self.ct(v.ty, ci.node, f': class variable {ci.name}.{name}')} {self.cref(ci.name)}::{self.cv_ref_of(ci, name)}{{}};")
            for name in sorted(ci.own_class_vars):
                if self.cv_in_family(ci, name):
                    out.append(f"{self.cv_ctype(ci, name)} {self.cref(ci.name)}::{self.cvname(name)}() const {{ return {self.cv_ref_of(ci, name)}; }}")
        hashed = [ci for ci in classes if self.called(ci.methods.get("__hash__"))]
        if hashed:  # Hasher specialization is declared in the runtime namespace (needed before use)
            out.append("}  // namespace user")
            out.append("namespace pyrt {")
            for ci in hashed:
                p = f"std::shared_ptr<user::{self.cref(ci.name)}>"
                out.append(f"template <> struct Hasher<{p}> {{ size_t operator()(const {p}& p) const; }};")
            out.append("}  // namespace pyrt")
            out.append("namespace user {")
        return out

    def gen_class_helpers(self) -> list[str]:
        """Constructors, string conversion, and comparison operators. Emitted after method declarations and before definitions."""
        out: list[str] = []
        for ci in self.live_classes():
            n = ci.name
            init = ci.methods.get("__init__")
            params = init.params[1:] if init is not None else []
            decl = ", ".join(f"{self.ct(p.ty, ci.node, f': argument {p.name} of {n}')} {self.cname(p)}" for p in params)
            if init is None and ci.is_exc:
                decl = "std::vector<rt::ExcArg> args_"  # without __init__, an exception class constructor takes args
            out.append(f"std::shared_ptr<{self.cref(n)}> {self.factory_ref(n)}({decl}) {{")
            out.append(f"    auto self = std::make_shared<{self.cref(n)}>();")
            if ci.is_exc:
                scalar = (INT, BOOL, FLOAT, STR, NONE)
                if init is None:
                    out.append("    self->args = rt::VTuple<rt::ExcArg>(args_);")
                elif all(p.ty in scalar for p in params):
                    items = ", ".join(f"rt::MakeExcArg({self.cname(p)})" for p in params)
                    out.append(f"    self->args = rt::VTuple<rt::ExcArg>(std::vector<rt::ExcArg>{{{items}}});")
            for name in ci.field_defaults:
                out.append(f"    self->{self.field_name(name)} = {self.cref(n)}::{self.cv_ref_of(ci, name)};")
            if self.called(init):
                args = ", ".join(["self"] + [self.cname(p) for p in params])
                out.append(f"    {self.mname(init)}({args});")
            out.append("    return self;")
            out.append("}")
            for name in sorted(ci.own_methods):  # virtual function definitions dispatch to the runtime type definition
                fi = ci.methods[name]
                if self.is_virtual(fi) and self.called(fi):
                    out += self.virtual_thunk(ci, fi)
            sp = f"const std::shared_ptr<{self.cref(n)}>&"
            default = f'"<__main__.{n} object at 0x" + rt::HexAddr(o.get()) + ">"'
            rep, st = ci.methods.get("__repr__"), ci.methods.get("__str__")
            if ci.is_exc:  # the default string of an exception instance is derived from args
                default = f'rt::ExcArgsRepr("{n}", o->args)'
            rep_expr = self.mcall(rep, ["o"]) if self.called(rep) else default
            str_expr = self.mcall(st, ["o"]) if self.called(st) else (
                "rt::ExcArgsStr(o->args)" if ci.is_exc else rep_expr)
            out.append(f"inline std::string ObjRepr({sp} o) {{ return {rep_expr}; }}")
            out.append(f"inline std::string ObjToStr({sp} o) {{ return {str_expr}; }}")
            it = ci.methods.get("__iter__")
            if self.called(it):
                out.append(f"inline auto ObjIter({sp} o) {{ return rt::IterList({self.mcall(it, ['o'])}); }}")

            def ok(fi) -> bool:  # the argument is a value of the same class (or its base for base definitions) and can be used with the operator
                return (self.called(fi) and len(fi.params) == 2
                        and (fi.params[1].ty == self.class_type(n) or fi.params[1].ty == self.class_type(fi.cls.name)))

            eq, ne, lt, gt = (ci.methods.get(k) for k in ("__eq__", "__ne__", "__lt__", "__gt__"))
            if ok(eq):
                out.append(f"inline bool operator==({sp} a, {sp} b) {{ if (!a || !b) return a.get() == b.get(); "
                           f"return {self.mcall(eq, ['a', 'b'])}; }}")
                if not ok(ne):
                    out.append(f"inline bool operator!=({sp} a, {sp} b) {{ return !(a == b); }}")
            if ok(ne):
                out.append(f"inline bool operator!=({sp} a, {sp} b) {{ if (!a || !b) return a.get() != b.get(); "
                           f"return {self.mcall(ne, ['a', 'b'])}; }}")
                if not ok(eq):
                    out.append(f"inline bool operator==({sp} a, {sp} b) {{ return !(a != b); }}")
            if ok(lt):
                out.append(f"inline bool operator<({sp} a, {sp} b) {{ return {self.mcall(lt, ['a', 'b'])}; }}")
            elif ok(gt):
                out.append(f"inline bool operator<({sp} a, {sp} b) {{ return {self.mcall(gt, ['b', 'a'])}; }}")
        return out

    def gen_hasher_defs(self) -> list[str]:
        out: list[str] = []
        for ci in self.live_classes():
            h = ci.methods.get("__hash__")
            if self.called(h):
                p = f"std::shared_ptr<user::{self.cref(ci.name)}>"
                call = self.mcall(h, ["p"]) if self.is_virtual(h) else f"user::{self.mname(h)}(p)"
                out.append(f"inline size_t pyrt::Hasher<{p}>::operator()(const {p}& p) const "
                           f"{{ return static_cast<size_t>({call}); }}")
        return out

    # ------------------------------------------------------------ inheritance (overridden methods)
    def is_virtual(self, fi) -> bool:
        """Whether this method is overridden or overrides another, and thus called; calls go through virtual functions."""
        if fi is None or fi.kind != "method":
            return False
        family = self.inf.family_of(fi)
        return len(family) > 1 and any(m.called for m in family)

    def vname(self, fi) -> str:
        # Keyed by method name alone: every definition in an override family
        # must keep the same C++ virtual-function name.
        return self.symbols.ref(("vname", fi.node.name), "v_" + fi.node.name.replace("__", "D"))

    def virtual_sig(self, fi) -> tuple[str, str]:
        """C++ argument and return types of a virtual function: the root family argument types and the joined return type of all family definitions."""
        root = fi.virtual_root or fi
        params = ", ".join(f"{self.ct(p.ty, root.node, f': argument {p.name} of method {root.name}')} a{i}_"
                           for i, p in enumerate(root.params[1:]))
        ret = BOTTOM
        members = self.inf.family_of(root)
        real = [m for m in members if not m.stub] or members
        for m in real:
            try:
                ret = join(ret, m.ret)
            except JoinError:
                raise CompileError(f"overridden definitions of method {root.name} have incompatible return types", root.node.lineno)
        return params, "void" if ret in (NONE, BOTTOM) else self.ct(ret, root.node, f": return value of method {root.name}")

    def virtual_thunk(self, ci, fi) -> list[str]:
        params, ret = self.virtual_sig(fi)
        root = fi.virtual_root or fi
        args = ", ".join([f"std::static_pointer_cast<{self.cref(ci.name)}>(shared_from_this())"]
                         + [f"a{i}_" for i in range(len(root.params) - 1)])
        impl = f"{self.mname(fi)}({args})"
        if fi.ret == NONE and ret != "void":  # abstract method definition (body is only pass or raise): returns no value
            body = f'{impl}; rt::Fatal("NotImplementedError", "");'
        else:
            body = f"return {impl};" if ret != "void" else f"{impl};"
        return [f"{ret} {self.cref(ci.name)}::{self.vname(fi)}({params}) {{ {body} }}"]

    def mcall(self, fi, args: list[str]) -> str:
        """An expression calling method fi with args (the first is the receiver). Overridden methods go through virtual functions."""
        if self.is_virtual(fi):
            return f"{args[0]}->{self.vname(fi)}({', '.join(args[1:])})"
        return f"{self.mname(fi)}({', '.join(args)})"

    # ------------------------------------------------------------ helpers
    def called(self, fi) -> bool:
        return fi is not None and fi.called

    def field_name(self, name: str) -> str:
        from .codegen import mangle
        # The exception "args" field is read by that spelling from runtime
        # templates (ExcFromObject), so it is never renamed in either mode.
        if name == "args":
            return mangle(name)
        return self.symbols.ref(("field", name), mangle(name))

    def cv_ref_of(self, ci: ClassInfo, attr: str) -> str:
        """Reference to a class variable keyed by its declaring class, so an
        inherited variable accessed through a derived class keeps the symbol
        of the base-class declaration it actually names."""
        owner = ci
        while owner is not None and attr not in owner.own_class_vars:
            owner = owner.base
        return self.cv_ref((owner or ci).name, attr)

    def cvset_ref(self, attr: str) -> str:
        return self.symbols.ref(("cvset", attr), f"cvset_{attr}")

    def class_type(self, name: str):
        return TClass(name)

    def is_self(self, e: ast.expr) -> bool:
        """Whether e is self of the method being emitted (and cannot be null)."""
        fi = self.cur_func
        return (isinstance(e, ast.Name) and fi is not None and fi.cls is not None
                and fi.kind in ("method", "getter", "setter") and bool(fi.params) and e.id == fi.params[0].name)

    def obj_code(self, base: ast.expr, what: str) -> str:
        """The receiver of a method call. None raises AttributeError (self is not checked)."""
        code = self.cg(base)
        return code if self.is_self(base) else f'rt::NotNone({code}, "{what}")'

    def class_of(self, e: ast.expr):
        t = self.type_of(e)
        return self.inf.classes[t.name] if isinstance(t, TClass) else None

    # ------------------------------------------------------------ attributes
    def cg_class_attr(self, e: ast.Attribute) -> str | None:
        ci = self.inf.class_ref(e.value, self.scope)
        if ci is not None:
            if (isinstance(e.value, ast.Name) and self.inf.var_of(e.value, self.scope) is not None
                    and self.cv_virtual(ci, e.attr)):  # cls.x (classmethod cls is the defining class, not the called class)
                raise CompileError(
                    f"class variable {e.attr} is overridden in a derived class and cannot be read from the classmethod's cls", e.lineno)
            return f"{self.cref(ci.name)}::{self.cv_ref_of(ci, e.attr)}"
        if self.type_of(e.value) == NONE:
            return f'rt::NoneAttr("{e.attr}")'
        ci = self.class_of(e.value)
        if ci is None:
            return None
        attr = e.attr
        if attr in ci.fields:
            base = self.cg(e.value)
            if attr in ci.class_vars and isinstance(ci.fields[attr].ty, TFunc):
                obj = self.new_tmp("obj")
                getter = f"{obj}->{self.cvname(attr)}()" if self.cv_virtual(ci, attr) else f"{self.cref(ci.name)}::{self.cv_ref_of(ci, attr)}"
                return (f'([&]() {{ auto {obj} = rt::NotNone({base}, "{attr}"); '
                        f"return {obj}->{self.cvset_ref(attr)} ? {obj}->{self.field_name(attr)} : {getter}; }})()")
            if self.is_self(e.value):
                return f"{base}->{self.field_name(attr)}"
            return f'rt::Ref({base}, "{attr}").{self.field_name(attr)}'
        if attr in ci.props:
            return f"{self.mname(ci.props[attr][0])}({self.obj_code(e.value, attr)})"
        if attr in ci.class_vars:
            obj, fn = self.new_tmp("obj"), self.new_tmp("fn")
            getter = (f'rt::NotNone({obj}, "{attr}")->{self.cvname(attr)}()'
                      if self.cv_virtual(ci, attr) else f"{self.cref(ci.name)}::{self.cv_ref_of(ci, attr)}")
            checked = "" if self.cv_virtual(ci, attr) else f'(void)rt::NotNone({obj}, "{attr}"); '
            t = self.type_of(e)
            if isinstance(t, TFunc) and id(e) in self.inf.bound_class_attributes:
                ft = self.fill(t, e, ": bound class attribute")
                return (f"([&]() {{ auto {obj} = {self.cg(e.value)}; {checked}auto {fn} = {getter}; "
                        f"return {self.ct(ft, e)}([{obj}, {fn}](auto&&... args_) -> decltype(auto) "
                        f"{{ return {fn}({obj}, std::forward<decltype(args_)>(args_)...); }}); }})()")
            return f"([&]() {{ auto {obj} = {self.cg(e.value)}; {checked}return {getter}; }})()"
        return None

    def cv_in_family(self, ci: ClassInfo, attr: str) -> bool:
        """Whether the definition of class variable attr participates in an override relation (overrides a base variable or is overridden by a derived class)."""
        return bool(self.inf.cv_overriders(ci, attr)) or (ci.base is not None and attr in ci.base.class_vars)

    def cv_ctype(self, ci: ClassInfo, attr: str) -> str:
        """Return type of the accessor: the join of the variable types in the family (root and all overrides)."""
        top = ci
        while top.base is not None and attr in top.base.class_vars:
            top = top.base
        t = top.class_vars[attr].ty
        for d in self.inf.cv_overriders(top, attr):
            t = join(t, d.class_vars[attr].ty)
        return self.ct(t, top.node, f": class variable {top.name}.{attr}")

    def cv_virtual(self, ci: ClassInfo, attr: str) -> bool:
        """Whether a class variable read from an instance is overridden in a derived class."""
        return bool(self.inf.cv_overriders(ci, attr))

    def cvname(self, attr: str) -> str:
        # Keyed by attribute name alone: override-family accessors must
        # keep the same C++ virtual-function name.
        return self.symbols.ref(("cvget", attr), f"cvget_{attr}")

    def assign_class_attr(self, target: ast.Attribute, value: str) -> bool:
        ci = self.inf.class_ref(target.value, self.scope)
        if ci is not None:
            self.em.emit(f"{self.cref(ci.name)}::{self.cv_ref_of(ci, target.attr)} = {value};")
            return True
        if self.type_of(target.value) == NONE:
            self.em.emit(f'rt::NoneAttr("{target.attr}");')
            return True
        ci = self.class_of(target.value)
        if ci is None:
            return False
        if target.attr in ci.props:
            self.em.emit(f"{self.mname(ci.props[target.attr][1])}({self.obj_code(target.value, target.attr)}, {value});")
            return True
        if target.attr in ci.fields and target.attr in ci.class_vars \
                and isinstance(ci.fields[target.attr].ty, TFunc):
            obj, val = self.new_tmp("obj"), self.new_tmp("value")
            self.em.emit("{")
            self.em.level += 1
            self.em.emit(f"auto {val} = {value};")
            self.em.emit(f"auto {obj} = {self.obj_code(target.value, target.attr)};")
            self.em.emit(f"{obj}->{self.field_name(target.attr)} = {val};")
            self.em.emit(f"{obj}->{self.cvset_ref(target.attr)} = true;")
            self.em.level -= 1
            self.em.emit("}")
            return True
        self.em.emit(f"{self.cg_class_attr(target)} = {value};")
        return True

    def class_attr_type(self, t: ast.Attribute):
        ci = self.inf.class_ref(t.value, self.scope)
        if ci is not None:
            v = ci.class_vars.get(t.attr)
            return v.ty if v is not None else None
        ci = self.class_of(t.value)
        if ci is not None and t.attr in ci.fields:
            return ci.fields[t.attr].ty
        return None

    # ------------------------------------------------------------ calls
    def cg_class_new(self, ci: ClassInfo, e: ast.Call) -> str:
        bound = self.inf.bound[id(e)]
        init = ci.methods.get("__init__")
        if init is None and ci.is_exc:
            codes = [f"rt::MakeExcArg({self.cg(a)})" for a in bound]
            return self.ordered(list(bound), codes, lambda c: f"{self.factory_ref(ci.name)}(std::vector<rt::ExcArg>{{{', '.join(c)}}})")
        params = init.params[1:] if init is not None else []
        codes = [self.cg(a, p.ty) for a, p in zip(bound, params)]
        return self.ordered(list(bound), codes, lambda c: f"{self.factory_ref(ci.name)}({', '.join(c)})")

    def cg_class_call(self, e: ast.Call, as_stmt: bool) -> str | None:
        f = e.func
        assert isinstance(f, ast.Attribute)
        ci = self.inf.class_ref(f.value, self.scope)
        via_class = ci is not None
        if ci is None:
            if self.type_of(f.value) == NONE:
                return f'rt::NoneAttr("{f.attr}")'
            ci = self.class_of(f.value)
            if ci is None:
                return None
        name = f.attr
        fi = (ci.statics.get(name) or ci.classmethods.get(name)) if via_class else (
            ci.methods.get(name) or ci.statics.get(name) or ci.classmethods.get(name))
        if fi is None and (name in ci.fields or name in ci.class_vars):
            return self.cg_value_call(e, as_stmt)
        bound = self.inf.bound[id(e)]
        skip = 0 if fi.kind == "static" else 1
        codes = [self.cg(a, p.ty) for a, p in zip(bound, fi.params[skip:])]
        returns_none = fi.ret == NONE
        if self.is_virtual(fi):  # overridden methods use the joined return type of all family definitions (excluding abstract ones)
            returns_none = self.virtual_sig(fi)[1] == "void"
        if returns_none and not as_stmt:
            from .errors import CompileError as CE
            raise CE(f"the value of method {fi.node.name}, which returns None, cannot be used", e.lineno)
        if fi.kind == "method" and not via_class:
            exprs = [f.value] + list(bound)
            allc = [self.obj_code(f.value, name)] + codes
        else:
            exprs, allc = list(bound), codes
        if fi.kind == "method" and not via_class:
            return self.ordered(exprs, allc, lambda c: self.mcall(fi, c))
        return self.ordered(exprs, allc, lambda c: f"{self.mname(fi)}({', '.join(c)})")

    # ------------------------------------------------------------ operators
    def class_binop_code(self, op, l: str, lt, r: str, rt) -> str:
        fi, _ = self.inf.binop_method(op, lt, rt)
        name = BINOP_DUNDERS[type(op)]
        if isinstance(lt, TClass) and fi is self.inf.classes[lt.name].methods.get(name):
            if isinstance(fi.params[1].ty, TUnion):
                r = self.union_code(r, rt, fi.params[1].ty, fi.node)
            return self.mcall(fi, [l, r])
        if isinstance(fi.params[1].ty, TUnion):
            l = self.union_code(l, lt, fi.params[1].ty, fi.node)
        return self.mcall(fi, [r, l])  # reflected method: right side is self, left side is other

    def class_inplace_code(self, op, lt):
        name = BINOP_DUNDERS.get(type(op))
        return self.inf.classes[lt.name].methods.get("__i" + name[2:]) if name else None

    def class_unary_code(self, op, x: str, t) -> str:
        return self.mcall(self.inf.classes[t.name].methods[UNARY_DUNDERS[type(op)]], [x])

    def class_compare_code(self, op, a: str, at, b: str, bt) -> str | None:
        """Comparison involving a class value; None when the ordinary path (C++ operators) is fine."""
        if isinstance(op, (ast.Is, ast.IsNot)):
            if isinstance(at, TClass) and bt == NONE:
                res = f"({a} == nullptr)"
            elif at == NONE and isinstance(bt, TClass):
                res = f"({b} == nullptr)"
            elif isinstance(at, TClass) and isinstance(bt, TClass):
                res = f"({a}.get() == {b}.get())"
            else:
                return None
            return res if isinstance(op, ast.Is) else f"(!{res})"
        if isinstance(op, (ast.In, ast.NotIn)):
            if isinstance(bt, TClass):
                res = self.mcall(self.inf.dunder(bt, '__contains__'), [b, a])
                return res if isinstance(op, ast.In) else f"(!{res})"
            return None
        name = COMPARE_DUNDERS[type(op)]
        if isinstance(op, (ast.Eq, ast.NotEq)):
            if isinstance(at, TClass) and bt == NONE or at == NONE and isinstance(bt, TClass):
                x = a if isinstance(at, TClass) else b
                return f"({x} {'==' if isinstance(op, ast.Eq) else '!='} nullptr)"
            return None  # use generated operator== / operator!= (pointer comparison without __eq__)
        if isinstance(at, TClass):
            fi = self.inf.dunder(at, name)
            if fi is not None:
                return self.mcall(fi, [a, b])
        opposite = {"__gt__": "__lt__", "__lt__": "__gt__", "__ge__": "__le__", "__le__": "__ge__"}[name]
        fi = self.inf.dunder(bt, opposite) if isinstance(bt, TClass) else None
        if fi is not None:
            return self.mcall(fi, [b, a])
        return None

    def class_truth(self, code: str, t) -> str:
        ci = self.inf.classes[t.name]
        b, n = ci.methods.get("__bool__"), ci.methods.get("__len__")
        if self.called(b):
            return self.mcall(b, [code])
        if self.called(n):
            return f"({self.mcall(n, [code])} != 0)"
        return f"({code} != nullptr)"

    def class_iter_code(self, code: str, t) -> str:
        fi = self.inf.classes[t.name].methods["__iter__"]
        return f"rt::IterList({self.mcall(fi, [code])})"

    # ------------------------------------------------------------ class body
    def st_ClassDef(self, s: ast.ClassDef) -> None:
        ci = self.inf.classes[s.name]
        if ci not in self.live_classes():  # do not emit class-variable assignments for classes not emitted
            if any(not inert_class_value(st.value) for st in ci.body_stmts):
                raise CompileError("expressions in the body of an unused class are not supported", s.lineno)
            return
        saved = self.scope
        self.scope = ci.body_scope
        try:
            self.stmts(ci.body_stmts)
        finally:
            self.scope = saved
