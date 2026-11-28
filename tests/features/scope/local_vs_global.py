x = "global x"
y = 1


def f():
    x = "local x"
    y = 2
    return x, y


def g():
    return x, y


def h():
    y = 5
    acc = 0
    for i in range(3):
        acc += i + y
    return acc


print(f(), g(), h(), x, y)
