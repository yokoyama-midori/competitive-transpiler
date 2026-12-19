# Membership (`in` / `not in`) where the container is a union of
# containers and non-containers.
def target(kind):
    if kind == 0:
        return [1, 2, 3]
    if kind == 1:
        return (1, 2, 3)
    if kind == 2:
        return {1, 2, 3}
    if kind == 3:
        return {1: "a", 2: "b"}
    if kind == 4:
        return "abc"
    return 5


for kind in range(6):
    c = target(kind)
    for x in [1, 2, 4, "a", 1.0]:
        try:
            print(kind, repr(x), x in c, x not in c)
        except TypeError as e:
            print(kind, repr(x), type(e).__name__, e)
