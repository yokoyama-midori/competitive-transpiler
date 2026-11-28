from functools import lru_cache


def f_g(h=[]):
    h.append(1)
    return len(h)


def f(g_h=[]):
    g_h.append(2)
    return len(g_h)


print(f_g(), f(), f_g(), f())

__memo_fib = 5
__raw_fib = "user"


@lru_cache(maxsize=None)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


print(fib(30), __memo_fib, __raw_fib)


@lru_cache(maxsize=None)
def clash(__k, __r):
    return __k * 10 + __r


print(clash(1, 2), clash(1, 2), clash(3, 4))
try:
    1 / 0
except ZeroDivisionError as e_exc:
    print("first", e_exc)
try:
    int("x")
except ValueError as e:
    e_exc1 = str(e)
    print("second", e_exc1)
