def a():
    return b() + 1


def b():
    return c() + 1


def c():
    return 1


def unused():
    return "never called"


def helper(x):
    return x * 2


def apply_twice(x):
    return helper(helper(x))


print(a(), apply_twice(3))
print(helper(1) + helper(2) + helper(3))
