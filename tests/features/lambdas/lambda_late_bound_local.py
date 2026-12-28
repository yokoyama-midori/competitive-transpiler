def f():
    g = lambda: x
    x = 2
    return g()


print(f())
