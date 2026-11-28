# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/find_linear_recurrence
import sys

input = sys.stdin.readline


MOD = 998244353

n = int(input())
s = list(map(int, input().split()))

# Berlekamp-Massey 法。C(x) = 1 + C[1] x + ... + C[L] x^L で、sum_j C[j] s[i - j] = 0 を満たす
C = [1]
B = [1]
L = 0
shift = 1
b = 1
for i in range(n):
    d = s[i]
    for j in range(1, L + 1):
        d = (d + C[j] * s[i - j]) % MOD
    if d == 0:
        shift += 1
        continue
    coef = d * pow(b, MOD - 2, MOD) % MOD
    old = C[:]
    needed = len(B) + shift
    if len(C) < needed:
        C = C + [0] * (needed - len(C))
    for j in range(len(B)):
        C[j + shift] = (C[j + shift] - coef * B[j]) % MOD
    if 2 * L <= i:
        L = i + 1 - L
        B = old
        b = d
        shift = 1
    else:
        shift += 1
C = C + [0] * (L + 1 - len(C))
print(L)
print(*[(-C[j]) % MOD for j in range(1, L + 1)])
