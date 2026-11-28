def apply2(fn, a, b):
    return fn(a, b)


print(apply2(lambda x, y: x * 10 + y, 4, 2), apply2(lambda x, y: x - y, 4, 2))
