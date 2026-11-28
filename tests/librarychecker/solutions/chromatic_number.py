# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/chromatic_number
import sys

input = sys.stdin.readline


MOD = 998244353

n, m = map(int, input().split())
adj = [0] * n
for _ in range(m):
    u, v = map(int, input().split())
    adj[u] |= 1 << v
    adj[v] |= 1 << u

size = 1 << n
# independent[S]: S が独立集合か
independent = [True] * size
for s in range(1, size):
    low = s & -s
    v = low.bit_length() - 1
    rest = s ^ low
    independent[s] = independent[rest] and (adj[v] & rest) == 0
# f[S]: S に含まれる独立集合の数（部分集合についての和）
f = [1 if independent[s] else 0 for s in range(size)]
for i in range(n):
    bit = 1 << i
    for s in range(size):
        if s & bit:
            f[s] += f[s ^ bit]
sign = [1 if (n - bin(s).count("1")) % 2 == 0 else -1 for s in range(size)]
power = [1] * size
answer = n
for k in range(1, n + 1):
    total = 0
    for s in range(size):
        power[s] = power[s] * (f[s] % MOD) % MOD
        total += sign[s] * power[s]
    if total % MOD != 0:
        answer = k
        break
print(answer)
