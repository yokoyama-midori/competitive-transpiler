def add(a, b):
    return a + b


def sub(a, b):
    return a - b


ops = {'+': add, '-': sub}
print(ops['+'](2, 3), ops['-'](5, 1))

fs = [add, sub]
print(fs[0](1, 2), fs[1](4, 1))
