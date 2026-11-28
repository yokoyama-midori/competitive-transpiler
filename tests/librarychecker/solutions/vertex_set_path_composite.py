# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/vertex_set_path_composite
import sys

input = sys.stdin.readline

MOD = 998244353

n, q = map(int, input().split())
fa = [0] * n
fb = [0] * n
for i in range(n):
    fa[i], fb[i] = map(int, input().split())
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    u, v = map(int, input().split())
    adj[u].append(v)
    adj[v].append(u)

# 重軽分解（HLD）。根は 0
parent = [-1] * n
depth = [0] * n
order = [0]
for v in order:
    for w in adj[v]:
        if w != parent[v]:
            parent[w] = v
            depth[w] = depth[v] + 1
            order.append(w)
size = [1] * n
for v in reversed(order):
    if parent[v] != -1:
        size[parent[v]] += size[v]
heavy = [-1] * n
for v in order:
    best = 0
    for w in adj[v]:
        if w != parent[v] and size[w] > best:
            best = size[w]
            heavy[v] = w
head = [0] * n
pos = [0] * n
cur = 0
for v in order:
    if parent[v] == -1 or heavy[parent[v]] != v:
        x = v
        while x != -1:
            head[x] = v
            pos[x] = cur
            cur += 1
            x = heavy[x]

# セグメント木が 2 本。fwd は、位置の小さい順に関数を適用する合成。rev は、位置の大きい順に適用する合成
size_t = 1
while size_t < n:
    size_t *= 2
fwd_a = [1] * (2 * size_t)
fwd_b = [0] * (2 * size_t)
rev_a = [1] * (2 * size_t)
rev_b = [0] * (2 * size_t)


def pull(i):
    l = 2 * i
    r = 2 * i + 1
    # fwd: 左の関数を先に適用する。x -> a_r * (a_l * x + b_l) + b_r
    fwd_a[i] = fwd_a[r] * fwd_a[l] % MOD
    fwd_b[i] = (fwd_a[r] * fwd_b[l] + fwd_b[r]) % MOD
    # rev: 右の関数を先に適用する。x -> a_l * (a_r * x + b_r) + b_l
    rev_a[i] = rev_a[l] * rev_a[r] % MOD
    rev_b[i] = (rev_a[l] * rev_b[r] + rev_b[l]) % MOD


for v in range(n):
    fwd_a[size_t + pos[v]] = fa[v]
    fwd_b[size_t + pos[v]] = fb[v]
    rev_a[size_t + pos[v]] = fa[v]
    rev_b[size_t + pos[v]] = fb[v]
for i in range(size_t - 1, 0, -1):
    pull(i)


def query_fwd(l, r):
    # 位置 l..r-1 の関数を、小さい順に適用する合成
    la, lb = 1, 0
    ra, rb = 1, 0
    l += size_t
    r += size_t
    while l < r:
        if l & 1:
            la, lb = fwd_a[l] * la % MOD, (fwd_a[l] * lb + fwd_b[l]) % MOD
            l += 1
        if r & 1:
            r -= 1
            ra, rb = ra * fwd_a[r] % MOD, (ra * fwd_b[r] + rb) % MOD
        l //= 2
        r //= 2
    return ra * la % MOD, (ra * lb + rb) % MOD


def query_rev(l, r):
    # 位置 l..r-1 の関数を、大きい順に適用する合成
    la, lb = 1, 0
    ra, rb = 1, 0
    l += size_t
    r += size_t
    while l < r:
        if l & 1:
            # 左側の節点は、あとから（位置が小さい側として）適用される
            la, lb = la * rev_a[l] % MOD, (la * rev_b[l] + lb) % MOD
            l += 1
        if r & 1:
            r -= 1
            ra, rb = rev_a[r] * ra % MOD, (rev_a[r] * rb + rev_b[r]) % MOD
        l //= 2
        r //= 2
    return la * ra % MOD, (la * rb + lb) % MOD


out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        p = int(t[1])
        c = int(t[2])
        d = int(t[3])
        i = size_t + pos[p]
        fwd_a[i] = c
        fwd_b[i] = d
        rev_a[i] = c
        rev_b[i] = d
        i //= 2
        while i >= 1:
            pull(i)
            i //= 2
    else:
        u = int(t[1])
        v = int(t[2])
        x = int(t[3])
        # u から上がる区間（位置の大きい順に適用）と、v から上がる区間（あとで、逆の順に、位置の小さい順に適用）に分ける
        left_parts = []
        right_parts = []
        while head[u] != head[v]:
            if depth[head[u]] >= depth[head[v]]:
                left_parts.append((pos[head[u]], pos[u] + 1, True))
                u = parent[head[u]]
            else:
                right_parts.append((pos[head[v]], pos[v] + 1, False))
                v = parent[head[v]]
        if pos[u] >= pos[v]:
            left_parts.append((pos[v], pos[u] + 1, True))
        else:
            left_parts.append((pos[u], pos[v] + 1, False))
        for l, r, going_up in left_parts:
            a, b = query_rev(l, r) if going_up else query_fwd(l, r)
            x = (a * x + b) % MOD
        for l, r, going_up in reversed(right_parts):
            a, b = query_fwd(l, r)
            x = (a * x + b) % MOD
        out.append(x)
print("\n".join(map(str, out)))
