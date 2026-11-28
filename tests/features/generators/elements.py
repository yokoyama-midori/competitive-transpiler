def strs():
    yield "a"
    yield "bc"


def lists(n):
    for i in range(n):
        yield [i] * (i + 1)


def floats():
    yield 1.5
    yield 2.5


def tuples():
    yield 1, "x"
    yield 2, "y"


print(list(strs()), "".join(strs()))
for row in lists(3):
    print(row)
print(list(floats()))
for k, s in tuples():
    print(k, s)
print(sorted(set(strs())), sorted(tuples()))
