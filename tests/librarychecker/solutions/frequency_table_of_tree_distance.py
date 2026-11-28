# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/frequency_table_of_tree_distance
import sys

input = sys.stdin.readline

def ntt(a, invert, mod, root):
    n = len(a)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        w = pow(root, (mod - 1) // length, mod)
        if invert:
            w = pow(w, mod - 2, mod)
        half = length // 2
        ws = [1] * half
        for k in range(1, half):
            ws[k] = ws[k - 1] * w % mod
        for i in range(0, n, length):
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * ws[k] % mod
                a[i + k] = (u + v) % mod
                a[i + k + half] = (u - v) % mod
        length *= 2
    if invert:
        inv_n = pow(n, mod - 2, mod)
        for i in range(n):
            a[i] = a[i] * inv_n % mod


def convolve_mod(a, b, mod, root):
    need = len(a) + len(b) - 1
    size = 1
    while size < need:
        size *= 2
    fa = [x % mod for x in a] + [0] * (size - len(a))
    fb = [x % mod for x in b] + [0] * (size - len(b))
    ntt(fa, False, mod, root)
    ntt(fb, False, mod, root)
    for i in range(size):
        fa[i] = fa[i] * fb[i] % mod
    ntt(fa, True, mod, root)
    return fa[:need]



P1 = 998244353
P2 = 469762049
INV_P1_MOD_P2 = pow(P1, P2 - 2, P2)


def multiply_exact(a, b):
    # 整数係数の畳み込み（結果は、P1 * P2 未満）
    if min(len(a), len(b)) <= 16:
        res = [0] * (len(a) + len(b) - 1)
        for i, x in enumerate(a):
            if x == 0:
                continue
            for j, y in enumerate(b):
                res[i + j] += x * y
        return res
    r1 = convolve_mod(a, b, P1, 3)
    r2 = convolve_mod(a, b, P2, 3)
    out = []
    for i in range(len(r1)):
        k = (r2[i] - r1[i]) % P2 * INV_P1_MOD_P2 % P2
        out.append(r1[i] + P1 * k)
    return out


n = int(input())
adj = [[] for _ in range(n)]
for _ in range(n - 1):
    a, b = map(int, input().split())
    adj[a].append(b)
    adj[b].append(a)

removed = [False] * n
parent = [-1] * n
size = [0] * n
ans = [0] * (n + 1)  # 順序つきの対の個数（距離ごと）
stack = [0]
while stack:
    root = stack.pop()
    comp = [root]
    parent[root] = -1
    for v in comp:
        for w in adj[v]:
            if w != parent[v] and not removed[w]:
                parent[w] = v
                comp.append(w)
    total = len(comp)
    for v in comp:
        size[v] = 1
    for v in reversed(comp):
        if parent[v] != -1:
            size[parent[v]] += size[v]
    # 重心を求める
    centroid = root
    for v in comp:
        biggest = total - size[v]
        for w in adj[v]:
            if w != parent[v] and not removed[w] and size[w] > biggest:
                biggest = size[w]
        if biggest * 2 <= total:
            centroid = v
            break
    # 重心から、各子の部分木の、深さごとの個数を数える
    child_counts = []
    for start in adj[centroid]:
        if removed[start]:
            continue
        depth = {start: 1}
        order = [start]
        par = {start: centroid}
        for v in order:
            for w in adj[v]:
                if w != par[v] and not removed[w]:
                    par[w] = v
                    depth[w] = depth[v] + 1
                    order.append(w)
        top = max(depth[v] for v in order)
        counts = [0] * (top + 1)
        for v in order:
            counts[depth[v]] += 1
        child_counts.append(counts)
    longest = max([len(c) for c in child_counts] + [1])
    all_counts = [0] * longest
    all_counts[0] = 1
    for c in child_counts:
        for d in range(1, len(c)):
            all_counts[d] += c[d]
    both = multiply_exact(all_counts, all_counts)
    for d in range(len(both)):
        ans[d] += both[d]
    for c in child_counts:
        same = multiply_exact(c, c)
        for d in range(len(same)):
            ans[d] -= same[d]
    removed[centroid] = True
    for w in adj[centroid]:
        if not removed[w]:
            stack.append(w)
print(*[ans[d] // 2 for d in range(1, n)])
