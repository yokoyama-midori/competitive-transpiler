# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/maximum_independent_set
import sys

input = sys.stdin.readline

n, m = map(int, input().split())
adj = [0] * n
for _ in range(m):
    u, v = map(int, input().split())
    adj[u] |= 1 << v
    adj[v] |= 1 << u

memo = {}


def solve(mask):
    # mask に含まれる頂点の中での、最大独立集合（頂点の集合を、ビット列で返す）
    if mask == 0:
        return 0
    if mask in memo:
        return memo[mask]
    # 次数（mask の中での隣接数）が最大の頂点 v を選ぶ
    best_v = -1
    best_deg = -1
    rest = mask
    while rest:
        low = rest & -rest
        v = low.bit_length() - 1
        rest ^= low
        deg = bin(adj[v] & mask).count("1")
        if deg > best_deg:
            best_deg = deg
            best_v = v
    v = best_v
    if best_deg == 0:
        res = mask
    else:
        without = solve(mask & ~(1 << v))
        with_v = solve(mask & ~(1 << v) & ~adj[v]) | (1 << v)
        res = with_v if bin(with_v).count("1") >= bin(without).count("1") else without
    memo[mask] = res
    return res


result = solve((1 << n) - 1)
vertices = [i for i in range(n) if (result >> i) & 1]
print(len(vertices))
print(*vertices)
