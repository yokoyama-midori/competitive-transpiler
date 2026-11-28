# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/binomial_coefficient_prime_mod
import sys

input = sys.stdin.readline

t, m = map(int, input().split())
queries = []
top = 0
for _ in range(t):
    n, k = map(int, input().split())
    queries.append((n, k))
    if n > top:
        top = n

fact = [1] * (top + 1)
for i in range(1, top + 1):
    fact[i] = fact[i - 1] * i % m
inv_fact = [1] * (top + 1)
inv_fact[top] = pow(fact[top], m - 2, m)
for i in range(top, 0, -1):
    inv_fact[i - 1] = inv_fact[i] * i % m

out = []
for n, k in queries:
    if k > n:
        out.append(0)
    else:
        out.append(fact[n] * inv_fact[k] % m * inv_fact[n - k] % m)
print("\n".join(map(str, out)))
