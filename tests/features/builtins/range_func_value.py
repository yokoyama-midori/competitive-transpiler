r = range
print(list(r(3)), list(r(2, 5)), list(r(10, 0, -3)))


def f(n, rng=range):
    return list(rng(n))


print(f(4))
print(list(map(range, [2, 3])))
p, q = print, range
p(list(q(2, 4)))
