def apply(fn, x):
    return fn(x)


def inc(x):
    return x + 1


def dbl(x):
    return x * 2


print(apply(inc, 1), apply(dbl, 5), apply(inc, apply(dbl, 3)))
