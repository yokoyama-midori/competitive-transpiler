def fact(n):
    if n <= 1:
        return 1
    return n * fact(n - 1)


def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


def gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a % b)


def power(b, e):
    if e == 0:
        return 1
    half = power(b, e // 2)
    if e % 2:
        return half * half * b
    return half * half


def digit_sum(n):
    if n < 10:
        return n
    return n % 10 + digit_sum(n // 10)


def hanoi(n):
    if n == 0:
        return 0
    return 2 * hanoi(n - 1) + 1


def ackermann(m, n):
    if m == 0:
        return n + 1
    if n == 0:
        return ackermann(m - 1, 1)
    return ackermann(m - 1, ackermann(m, n - 1))


def is_even(n):
    if n == 0:
        return True
    return is_odd(n - 1)


def is_odd(n):
    if n == 0:
        return False
    return is_even(n - 1)


def depth(n):
    if n == 0:
        return 0
    return 1 + depth(n - 1)


def collatz(n, steps):
    if n == 1:
        return steps
    if n % 2 == 0:
        return collatz(n // 2, steps + 1)
    return collatz(3 * n + 1, steps + 1)


def list_sum(xs):
    if len(xs) == 0:
        return 0
    return xs[0] + list_sum(xs[1:])


print([fact(i) for i in range(10)], fib(20), gcd(48, 18), gcd(17, 5), gcd(0, 5))
print(power(2, 10), power(3, 13), digit_sum(98765), hanoi(10), ackermann(2, 3), ackermann(3, 3))
print(is_even(10), is_odd(7), is_even(7), depth(900), collatz(27, 0), list_sum([1, 2, 3, 4]))
