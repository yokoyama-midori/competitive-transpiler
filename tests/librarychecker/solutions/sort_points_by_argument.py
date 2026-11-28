# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/sort_points_by_argument
import sys
from functools import cmp_to_key

input = sys.stdin.readline


def half(x, y):
    # 偏角の範囲を 4 つに分ける。原点は、偏角 0 として扱う
    if y < 0:
        return 0
    if y == 0 and x >= 0:
        return 1
    if y > 0:
        return 2
    return 3


def compare(p, q):
    hp = half(p[0], p[1])
    hq = half(q[0], q[1])
    if hp != hq:
        return hp - hq
    cross = p[0] * q[1] - p[1] * q[0]
    if cross > 0:
        return -1
    if cross < 0:
        return 1
    return 0


n = int(input())
pts = []
for _ in range(n):
    x, y = map(int, input().split())
    pts.append((x, y))
pts.sort(key=cmp_to_key(compare))
print("\n".join(f"{x} {y}" for x, y in pts))
