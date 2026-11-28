log = []


def f(tag, v):
    log.append(tag)
    return v


def g(a, b, c):
    return a * 100 + b * 10 + c


print(g(f("a", 1), f("b", 2), f("c", 3)), log)
