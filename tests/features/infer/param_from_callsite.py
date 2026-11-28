def f(xs):
    return xs[0]


def g(d):
    return d["k"]


print(f([1, 2]), g({"k": "v"}))
