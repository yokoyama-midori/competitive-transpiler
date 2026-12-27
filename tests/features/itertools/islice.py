from itertools import count, islice

data = [0, 1, 2, 3, 4, 5]
print(list(islice(data, 3)))
print(list(islice(data, 1, 4)))
print(list(islice(data, 1, 6, 2)))
print(list(islice(data, None)))
print(list(islice(data, 2, None)))
print(list(islice(data, None, 3)))
print(list(islice(data, None, 6, 2)))
print(list(islice(data, 0, 0)), list(islice(data, 5, 2)))
print(list(islice([], 3)))
print(list(islice(count(), 5)))
print(list(islice(count(1), 2, 9, 2)))
it = iter(range(6))
print(list(islice(it, 3)), list(islice(it, 3)))
print(list(islice("abcdef", 1, 5, 2)))
print(list(islice(range(10), 2, 8, 3)))
print(list(islice(iter(data), 4)))

it = iter(range(10))
print(list(islice(it, 0, 4, 5)), next(it))
it = iter(range(10))
print(list(islice(it, 0, 4, 3)), next(it))
it = iter(range(10))
print(list(islice(it, 2, 5, 10)), next(it))
it = iter(range(10))
print(list(islice(it, 5, 2)), next(it))
it = iter(range(10))
print(list(islice(it, 0, 4, 1)), next(it))


def source():
    print("source 0")
    yield 0
    print("source 1")
    yield 1
    print("source 2")
    yield 2
    print("source 3")
    yield 3
    print("source end")


print("start")
print(list(islice(source(), 1, 3)))


def numbered():
    for i in range(10):
        print("pull", i)
        yield i


print(list(islice(numbered(), 5, 2)))
