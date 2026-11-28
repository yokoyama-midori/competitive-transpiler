def squares(n):
    return [i * i for i in range(n)]


def lookup(d, keys):
    return [d[k] for k in keys if k in d]


def flatten(rows):
    return [x for r in rows for x in r]


def transpose(m):
    return [[m[j][i] for j in range(len(m))] for i in range(len(m[0]))]


def count_if(xs, lim):
    return sum([1 for x in xs if x > lim])


print(squares(5), lookup({"a": 1, "b": 2}, ["a", "z", "b"]), flatten([[1], [2, 3], []]))
print(transpose([[1, 2, 3], [4, 5, 6]]), count_if([1, 5, 3, 8], 2))
