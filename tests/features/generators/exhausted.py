def one():
    yield 1


g = one()
print(next(g))
print(next(g, -1))
print(next(g))
