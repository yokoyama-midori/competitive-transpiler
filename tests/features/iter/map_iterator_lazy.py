def source():
    print("started")
    yield "1"
    print("continued")
    yield "2"
    print("finished")


items = source()
m = map(int, items)
print("created")
print(next(m))
print("between")
print(next(m))
print(next(m, -1))


def numbers():
    i = 0
    while True:
        print("yield", i)
        yield i
        i += 1


def add(a, b):
    print("add", a, b)
    return a + b


nums = numbers()
mixed = map(add, nums, [10, 20])
print("mixed created")
print(next(mixed))
print(next(mixed))
print(next(mixed, -1))
print(next(nums))

values = [5, 6]
nums2 = numbers()
mixed2 = map(add, values, nums2)
values[0] = 9
print(next(mixed2))
print(next(nums2))
