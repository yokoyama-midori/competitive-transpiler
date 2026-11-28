# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/kth_root_integer
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline


t = int(input())
out = []
for _ in range(t):
    a, k = map(int, input().split())
    if k == 1 or a <= 1:
        out.append(a)
        continue
    # floor(a^(1/k))。2^k > a なら 1（a >= 2 のとき）
    if k >= a.bit_length():
        out.append(1)
        continue
    lo = 1
    hi = 1 << ((a.bit_length() + k - 1) // k)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if mid ** k <= a:
            lo = mid
        else:
            hi = mid
    out.append(lo)
print("\n".join(map(str, out)))
