log = []


def f(tag, v):
    log.append(tag)
    return v


print([f("a", 1), f("b", 2), f("c", 3)], log)
log.clear()
print((f("a", 1), f("b", 2), f("c", 3)), log)
log.clear()
print({f("k1", 1): f("v1", 10), f("k2", 2): f("v2", 20)}, log)
log.clear()
print({f("a", 1), f("b", 2), f("c", 3)}, log)
