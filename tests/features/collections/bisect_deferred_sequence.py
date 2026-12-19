import bisect
from collections import deque


def search(xs):
    return bisect.bisect_left(xs, 3), bisect.bisect_right(xs, 3)


def insert(xs):
    bisect.insort(xs, 3)
    return list(xs)


def keys():
    return (1, 3, 3, 4)


def queue():
    return deque([1, 4])


print(search(keys()))
print(insert(queue()))
