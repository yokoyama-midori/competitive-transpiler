# ジェネレータ式は、要素が取り出されるたびに 1 つずつ計算される（最初の反復対象だけは、作った時点で評価される）


def f(i):
    print("f", i)
    return i


for a, b in zip((f(i) for i in range(3)), [10, 20]):
    print(a, b)

g = (f(i) for i in range(3))
print("made")
print(sum(g))


def src(tag):
    print("src", tag)
    return [1, 2]


k = (x + 1 for x in src("k"))
print("after k")
print(list(k))

data = [1, 2, 3]
for v in (data[i] for i in range(3)):
    data[2] = 100
    print(v)

total = 0
for n, v in enumerate(f(i) * 2 for i in range(2)):
    print("body", n, v)
    total += v
print(total)


def run():
    h = (f(i) + 1 for i in range(2))
    print("made in function")
    first = next(h)
    print("first", first)
    return list(h)


print(run())


def consume(it):
    print("consume")
    return [x for x in it]


print(consume(f(i) for i in range(2)))
