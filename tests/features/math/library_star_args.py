# Starred arguments to library functions expand like Python calls, including
# variadic math functions, with each expression evaluated once in order.
import math


def read_list(text):
    print("read", text)
    return [int(c) for c in text.split()]


def clear(values):
    values.clear()
    return 5


calls = []


def make():
    calls.append(1)
    return [6, 8]


point_calls = []


def make_point():
    point_calls.append(1)
    return (3, 4)


def prefix():
    print("prefix")
    return 1


def coords():
    print("coords")
    return [3, 4]


xs = [3, 4]
print(math.hypot(*xs))
print(math.hypot(1, *xs))
print(math.hypot(*map(float, "3 4".split())))
print(math.hypot(*[i + 1 for i in range(3)]))
print(math.hypot(*()))
print(math.hypot(*(3, 4)))
print(math.hypot(*tuple([3, 4])))
print(math.hypot(*[]))
print(math.hypot(*read_list("6 8")))
print(math.hypot(*make()), len(calls))
print(math.hypot(*make_point()), len(point_calls))
print(math.hypot(prefix(), *coords()))
values = [3, 4]
print(math.hypot(clear(values), *values), values)
it = iter([7, 24])
print(math.hypot(*it))
print(math.hypot(*(x for x in [9, 12])))

print(math.gcd(*[12, 18, 30]), math.gcd(6, *[8, 10]))
print(math.gcd(*[True, False, True]))
print(math.lcm(*[4, 6]), math.lcm(3, *[4, 5]))
print(math.gcd(*[]), math.lcm(*[]))
