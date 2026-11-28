# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/point_set_range_composite
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
size = 1
while size < n:
    size *= 2
# 節点 (a, b) は、区間の関数を x -> a * x + b と表す（左の関数を先に適用する）
ta = [1] * (2 * size)
tb = [0] * (2 * size)
for i in range(n):
    ta[size + i], tb[size + i] = map(int, input().split())


def pull(v):
    l = 2 * v
    r = 2 * v + 1
    ta[v] = ta[r] * ta[l] % MOD
    tb[v] = (ta[r] * tb[l] + tb[r]) % MOD


for v in range(size - 1, 0, -1):
    pull(v)

out = []
for _ in range(q):
    query = input().split()
    if query[0] == "0":
        p = int(query[1]) + size
        ta[p] = int(query[2])
        tb[p] = int(query[3])
        p //= 2
        while p >= 1:
            pull(p)
            p //= 2
    else:
        l = int(query[1]) + size
        r = int(query[2]) + size
        x = int(query[3])
        la, lb = 1, 0
        ra, rb = 1, 0
        while l < r:
            if l & 1:
                # 左の累積に、節点 l を後ろから合成する
                la, lb = ta[l] * la % MOD, (ta[l] * lb + tb[l]) % MOD
                l += 1
            if r & 1:
                r -= 1
                # 右の累積に、節点 r を前から合成する
                ra, rb = ra * ta[r] % MOD, (ra * tb[r] + rb) % MOD
            l //= 2
            r //= 2
        a = ra * la % MOD
        b = (ra * lb + rb) % MOD
        out.append((a * x + b) % MOD)
print("\n".join(map(str, out)))
