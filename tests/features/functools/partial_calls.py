import sys
from functools import partial


def power(base, exp, mod=1000):
    return pow(base, exp, mod)


square = partial(power, exp=2)
cube = partial(power, exp=3, mod=97)
print(square(7), square(7, mod=10), cube(5), cube(5, exp=2))

printa = partial(print, sep="\n")
printa(1, 2, 3)
printa(*[4, 5])
printa("x", end="!\n")

debug = partial(print, file=sys.stderr)
debug("to stderr")
debug("a", "b", sep="-")

add3 = partial(max, 3)
print(add3(1), add3(9))

base = 10
p = partial(power, base)
base = 99
print(p(2), p(3, mod=7), base)

vals = [1, 2, 3]
total = partial(sum, vals)
vals.append(4)
print(total(), total(10))


def work(n):
    scale = partial(power, exp=n)
    return [scale(i) for i in range(4)]


print(work(2), work(3))
