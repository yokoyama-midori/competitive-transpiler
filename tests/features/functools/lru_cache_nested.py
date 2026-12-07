from functools import lru_cache, cache


def main():
    calls = []

    @lru_cache(maxsize=None)
    def fib(n):
        calls.append(n)
        if n < 2:
            return n
        return fib(n - 1) + fib(n - 2)

    @cache
    def total(s, k=1):
        if not s:
            return 0
        return k + total(s[1:], k)

    @lru_cache(None)
    def even(n):
        return True if n == 0 else odd(n - 1)

    @lru_cache(None)
    def odd(n):
        return False if n == 0 else even(n - 1)

    print(fib(60), fib(60), len(calls))
    print(total("abc"), total("abc", 2))
    print(even(100), odd(100))


main()
