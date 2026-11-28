def apply1(fn, a):
    return fn(a)


def apply2(fn, a, b):
    return fn(a, b)


print(apply2(max, 3, 9), apply2(min, 3, 9), apply1(abs, -5), apply1(int, 7))
