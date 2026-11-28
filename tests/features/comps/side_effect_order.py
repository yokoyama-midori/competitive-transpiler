log: list[str] = []


def f(tag, v):
    log.append(tag)
    return v


print([f("e" + str(i), i) for i in range(3)], log)
print([f("a", i) + f("b", i) for i in range(2)], log)
print([i for i in range(4) if f("c", i) > 1], log)
print({f("k" + str(i), i): f("v" + str(i), i * 2) for i in range(2)}, log)
