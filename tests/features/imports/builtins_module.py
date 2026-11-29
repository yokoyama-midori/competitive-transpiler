import builtins
import builtins as original
from builtins import print as builtin_print
from builtins import len as builtin_len

def print(value):
    builtin_print("shadowed", value)

def forward(*values):
    builtins.print(*values, sep=":", file=None)

print("print")
forward("original", 42)
builtin_print(original.int("17"), builtin_len([1, 2]),
              original.sorted([3, 1, 2]))
builtin_print(list(map(original.int, ["1", "2"])))

def read_numbers(convert=original.int):
    return list(map(convert, ["3", "4"]))

builtin_print(read_numbers())
