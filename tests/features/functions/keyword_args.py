def f(a, b, c=0):
    return a * 100 + b * 10 + c


print(f(1, 2), f(1, 2, 3), f(a=1, b=2), f(b=2, a=1), f(1, c=3, b=2), f(c=9, a=1, b=0))


def area(w, h, scale=1.0):
    return w * h * scale


print(area(2, 3), area(h=4, w=5), area(2, 3, scale=0.5))
xs = [1, 2, 3]


def g(lst, k=1):
    return lst[k]


print(g(xs), g(xs, k=2), g(k=0, lst=xs))
