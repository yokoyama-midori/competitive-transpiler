def original(x):
    return x + 1


def replacement(x):
    return x + 100


func = original


def source():
    global func
    func = replacement
    return [1, 2]


items = map(func, source())
print(list(items))
print(func(1))
