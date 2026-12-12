# Tuple assignment of lambdas (a, b = lambda: 1, lambda: 2): the unread lambda is removed
a, b = lambda: 1, lambda: 2
print(a())
c, d = lambda x: x + 1, lambda x: x * 2
print(c(1), d(2))
