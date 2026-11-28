# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/primality_test
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

q = int(input())
out = []
BASES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]


def is_prime(n):
    if n < 2:
        return False
    for p in BASES:
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in BASES:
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


for _ in range(q):
    n = int(input())
    out.append("Yes" if is_prime(n) else "No")
print("\n".join(out))
