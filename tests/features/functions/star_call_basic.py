def f(a, b):
    return a * 10 + b


def total(*xs):
    return sum(xs)


def outer(*args):
    return f(*args)


lst = [3, 4]
tup = (5, 6)
print(f(*lst), f(*tup), f(1, *[2]), f(*(7, 8)))
print(total(*lst), total(1, *lst), total(*tup))
print(outer(2, 9))
