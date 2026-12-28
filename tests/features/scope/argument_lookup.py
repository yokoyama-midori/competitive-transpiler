def gcd(x, y):
    if x is None or y is None:
        return 0
    return x + y


def choose(flag):
    return 6 if flag else None


print(gcd(choose(True), 4), gcd(choose(False), 3))
print(gcd(choose(True), choose(False)))
