"""Resolution result for what a call (`Call` node) invokes.

Type inference and code generation both branch on the same `Infer.resolve_call` result. Keeping the decision
conditions (class name, standard library, user function, builtin, method) in one place prevents one side from
changing without the other.
"""

from __future__ import annotations

from dataclasses import dataclass

# call kinds
CLASS = "class"            # call of a class name (instance creation). ref is ClassInfo
NATIVE = "native"          # standard-library function. ref is a path such as "math.sqrt"
OPEN_STDIN = "open_stdin"  # a call opening stdin, such as open(0)
USER = "user"              # function defined with def. ref is FuncInfo
BUILTIN = "builtin"        # builtin function. ref is the function name
METHOD = "method"          # method call (obj.f(...))
VALUE = "value"            # call of a function held in a variable or parameter (op(a, b))
SUPER = "super"            # super().method(...). ref is the method name
EXCEPTION = "exception"    # creation of a built-in exception (ValueError("msg")). ref is the exception type name


@dataclass(frozen=True)
class CallTarget:
    kind: str
    ref: object = None
