def show(**kw):
    for k in sorted(kw):
        print(k, kw[k])
    return len(kw)


def mixed(a, b=1, **extra):
    return a + b + sum(extra.values())


print(show(), show(x=1), show(b=2, a=1))
print(mixed(1), mixed(1, b=2), mixed(1, z=5, y=6))
