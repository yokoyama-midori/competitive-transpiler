debug = lambda x: x + 1
debug = lambda x: x * 10


def debug(x):
    return x - 1


f = lambda x: x + 1
print(f(1))
f = lambda x: x * 3
print(f(2))


def use(n):
    return f(n) + debug(n)


print(use(5))
f = lambda x: x - 1
print(use(5))
