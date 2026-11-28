def inner():
    yield 1
    yield 2


def outer():
    yield 0
    yield from inner()
    yield from [10, 20]
    yield from range(3)
    yield 99




def perms(items):
    if len(items) <= 1:
        yield items[:]
        return
    for i in range(len(items)):
        rest = items[:i] + items[i + 1:]
        for p in perms(rest):
            yield [items[i]] + p


print(list(outer()))
print(list(perms([1, 2, 3])))
