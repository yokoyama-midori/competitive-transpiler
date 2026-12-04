values = [1, 2]


def transform(x):
    print("transform", x)
    if x == 1:
        values.append(3)
    return x * 10


try:
    a, b = map(transform, values)
except ValueError:
    print("too many")
print(values)


def show(x):
    print("show", x)
    return x + 1


a, b = map(show, [5, 6])
print(a, b)
try:
    a, b = map(show, [7])
except ValueError:
    print("too few")
print(a, b)
