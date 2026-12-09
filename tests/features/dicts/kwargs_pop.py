# Keyword-only defaults through **kwargs.pop.
import sys


def pair(**kwargs):
    return kwargs.pop("x", 1), kwargs.pop("y", "z")


def output(*args, **kwargs):
    sep, file = kwargs.pop("sep", " "), kwargs.pop("file", sys.stdout)
    at_start = True
    for x in args:
        if not at_start:
            file.write(sep)
        file.write(str(x))
        at_start = False
    file.write(kwargs.pop("end", "\n"))
    if kwargs.pop("flush", False):
        file.flush()


print(pair())
print(pair(x=2, y="w"))
output(1, 2)
output("a", "b", sep="-", end="!\n")
