# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/incremental_scc
import sys

MOD = 998244353

data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
x = [int(data[2 + i]) for i in range(n)]
src = [0] * m
dst = [0] * m
for i in range(m):
    src[i] = int(data[2 + n + 2 * i])
    dst[i] = int(data[3 + n + 2 * i])

merge_time = [m] * m  # 辺 i の両端が、同じ強連結成分になる最小の時刻（なければ m）

local_id = [-1] * n  # 頂点の、現在の部分問題での番号（使い終わったら -1 に戻す）


def strongly_connected(num, head, nxt_to, nxt_next):
    # 前向き星の形（head, to, next）の辺で、反復版の Tarjan 法。各頂点の成分番号を返す
    index = [-1] * num
    low = [0] * num
    on_stack = [False] * num
    comp = [-1] * num
    cur = head[:]  # 各頂点で、次に見る辺
    stack = [0] * num
    sp = 0
    call = [0] * num
    cp = 0
    counter = 0
    ncomp = 0
    for s in range(num):
        if index[s] != -1:
            continue
        index[s] = low[s] = counter
        counter += 1
        stack[sp] = s
        sp += 1
        on_stack[s] = True
        call[0] = s
        cp = 1
        while cp > 0:
            v = call[cp - 1]
            e = cur[v]
            if e != -1:
                cur[v] = nxt_next[e]
                w = nxt_to[e]
                if index[w] == -1:
                    index[w] = low[w] = counter
                    counter += 1
                    stack[sp] = w
                    sp += 1
                    on_stack[w] = True
                    call[cp] = w
                    cp += 1
                elif on_stack[w]:
                    if index[w] < low[v]:
                        low[v] = index[w]
            else:
                cp -= 1
                if low[v] == index[v]:
                    while True:
                        sp -= 1
                        w = stack[sp]
                        on_stack[w] = False
                        comp[w] = ncomp
                        if w == v:
                            break
                    ncomp += 1
                if cp > 0:
                    u = call[cp - 1]
                    if low[v] < low[u]:
                        low[u] = low[v]
    return comp


def solve(lo, hi, ids, ea, eb):
    # ids の辺の merge_time は、[lo, hi] にある。ea, eb は、その辺の現在の端点
    if not ids:
        return
    if lo == hi:
        for e in ids:
            merge_time[e] = lo
        return
    mid = (lo + hi) // 2
    # 時刻 mid までに加わった辺（番号が mid 以下）で、強連結成分を求める
    originals = []
    k_total = len(ids)
    for k in range(k_total):
        if ids[k] <= mid:
            u = ea[k]
            v = eb[k]
            if local_id[u] == -1:
                local_id[u] = len(originals)
                originals.append(u)
            if local_id[v] == -1:
                local_id[v] = len(originals)
                originals.append(v)
    num = len(originals)
    head = [-1] * num
    nxt_to = []
    nxt_next = []
    for k in range(k_total):
        if ids[k] <= mid:
            a = local_id[ea[k]]
            nxt_to.append(local_id[eb[k]])
            nxt_next.append(head[a])
            head[a] = len(nxt_to) - 1
    comp = strongly_connected(num, head, nxt_to, nxt_next)
    rep = [-1] * num  # 成分の代表となる頂点（元の番号）
    for i in range(num):
        if rep[comp[i]] == -1:
            rep[comp[i]] = originals[i]
    left_ids = []
    left_a = []
    left_b = []
    right_ids = []
    right_a = []
    right_b = []
    for k in range(k_total):
        u = ea[k]
        v = eb[k]
        lu = local_id[u]
        lv = local_id[v]
        cu = u
        cv = v
        if lu != -1:
            cu = rep[comp[lu]]
        if lv != -1:
            cv = rep[comp[lv]]
        if ids[k] <= mid and cu == cv:
            left_ids.append(ids[k])
            left_a.append(u)
            left_b.append(v)
        else:
            right_ids.append(ids[k])
            right_a.append(cu)
            right_b.append(cv)
    for v in originals:
        local_id[v] = -1
    solve(lo, mid, left_ids, left_a, left_b)
    solve(mid + 1, hi, right_ids, right_a, right_b)


solve(0, m, list(range(m)), src[:], dst[:])

# 時刻の順に、両端を併合して、X を更新する
parent = list(range(n))
total = x[:]


def find(v):
    while parent[v] != v:
        parent[v] = parent[parent[v]]
        v = parent[v]
    return v


by_time = [[] for _ in range(m + 1)]
for e in range(m):
    by_time[merge_time[e]].append(e)
current = 0
out = []
for k in range(m):
    for e in by_time[k]:
        ru = find(src[e])
        rv = find(dst[e])
        if ru != rv:
            current = (current + total[ru] % MOD * (total[rv] % MOD)) % MOD
            parent[rv] = ru
            total[ru] = (total[ru] + total[rv]) % MOD
    out.append(current)
print("\n".join(map(str, out)))
