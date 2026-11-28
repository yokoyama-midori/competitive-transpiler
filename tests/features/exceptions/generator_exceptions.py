def gen():
    yield 1
    raise ValueError("from generator")


def consume():
    out = []
    try:
        for x in gen():
            out.append(x)
    except ValueError as e:
        print("error:", e)
    return out


print(consume())
g = gen()
print(next(g))
try:
    next(g)
except ValueError as e:
    print("caught", e)
try:
    next(g)
except StopIteration:
    print("finished")
