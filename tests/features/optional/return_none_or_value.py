def find(xs, target):
    for i, x in enumerate(xs):
        if x == target:
            return i
    return None


def safe_div(a, b):
    if b == 0:
        return None
    return a // b


def first_pair(xs):
    for a in xs:
        for b in xs:
            if a < b and a + b == 7:
                return (a, b)
    return None


def label(n):
    if n < 0:
        return None
    return "n" + str(n)


print(find([4, 5, 6], 5), find([4, 5, 6], 9), safe_div(7, 2), safe_div(7, 0))
r = find([1, 2, 3], 3)
print(r is None, r is not None, r + 10 if r is not None else -1)
print(first_pair([1, 2, 3, 5, 6]), first_pair([1, 1]), label(3), label(-1))
p = first_pair([2, 5])
if p is not None:
    a, b = p
    print(a, b, p[0] + p[1])
for q in [safe_div(9, 3), safe_div(1, 0)]:
    print(q)
