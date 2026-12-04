def add(x, y):
    print("add", x, y)
    return x + y


left = [1, 2]
right = [10, 20, 30]
it = map(add, left, right)
print("created")
print(next(it))
left.append(3)
print(list(it))
print(next(it, -1))


def twice(x):
    print("twice", x)
    return x * 2


values = [3, 4]
it2 = map(twice, values)
values[0] = 7
print(next(it2))
values.append(5)
print(list(it2))

try:
    a, b = iter([1])
except ValueError:
    print("too few")
