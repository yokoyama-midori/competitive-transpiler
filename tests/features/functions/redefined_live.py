def scale(x):
    return x * 2


first = scale(5)


def scale(x):
    return x + 100


second = scale(5)


def run(n):
    return scale(n) - 1


print(first, second, run(3))


def scale(x):
    return x * x


print(scale(4), run(3))
