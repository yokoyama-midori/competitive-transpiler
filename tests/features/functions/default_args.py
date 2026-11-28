def f(a, b=10, c=-1):
    return a * 100 + b * 10 + c


def g(x, scale=2.5, name="n", flag=True, t=(1, 2), big=10**6):
    return f"{name} {x * scale} {flag} {t} {big}"


print(f(1), f(1, 2), f(1, 2, 3))
print(g(2), g(2, 1.0), g(2, 1.0, "m", False, (3, 4), 5))


def h(n, mod=10**9 + 7):
    return pow(n, 3, mod)


print(h(12345), h(12345, 1000))


def inc(x, d=1):
    return x + d


print(inc(inc(inc(0)), 5))
total = 0
for i in range(5):
    total += inc(i, d=i)
print(total)
