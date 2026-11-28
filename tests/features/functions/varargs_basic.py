def total(*xs):
    s = 0
    for x in xs:
        s += x
    return s


def describe(*args):
    return len(args), args


def first_or(default, *rest):
    return rest[0] if rest else default


print(total(), total(1), total(1, 2, 3))
print(describe(), describe(5), describe(1, 2))
print(first_or(0), first_or(0, 7, 8))
