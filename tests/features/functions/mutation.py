def append_to(xs, v):
    xs.append(v)


def rebind(xs):
    xs = [99]
    return xs


def modify_dict(d):
    d["new"] = 1
    d["a"] += 10


def modify_set(s):
    s.add(100)
    s.discard(1)


def grow(xs, n):
    for i in range(n):
        xs.append(i * i)


def clear_all(xs):
    xs.clear()


def sort_in_place(xs):
    xs.sort()


def reverse_copy(xs):
    ys = xs.copy()
    ys.reverse()
    return ys


def swap_first_last(xs):
    xs[0], xs[-1] = xs[-1], xs[0]


a = [1, 2]
append_to(a, 3)
print(a)
b = rebind(a)
print(a, b)
d = {"a": 1}
modify_dict(d)
print(d)
s = {1, 2}
modify_set(s)
print(sorted(s))
g: list[int] = []
grow(g, 5)
print(g)
c = [3, 1, 2]
sort_in_place(c)
print(c, reverse_copy(c), c)
swap_first_last(c)
print(c)
clear_all(c)
print(c, len(c))
m = [[1], [2]]
append_to(m[0], 5)
print(m)
