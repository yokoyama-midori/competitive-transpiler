BASE = 10


def add(x, acc=[]):
    acc.append(x)
    return acc


def count(key, seen={}):
    seen[key] = seen.get(key, 0) + 1
    return seen[key]


def mark(x, s=set()):
    s.add(x)
    return len(s)


def scaled(v, k=BASE):
    return v * k


print(add(1), add(2), add(3, []), add(4))
print(count("a"), count("b"), count("a"))
print(mark(1), mark(2), mark(1))
print(scaled(2), scaled(2, 5))
