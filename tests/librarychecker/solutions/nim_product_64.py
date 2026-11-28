# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/nim_product_64
# 変換のオプション: --int-overflow=promote
import sys

input = sys.stdin.readline

def nim_mul(a, b, k):
    # a, b < 2^(2^k) のニム積。体 F_(2^(2^k)) の元を、W = 2^(2^(k-1)) を使って a1 * W + a0 と分ける（W * W = W + W/2）
    if a < 2 or b < 2:
        return a * b
    h = 1 << (k - 1)
    mask = (1 << h) - 1
    a1 = a >> h
    a0 = a & mask
    b1 = b >> h
    b0 = b & mask
    c11 = nim_mul(a1, b1, k - 1)
    c00 = nim_mul(a0, b0, k - 1)
    c01 = nim_mul(a0 ^ a1, b0 ^ b1, k - 1)
    hi = c01 ^ c00
    lo = c00 ^ nim_mul(c11, 1 << (h - 1), k - 1)
    return (hi << h) | lo


t = int(input())
out = []
for _ in range(t):
    a, b = map(int, input().split())
    out.append(nim_mul(a, b, 6))
print("\n".join(map(str, out)))
