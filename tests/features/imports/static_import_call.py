reader = __import__("sys").stdin.readline
print(repr(reader()), repr(reader()))
print(__import__("math").gcd(84, 30))
print(__import__("bisect").bisect_left([1, 3, 5], 4))


def calculate(n):
    gcd = __import__("math").gcd
    return gcd(n, 18) + __import__("math").floor(2.5)


print(calculate(24))
