def f():
    t = 1
    t = t + 1
    r = t
    t = "s"
    return str(r) + t


def g():
    t = [1]
    t.append(2)
    return t


print(f(), g())
