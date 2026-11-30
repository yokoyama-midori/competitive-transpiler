# An augmented assignment on a subscript evaluates the target list once, before the right-hand side.
# If the right-hand side rebinds the name, the store still goes to the original list.
a = [1, 2, 3]


def rebind_global():
    global a
    a = [10, 20, 30]
    return 5


old = a
a[0] += rebind_global()
print(old, a, old is a)

b = [1, 2, 3]
old_b = b
b[1] += (b := [100, 200, 300])[2]
print(old_b, b)


def with_walrus():
    c = [1, 2, 3]
    old_c = c
    c[1] += (c := [100, 200, 300])[2]
    return old_c, c


print(with_walrus())


def with_closure():
    lst = [1, 2, 3]

    def rebind():
        nonlocal lst
        lst = [0, 0, 0]
        return 1

    old_lst = lst
    lst[0] += rebind()
    return old_lst, lst


print(with_closure())

d = [[1, 2], [3, 4]]
d[0][1] += (d := [[9, 9], [9, 9]])[1][0]
print(d)

e = [5, 6, 7]
e[0] += len(e)
e[2] -= e[0] * 2
e[1] *= e[2] + 1
print(e)
