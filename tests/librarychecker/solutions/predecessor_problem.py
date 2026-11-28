# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/predecessor_problem
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
t = input().strip()

# Fenwick 木（要素の有無を 0 / 1 で持つ）。k 番目の要素は、木の上で二分探索して求める
present = [0] * (n + 1)
tree = [0] * (n + 1)
for i in range(n):
    if t[i] == "1":
        present[i + 1] = 1
        tree[i + 1] = 1
for i in range(1, n + 1):
    j = i + (i & -i)
    if j <= n:
        tree[j] += tree[i]

LOG = 1
while (1 << LOG) <= n:
    LOG += 1


def add(i, v):
    while i <= n:
        tree[i] += v
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


def kth(k):
    # k 番目（1 始まり）の要素の位置（1 始まり）
    pos = 0
    for b in range(LOG - 1, -1, -1):
        nxt = pos + (1 << b)
        if nxt <= n and tree[nxt] < k:
            pos = nxt
            k -= tree[nxt]
    return pos + 1


total = prefix(n)
out = []
for _ in range(q):
    c, k = map(int, input().split())
    if c == 0:
        if not present[k + 1]:
            present[k + 1] = 1
            add(k + 1, 1)
            total += 1
    elif c == 1:
        if present[k + 1]:
            present[k + 1] = 0
            add(k + 1, -1)
            total -= 1
    elif c == 2:
        out.append(present[k + 1])
    elif c == 3:
        before = prefix(k)
        if before == total:
            out.append(-1)
        else:
            out.append(kth(before + 1) - 1)
    else:
        upto = prefix(k + 1)
        if upto == 0:
            out.append(-1)
        else:
            out.append(kth(upto) - 1)
print("\n".join(map(str, out)))
