# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/tetration_mod
import sys

input = sys.stdin.readline

def phi(n):
    result = n
    p = 2
    while p * p <= n:
        if n % p == 0:
            while n % p == 0:
                n //= p
            result -= result // p
        p += 1
    if n > 1:
        result -= result // n
    return result


def mm(x, m):
    # x < m ならそのまま。x >= m なら、x を m で割った余りに m を足した値（「m 以上である」ことを、値に残す）
    return x if x < m else x % m + m


def power(a, e, m):
    result = 1
    base = mm(a, m)
    while e > 0:
        if e & 1:
            result = mm(result * base, m)
        base = mm(base * base, m)
        e >>= 1
    return result


def tet(a, b, m):
    # a ↑↑ b を、mm の形（m 以上かどうかを残した形）で返す
    if b == 0:
        return mm(1, m)
    if a == 0:
        return mm(0 if b % 2 == 1 else 1, m)
    if a == 1 or m == 1:
        return mm(1, m)
    p = phi(m)
    e = tet(a, b - 1, p)
    return power(a, e, m)


t = int(input())
out = []
for _ in range(t):
    a, b, m = map(int, input().split())
    out.append(tet(a, b, m) % m)
print("\n".join(map(str, out)))
