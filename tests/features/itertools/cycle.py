from itertools import cycle, islice

print(list(islice(cycle([1, 2, 3]), 8)))
print(list(islice(cycle("ab"), 5)))
print(list(islice(cycle([]), 3)))
print(list(islice(cycle([4]), 3)))
c = cycle([7, 8])
print(next(c), next(c), next(c), next(c))
print(list(zip(cycle([10, 20]), "abcde")))


def source():
    print("source start")
    yield 1
    print("source second")
    yield 2
    print("source end")


c = cycle(source())
print("cycle created")
print(next(c))
print(next(c))
print(next(c))
print(next(c))
print(list(islice(c, 2)))
print(list(islice(cycle(range(3)), 7)))
print(list(islice(cycle((1, 2)), 5)))
