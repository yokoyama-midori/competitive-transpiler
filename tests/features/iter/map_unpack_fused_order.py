def original(x):
    return x + 1


def replacement(x):
    return x + 100


func = original


def source():
    global func
    func = replacement
    return [1, 2]


a, b = map(func, source())
print(a, b)
print(func(1))
