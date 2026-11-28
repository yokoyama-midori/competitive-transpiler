# 評価順序は左から右（C++ では未定義なので、変換側で順序を固定する）
log: list[str] = []


def f(tag, v):
    log.append(tag)
    return v


print(f("a", 1) + f("b", 2) * f("c", 3), log)
print(f("d", 1) < f("e", 2), log)
print([f("x", 1), f("y", 2)], log)
x = [5, 6]
print(x.pop(), x.pop(), x)
y = [1, 2, 3]
y.insert(y.pop(), y.pop())
print(y)
counter = 0


def inc():
    global counter
    counter += 1
    return counter


print(inc(), inc(), counter)
print(inc() - inc())
print(f"{inc()}-{inc()}")
