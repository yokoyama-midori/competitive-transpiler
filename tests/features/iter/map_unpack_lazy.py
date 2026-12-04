def show(x):
    print("map", x)
    return x * 2


m = map(show, [1, 2, 3, 4])
print("created")
print(next(m))
print("after first")
print(next(m))
print(list(m))


def values():
    for x in range(5):
        print("yield", x)
        yield x


it = values()
try:
    a, b = it
except ValueError:
    print("too many")
print(next(it))

m2 = map(show, [5, 6])
a, b = m2
print(a, b)
