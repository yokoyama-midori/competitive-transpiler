def add(a, b):
    return a + b


def mul(a, b):
    return a * b


def pick(flag):
    return add if flag else mul


for flag in (True, False):
    op = pick(flag)
    print(op(4, 5))
