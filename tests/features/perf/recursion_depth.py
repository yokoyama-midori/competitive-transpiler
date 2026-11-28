def depth(n):
    if n == 0:
        return 0
    return 1 + depth(n - 1)


print(depth(900))


def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


print(fib(30))
