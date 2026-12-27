# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/primitive_root
# Transpiler option: --bigint
import sys

input = sys.stdin.readline


import random
random.seed(0)
from math import gcd

q = int(input())


def is_prime(n):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def pollard(n):
    if n % 2 == 0:
        return 2
    while True:
        c = random.randint(1, n - 1)
        x = random.randint(0, n - 1)
        y = x
        d = 1
        while d == 1:
            x = (x * x + c) % n
            y = (y * y + c) % n
            y = (y * y + c) % n
            d = gcd(abs(x - y), n)
        if d != n:
            return d


def factor(n, out):
    if n == 1:
        return
    if is_prime(n):
        out.append(n)
        return
    d = pollard(n)
    factor(d, out)
    factor(n // d, out)


res = []
for _ in range(q):
    p = int(input())
    if p == 2:
        res.append(1)
        continue
    primes = []
    factor(p - 1, primes)
    primes = sorted(set(primes))
    g = 2
    while True:
        if all(pow(g, (p - 1) // f, p) != 1 for f in primes):
            break
        g += 1
    res.append(g)
print("\n".join(map(str, res)))
