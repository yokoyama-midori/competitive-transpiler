# list / dict / set は参照として関数に渡る。型は関数の中の使われ方から決まる
def fill(xs, n):
    for i in range(n):
        xs.append(i)


a = []
fill(a, 3)
print(a)


def put(d, k, v):
    d[k] = v


m = {}
put(m, "a", 1)
put(m, "b", 2)
print(m)


def mark(s, x):
    s.add(x)


seen = set()
mark(seen, 7)
mark(seen, 7)
mark(seen, 8)
print(sorted(seen))


def count_words(words):
    counts = {}
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    return counts


print(count_words(["a", "b", "a", "c", "a"]))


def invert(d):
    out = {}
    for k, v in d.items():
        out[v] = k
    return out


print(invert({"x": 1, "y": 2}))
