def minmax(xs):
    return min(xs), max(xs)


def quot_rem(a, b):
    return a // b, a % b


def stats(xs):
    total = sum(xs)
    return total, total / len(xs), len(xs)


def split_name(full):
    parts = full.split()
    return parts[0], parts[-1], len(parts)


def pair_lists(n):
    return [i for i in range(n)], [i * i for i in range(n)]


def make_point(x, y):
    return (x, y)


lo, hi = minmax([3, 1, 4, 1, 5])
q, r = quot_rem(17, 5)
total, mean, count = stats([1, 2, 3, 4])
first, last, n = split_name("Ada Lovelace King")
evens, squares = pair_lists(4)
p = make_point(3, 4)
print(lo, hi, q, r, total, mean, count, first, last, n, evens, squares, p, p[0] + p[1])
print(minmax([7]), quot_rem(-17, 5), stats([2]))
