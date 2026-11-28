def a():
    return 1


def b():
    return [a(), a()]


def c():
    return {"k": b()}


print(c())
