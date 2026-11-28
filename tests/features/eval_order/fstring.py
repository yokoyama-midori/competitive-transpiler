log = []


def f(tag, v):
    log.append(tag)
    return v


print(f"{f('a', 1)}-{f('b', 2)}-{f('c', 3)}", log)
