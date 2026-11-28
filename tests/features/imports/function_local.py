def smallest(xs):
    import heapq
    heapq.heapify(xs)
    return heapq.heappop(xs)


def window(n):
    from collections import deque
    d = deque(range(n))
    d.rotate(1)
    return list(d)


def root(x):
    import math as m
    return m.sqrt(x)


def again(xs):
    import heapq
    heapq.heapify(xs)
    heapq.heappop(xs)
    return heapq.heappop(xs)


class Box:
    def total(self, xs):
        import itertools
        return list(itertools.accumulate(xs))


if root(4) == 2.0:
    import bisect
    pos = bisect.bisect_left([1, 3, 5], 4)

print(smallest([5, 2, 9]), window(4), root(16), again([4, 3, 2, 1]), Box().total([1, 2, 3]), pos)
