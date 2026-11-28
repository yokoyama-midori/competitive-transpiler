log = []


def f(tag, v):
    log.append(tag)
    return v


print(f("a", 1) < f("b", 2) < f("c", 3), log)
log.clear()
print(f("a", 3) < f("b", 2) < f("c", 5), log)
log.clear()
print(f("a", 1) <= f("b", 1) == f("c", 1) != f("d", 2), log)
