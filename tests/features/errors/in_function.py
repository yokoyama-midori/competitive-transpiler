def inner(a, i):
    return a[i]


def outer(a):
    return inner(a, 10) + 1


print("calling")
print(outer([1, 2, 3]))
