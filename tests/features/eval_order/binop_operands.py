log = []


def f(tag, v):
    log.append(tag)
    return v


x = f("l", 1) + f("r", 2) * f("m", 3)
print(x, log)
y = f("p", 10) - f("q", 3) - f("s", 2)
print(y, log)
