# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/st_numbering
import sys

input = sys.stdin.readline

t = int(input())
out = []
for _ in range(t):
    n, m, s, tt = map(int, input().split())
    adj = [[] for _ in range(n)]
    for i in range(m):
        u, v = map(int, input().split())
        adj[u].append((v, i))
        adj[v].append((u, i))
    # 辺 (s, t) が、なくても、あるものとして扱う（番号 m の、仮想の辺）
    adj[s].append((tt, m))
    adj[tt].append((s, m))

    # 深さ優先探索。s から始め、最初に t へ進む。pre は先行順の番号、low は、後退辺で届く、先行順の番号が最小の頂点
    pre = [-1] * n
    low = list(range(n))
    parent = [-1] * n
    parent_edge = [-1] * n
    order = []
    pre[s] = 0
    order.append(s)
    # s の隣接を、最初に t が来るように並べ替える
    adj[s].sort(key=lambda e: 0 if e[0] == tt else 1)
    stack = [(s, 0)]
    while stack:
        v, i = stack.pop()
        if i < len(adj[v]):
            stack.append((v, i + 1))
            w, e = adj[v][i]
            if e == parent_edge[v]:
                continue
            if pre[w] == -1:
                pre[w] = len(order)
                order.append(w)
                parent[w] = v
                parent_edge[w] = e
                stack.append((w, 0))
            elif pre[w] < pre[low[v]]:
                low[v] = w
        else:
            p = parent[v]
            if p != -1 and pre[low[v]] < pre[low[p]]:
                low[p] = low[v]
    if len(order) != n:
        out.append("No")
        continue
    # 連結リストに、先行順に頂点を挿入する。符号は、s が「-」、残りは、挿入のときに決まる
    prev = [-1] * n
    nxt = [-1] * n
    sign = [0] * n
    nxt[s] = tt
    prev[tt] = s
    sign[s] = -1
    for v in order:
        if v == s or v == tt:
            continue
        p = parent[v]
        if sign[low[v]] == -1:
            # p の直前に挿入する
            q = prev[p]
            prev[v] = q
            nxt[v] = p
            prev[p] = v
            if q != -1:
                nxt[q] = v
            sign[p] = 1
        else:
            # p の直後に挿入する
            r = nxt[p]
            nxt[v] = r
            prev[v] = p
            nxt[p] = v
            if r != -1:
                prev[r] = v
            sign[p] = -1
    # 先頭から順に番号を付ける
    p_num = [-1] * n
    cur = s
    k = 0
    while cur != -1:
        p_num[cur] = k
        k += 1
        cur = nxt[cur]
    # 検算: 実際の辺だけを、番号の小さい方から大きい方へ向けて、s から全頂点へ、全頂点から t へ、到達できるか
    ok = k == n and p_num[s] == 0 and p_num[tt] == n - 1
    if ok:
        for forward in (True, False):
            start = s if forward else tt
            seen = [False] * n
            seen[start] = True
            queue = [start]
            for v in queue:
                for w, e in adj[v]:
                    if e == m:
                        continue
                    if (p_num[w] > p_num[v]) == forward and p_num[w] != p_num[v] and not seen[w]:
                        seen[w] = True
                        queue.append(w)
            if len(queue) != n:
                ok = False
                break
    if ok:
        out.append("Yes")
        out.append(" ".join(map(str, p_num)))
    else:
        out.append("No")
print("\n".join(out))
