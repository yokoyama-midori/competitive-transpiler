# A for loop iterates over the list that the iterable expression evaluated to, even if the name is rebound in the body.
items = [1, 2, 3]
seen = []
for x in items:
    seen.append(x)
    items = [9, 9]
print(seen, items)

data = [1, 2, 3]


def rebind():
    global data
    data = [7, 8]


out = []
for x in data:
    out.append(x)
    rebind()
print(out, data)


def local_loop():
    values = [1, 2, 3]
    total = []
    for v in values:
        total.append(v)
        values = values + [v]
    return total, values


print(local_loop())

grow = [1, 2]
count = 0
for g in grow:
    count += 1
    if count < 5:
        grow.append(g + 10)
print(count, grow)

nested = [[1, 2], [3]]
for row in nested:
    for v in row:
        if v == 1:
            nested = [[100]]
print(nested)
