def naturals():
    n = 1
    while True:
        yield n
        n += 1


def fib():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


for n in naturals():
    if n > 5:
        break
    print(n)
f = fib()
print([next(f) for _ in range(12)])
total = 0
for v in fib():
    if v > 1000:
        break
    total += v
print(total)
print(next(naturals()), next(naturals()))
