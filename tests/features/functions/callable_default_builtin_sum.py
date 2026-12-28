# A builtin used as a default value whose function signature is fixed by
# calls at other sites: sum accepts an iterable and an optional start.
class SWAG:
    def __init__(self, func=sum, ele=0):
        self.func = func
        self.ele = ele

    def combine(self, x, y):
        return self.func(x, y)


def gcd(x, y):
    while y:
        x, y = y, x % y
    return x


s = SWAG(gcd)
print(s.combine(12, 18))
print(s.combine(0, 5))


def apply(func, values, start):
    return func(values, start)


print(apply(sum, [1, 2, 3], 10))

# Selecting the default sum with an int is a runtime TypeError.
default = SWAG()
print(default.combine(1, 2))
