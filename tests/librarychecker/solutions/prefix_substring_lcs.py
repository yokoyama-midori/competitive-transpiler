# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/prefix_substring_lcs
import sys

data = sys.stdin.buffer.read().split()
q = int(data[0])
s = data[1].decode()
t = data[2].decode()
m = len(s)
n = len(t)
qa = [0] * q
qb = [0] * q
qc = [0] * q
by_a = [[] for _ in range(m + 1)]
for i in range(q):
    qa[i] = int(data[3 + 3 * i])
    qb[i] = int(data[4 + 3 * i])
    qc[i] = int(data[5 + 3 * i])
    by_a[qa[i]].append(i)

ans = [0] * q
# シーウィード（seaweed）の組み合わせ: v[j] は、s の先頭 a 文字を処理したときに、列 j の下端にある線の番号
# 番号 i < m は、行 i の左端から出た線。番号 m + j は、列 j の上端から出た線
v = [m + j for j in range(n)]
tree = [0] * (n + 2)
for a in range(0, m + 1):
    if a > 0:
        ch = s[a - 1]
        h = a - 1
        for j in range(n):
            if t[j] == ch or h > v[j]:
                tmp = h
                h = v[j]
                v[j] = tmp
    if len(by_a[a]) == 0:
        continue
    if a == 0:
        continue
    # 答え = (c - b) - #{ j < c かつ v[j] が上端の線で、その出発列 v[j] - m が b 以上 }
    buckets = {}
    for i in by_a[a]:
        buckets.setdefault(qc[i], []).append(i)
    for j in range(n + 2):
        tree[j] = 0
    for c in range(0, n + 1):
        if c > 0:
            j = c - 1
            if v[j] >= m:
                p = v[j] - m + 1
                while p <= n:
                    tree[p] += 1
                    p += p & (-p)
        if c in buckets:
            for i in buckets[c]:
                # 出発列が b 以上: 全体 - 出発列が b 未満（1 始まりの位置で b 以下）
                total = 0
                p = n
                while p > 0:
                    total += tree[p]
                    p -= p & (-p)
                less = 0
                p = qb[i]
                while p > 0:
                    less += tree[p]
                    p -= p & (-p)
                ans[i] = (qc[i] - qb[i]) - (total - less)
print("\n".join(map(str, ans)))
