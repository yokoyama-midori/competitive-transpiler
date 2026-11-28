def first_negative(xs):
    for x in xs:
        if x < 0:
            return x
    return 0


def find(xs, target):
    for i in range(len(xs)):
        if xs[i] == target:
            return i
    return -1


def classify(n):
    if n < 0:
        return "neg"
    if n == 0:
        return "zero"
    return "pos"


def pair(a, b):
    return a, b


def swap(a, b):
    return b, a


def evens(xs):
    out = []
    for x in xs:
        if x % 2 == 0:
            out.append(x)
    return out


def counts(s):
    d = {}
    for c in s:
        d[c] = d.get(c, 0) + 1
    return d


def uniq(xs):
    seen = set()
    for x in xs:
        seen.add(x)
    return seen


def nested_loops(n):
    for i in range(n):
        for j in range(n):
            if i * j > 6:
                return i, j
    return -1, -1


def ratio(a, b):
    return a / b


def always_true():
    return True


def early(n):
    if n > 5:
        return "big"
    for i in range(n):
        if i == 3:
            return "found three"
    return "small"


print(first_negative([3, 1, -4, 1, -5]), first_negative([1, 2]), find([5, 6, 7], 7), find([5, 6], 9))
print(classify(-1), classify(0), classify(5), pair(1, "a"), swap(1, 2), evens([1, 2, 3, 4, 6]))
print(counts("hello"), sorted(uniq([3, 1, 3, 2, 1])), nested_loops(5), nested_loops(2), ratio(7, 2), always_true())
print(early(10), early(5), early(2))
