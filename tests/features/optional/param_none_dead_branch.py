def total(a, v=None):
    if v is not None:
        for i in range(len(a)):
            a[i] = v[i]
    return sum(a)


def label(x, name=None):
    if name is None:
        return "item" + str(x)
    return name.upper() + str(x)


print(total([1, 2, 3]), total([4, 5]))
print(label(1), label(2))
