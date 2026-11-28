# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/prefix_sum_of_binomial_coefficient
import sys

input = sys.stdin.readline


MOD = 998244353

t = int(input())
queries = []
top = 1
for i in range(t):
    n, k = map(int, input().split())
    queries.append((n, k, i))
    if n > top:
        top = n

fact = [1] * (top + 2)
for i in range(1, top + 2):
    fact[i] = fact[i - 1] * i % MOD
inv_fact = [1] * (top + 2)
inv_fact[top + 1] = pow(fact[top + 1], MOD - 2, MOD)
for i in range(top + 1, 0, -1):
    inv_fact[i - 1] = inv_fact[i] * i % MOD
inv2 = (MOD + 1) // 2


def binom(n, k):
    if k < 0 or k > n:
        return 0
    return fact[n] * inv_fact[k] % MOD * inv_fact[n - k] % MOD


# Mo 法。S(n, k) = sum_{i <= k} C(n, i) を、n と k を 1 ずつ動かしながら更新する
block = max(1, int(top / max(1.0, t ** 0.5)))
queries.sort(key=lambda q: (q[0] // block, q[1] if (q[0] // block) % 2 == 0 else -q[1]))
cn = 0
ck = 0
cur = 1  # S(0, 0) = 1
ans = [0] * t
for n, k, idx in queries:
    while cn < n:
        # S(n + 1, k) = 2 S(n, k) - C(n, k)
        cur = (2 * cur - binom(cn, ck)) % MOD
        cn += 1
    while cn > n:
        # S(n - 1, k) = (S(n, k) + C(n - 1, k)) / 2
        cur = (cur + binom(cn - 1, ck)) * inv2 % MOD
        cn -= 1
    while ck < k:
        ck += 1
        cur = (cur + binom(cn, ck)) % MOD
    while ck > k:
        cur = (cur - binom(cn, ck)) % MOD
        ck -= 1
    ans[idx] = cur
print("\n".join(map(str, ans)))
