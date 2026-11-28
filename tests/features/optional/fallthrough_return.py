def positive_root(x):
    if x > 0:
        return x ** 0.5


def classify(n):
    if n < 0:
        return "neg"
    elif n == 0:
        return "zero"


def last_even(xs):
    for x in reversed(xs):
        if x % 2 == 0:
            return x


print(positive_root(4.0), positive_root(-1.0), classify(-3), classify(0), classify(7))
print(last_even([1, 2, 3, 4, 5]), last_even([1, 3]))
