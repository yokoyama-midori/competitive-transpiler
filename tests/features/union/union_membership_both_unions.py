# Membership where both the value and the container are unions.
def value(kind):
    if kind == 0:
        return [1, 2]
    if kind == 1:
        return {1, 2}
    if kind == 2:
        return 2
    if kind == 3:
        return "ab"
    return (1, 2)


def container(kind):
    if kind == 0:
        return [[1, 2], [3, 4]]
    if kind == 1:
        return {1, 2, 3}
    if kind == 2:
        return {1: "a", 2: "b"}
    if kind == 3:
        return "abc"
    return [[5, 6]]


for i in range(5):
    for j in range(5):
        x = value(i)
        c = container(j)
        try:
            print(i, j, x in c, x not in c)
        except TypeError as e:
            print(i, j, type(e).__name__, e)
