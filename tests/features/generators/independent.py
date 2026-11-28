def counter(start):
    n = start
    while True:
        yield n
        n += 1


def take(g, k):
    out = []
    for _ in range(k):
        out.append(next(g))
    return out


a = counter(0)
b = counter(100)
print(next(a), next(b), next(a), next(b), next(a))
print(take(a, 3), take(b, 2))
print(list(zip(counter(1), "xyz")))
for i, v in enumerate(counter(5)):
    if i == 3:
        break
    print(i, v)
it = counter(7)
print(next(it), next(it, -1))
