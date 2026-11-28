def mutate(xs):
    xs.append(0)
    xs[0] = -1


def rebind(xs):
    xs = [7, 7]
    xs.append(1)
    return xs


a = [1, 2]
mutate(a)
print(a)
print(rebind(a), a)
