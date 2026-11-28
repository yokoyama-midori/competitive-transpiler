from functools import reduce
import functools

xs = [1, 2, 3, 4, 5]
print(reduce(lambda a, b: a * b, xs), reduce(lambda a, b: a + b, xs, 100))
print(functools.reduce(lambda a, b: a if a > b else b, [3, 9, 2]))
print(reduce(lambda a, b: a * b, range(1, 6)), reduce(lambda a, b: a + len(b), ["ab", "c", "def"], 0))
print(reduce(lambda a, b: a + [b * 2], xs, [0]))
print(reduce(lambda a, b: a + b, ["x", "y", "z"]), reduce(lambda a, b: a + b, [1.5, 2.5]))


def gcd2(a, b):
    return a if b == 0 else gcd2(b, a % b)


print(reduce(gcd2, [12, 18, 24]))
