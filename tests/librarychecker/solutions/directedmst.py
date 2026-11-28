# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/directedmst
import sys

input = sys.stdin.readline

n, m, root = map(int, input().split())
src = [0] * m
dst = [0] * m
weight = [0] * m
for i in range(m):
    a, b, c = map(int, input().split())
    src[i] = a
    dst[i] = b
    weight[i] = c

# スキュー・ヒープ（遅延加算つき）。節点番号は、辺の番号 + 1。0 は空
key = [0] * (m + 1)
lazy = [0] * (m + 1)
left = [0] * (m + 1)
right = [0] * (m + 1)
for i in range(m):
    key[i + 1] = weight[i]


def push(x):
    z = lazy[x]
    if z != 0:
        l = left[x]
        r = right[x]
        if l != 0:
            key[l] += z
            lazy[l] += z
        if r != 0:
            key[r] += z
            lazy[r] += z
        lazy[x] = 0


def meld(a, b):
    if a == 0:
        return b
    if b == 0:
        return a
    nodes = []
    while a != 0 and b != 0:
        if key[a] > key[b]:
            a, b = b, a
        push(a)
        nodes.append(a)
        a = right[a]
    tail = a if a != 0 else b
    for x in reversed(nodes):
        right[x] = tail
        left[x], right[x] = right[x], left[x]
        tail = x
    return tail


def pop(x):
    push(x)
    return meld(left[x], right[x])


heap = [0] * (2 * n)
for i in range(m):
    heap[dst[i]] = meld(heap[dst[i]], i + 1)

# 成分の併合（併合のたびに、新しい番号を、n 以上で割り当てる）
parent = list(range(2 * n))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


state = [0] * (2 * n)  # 0: 未訪問、1: 今の経路にある、2: 確定
state[root] = 2
chosen = [-1] * (2 * n)  # 成分が選んだ入ってくる辺
members = {}  # 縮約でできた成分 -> 含まれる成分の列
count = n
for s in range(n):
    if state[find(s)] != 0:
        continue
    path = []
    cur = find(s)
    while state[cur] != 2:
        state[cur] = 1
        path.append(cur)
        # cur へ入る辺のうち、成分の外から来る、最小のもの
        while True:
            top = heap[cur]
            if top == 0:
                break
            e = top - 1
            heap[cur] = pop(top)
            if find(src[e]) != cur:
                break
        if top == 0:
            # 根から到達できない（問題の入力では起きない）
            break
        k = key[top]
        chosen[cur] = e
        # 残りの辺の重みを、k だけ下げる
        h = heap[cur]
        if h != 0:
            key[h] -= k
            lazy[h] -= k
        nxt = find(src[e])
        if state[nxt] == 1:
            # 閉路ができた。経路の nxt 以降を、1 つの成分にまとめる
            new = count
            count += 1
            group = []
            merged_heap = 0
            while True:
                c = path.pop()
                group.append(c)
                merged_heap = meld(merged_heap, heap[c])
                parent[c] = new
                if c == nxt:
                    break
            members[new] = group
            heap[new] = merged_heap
            # new は、次の繰り返しの先頭で、state を 1 にして、path に加える
            cur = new
        else:
            cur = nxt
    for c in path:
        state[c] = 2

# 復元。外側の成分から順に、選ばれた辺を、内側へ割り当てる
# 木の訪問順で、各成分に含まれる元の頂点を、区間として表す
tin = [0] * (2 * n)
tout = [0] * (2 * n)
timer = 0
tops = [c for c in range(count) if parent[c] == c]
for t in tops:
    stack = [(t, 0)]
    while stack:
        v, i = stack.pop()
        if i == 0:
            tin[v] = timer
            if v < n:
                timer += 1
        kids = members.get(v, [])
        if i < len(kids):
            stack.append((v, i + 1))
            stack.append((kids[i], 0))
        else:
            tout[v] = timer
final = [-1] * (2 * n)
for t in tops:
    if t != root:
        final[t] = chosen[t]
for v in range(count - 1, n - 1, -1):
    e = final[v]
    h = dst[e]
    for c in members[v]:
        if tin[c] <= tin[h] < tout[c]:
            final[c] = e
        else:
            final[c] = chosen[c]

total = 0
par = [0] * n
par[root] = root
for v in range(n):
    if v != root:
        e = final[v]
        total += weight[e]
        par[v] = src[e]
print(total)
print(*par)
