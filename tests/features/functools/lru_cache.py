import functools
from functools import lru_cache, cache


@lru_cache(maxsize=None)
def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


@lru_cache
def paths(r, c):
    if r == 0 or c == 0:
        return 1
    return paths(r - 1, c) + paths(r, c - 1)


@functools.lru_cache(maxsize=1000)
def count(s, k=1):
    if not s:
        return 0
    return k + count(s[1:], k)


@cache
def tri(n):
    return 0 if n == 0 else n + tri(n - 1)


@functools.cache
def comb(n, k):
    if k == 0 or k == n:
        return 1
    return comb(n - 1, k - 1) + comb(n - 1, k)


calls = []


@lru_cache(None)
def noisy(x):
    calls.append(x)
    return x * x


print(fib(80), paths(10, 10), count("hello"), count("abc", 5), tri(100), comb(40, 20))
print(noisy(3), noisy(3), noisy(4), noisy(3), calls)
