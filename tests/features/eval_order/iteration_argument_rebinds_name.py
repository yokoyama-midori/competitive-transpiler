items = [1, 2, 3]
calls = [0]


def other():
    global items
    items = [8, 9, 10]
    return [4, 5, 6]


def start():
    global items
    items = [11, 12, 13]
    calls[0] += 1
    return 7


for x, y in zip(items, other()):
    print(x, y)

items = [1, 2, 3]
for index, item in enumerate(items, start()):
    print(index, item)

print(calls[0])
