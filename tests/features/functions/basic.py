# 関数。引数と戻り値の型は、呼び出しと return から推論される
def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


def gcd(a, b):
    while b:
        a, b = b, a % b
    return a


def avg(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def swap_pair(a, b):
    return b, a


def is_even(n):
    return n % 2 == 0


def greet(name):
    return "hello, " + name + "!"


def noop():
    pass


def count_down(n):
    while n > 0:
        print(n, end=" ")
        n -= 1
    print()


def is_odd(n):
    if n == 0:
        return False
    return is_even2(n - 1)


def is_even2(n):
    if n == 0:
        return True
    return is_odd(n - 1)


print(fib(20), gcd(48, 18), avg([1.0, 2.0, 4.5]))
p, q = swap_pair(1, "x")
print(p, q)
print(is_even(4), is_even(7), greet("py"))
noop()
count_down(3)
print(is_odd(7), is_even2(10))
