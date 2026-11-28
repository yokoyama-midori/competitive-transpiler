# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/majority_voting
import sys

input = sys.stdin.readline


from bisect import bisect_left, bisect_right, insort

n, q = map(int, input().split())
a = list(map(int, input().split()))

positions = {}
for i, x in enumerate(a):
    if x not in positions:
        positions[x] = []
    positions[x].append(i)

# Boyer-Moore の多数派の候補を、セグメント木でまとめる。節点は (候補, 個数)
size = 1
while size < n:
    size *= 2
cand = [-1] * (2 * size)
cnt = [0] * (2 * size)
for i in range(n):
    cand[size + i] = a[i]
    cnt[size + i] = 1


def pull(i):
    l = 2 * i
    r = 2 * i + 1
    if cand[l] == cand[r]:
        cand[i] = cand[l]
        cnt[i] = cnt[l] + cnt[r]
    elif cnt[l] >= cnt[r]:
        cand[i] = cand[l]
        cnt[i] = cnt[l] - cnt[r]
    else:
        cand[i] = cand[r]
        cnt[i] = cnt[r] - cnt[l]


for i in range(size - 1, 0, -1):
    pull(i)

out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        p = int(t[1])
        x = int(t[2])
        old = positions[a[p]]
        old.pop(bisect_left(old, p))
        a[p] = x
        if x not in positions:
            positions[x] = []
        insort(positions[x], p)
        i = size + p
        cand[i] = x
        cnt[i] = 1
        i //= 2
        while i >= 1:
            pull(i)
            i //= 2
    else:
        l = int(t[1])
        r = int(t[2])
        c = -1
        k = 0
        lo = l + size
        hi = r + size
        nodes = []
        while lo < hi:
            if lo & 1:
                nodes.append(lo)
                lo += 1
            if hi & 1:
                hi -= 1
                nodes.append(hi)
            lo //= 2
            hi //= 2
        for node in nodes:
            if cnt[node] == 0:
                continue
            if cand[node] == c:
                k += cnt[node]
            elif k >= cnt[node]:
                k -= cnt[node]
            else:
                c = cand[node]
                k = cnt[node] - k
        if c == -1:
            out.append(-1)
        else:
            pos = positions.get(c, [])
            total = bisect_left(pos, r) - bisect_left(pos, l)
            out.append(c if total * 2 > r - l else -1)
print("\n".join(map(str, out)))
