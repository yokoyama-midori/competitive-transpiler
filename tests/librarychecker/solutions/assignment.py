# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/assignment
import sys

input = sys.stdin.readline

n = int(input())
a = [list(map(int, input().split())) for _ in range(n)]

# ハンガリー法（ポテンシャル付き。行と列は 1 始まり）
INF = 10**18
u = [0] * (n + 1)
v = [0] * (n + 1)
match = [0] * (n + 1)  # match[j]: 列 j に割り当てた行
way = [0] * (n + 1)
for i in range(1, n + 1):
    match[0] = i
    j0 = 0
    minv = [INF] * (n + 1)
    used = [False] * (n + 1)
    while True:
        used[j0] = True
        i0 = match[j0]
        delta = INF
        j1 = 0
        for j in range(1, n + 1):
            if not used[j]:
                cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < minv[j]:
                    minv[j] = cur
                    way[j] = j0
                if minv[j] < delta:
                    delta = minv[j]
                    j1 = j
        for j in range(n + 1):
            if used[j]:
                u[match[j]] += delta
                v[j] -= delta
            else:
                minv[j] -= delta
        j0 = j1
        if match[j0] == 0:
            break
    while j0 != 0:
        j1 = way[j0]
        match[j0] = match[j1]
        j0 = j1

p = [0] * n
for j in range(1, n + 1):
    p[match[j] - 1] = j - 1
total = sum(a[i][p[i]] for i in range(n))
print(total)
print(*p)
