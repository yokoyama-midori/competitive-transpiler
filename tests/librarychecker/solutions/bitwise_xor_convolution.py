# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/bitwise_xor_convolution
import sys

input = sys.stdin.readline

MOD = 998244353

n = int(input())
size = 1 << n
a = list(map(int, input().split()))
b = list(map(int, input().split()))


def walsh_hadamard(f):
    h = 1
    while h < size:
        for i in range(0, size, 2 * h):
            for j in range(i, i + h):
                x = f[j]
                y = f[j + h]
                f[j] = (x + y) % MOD
                f[j + h] = (x - y) % MOD
        h *= 2


walsh_hadamard(a)
walsh_hadamard(b)
c = [a[i] * b[i] % MOD for i in range(size)]
walsh_hadamard(c)
inv = pow(size, MOD - 2, MOD)
print(*[x * inv % MOD for x in c])
