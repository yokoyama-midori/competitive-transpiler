# Membership with union containers of other iterable types: classes with
# __contains__, bytes, range, and deque.
from collections import deque


class Box:
    def __init__(self, xs):
        self.xs = xs

    def __contains__(self, x):
        return x in self.xs


def container(k):
    if k == 0:
        return Box([1, 2])
    if k == 1:
        return [1, 2]
    if k == 2:
        return b"abc"
    if k == 3:
        return range(3)
    if k == 4:
        return deque([1, 2])
    return 5


for k in range(6):
    c = container(k)
    for x in [1, "a", b"a", 2.0]:
        try:
            print(k, repr(x), x in c, x not in c)
        except TypeError as e:
            print(k, repr(x), type(e).__name__, e)
