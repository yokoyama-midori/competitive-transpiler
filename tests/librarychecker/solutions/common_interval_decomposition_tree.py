# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/common_interval_decomposition_tree
import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
x = [int(data[1 + i]) for i in range(n)]

# 位置 0 .. n-1 の値（初めはすべて -2^30）。範囲加算と、範囲の最大値、1 点の設定ができる
size = 1
while size < n:
    size *= 2
NEG = -(1 << 30)
mx_tree = [NEG] * (2 * size)
add_tree = [0] * (2 * size)
for i in range(size - 1, 0, -1):
    mx_tree[i] = NEG


def seg_add(node, nl, nr, l, r, v):
    if r <= nl or nr <= l:
        return
    if l <= nl and nr <= r:
        mx_tree[node] += v
        add_tree[node] += v
        return
    mid = (nl + nr) // 2
    seg_add(2 * node, nl, mid, l, r, v)
    seg_add(2 * node + 1, mid, nr, l, r, v)
    a = mx_tree[2 * node]
    b = mx_tree[2 * node + 1]
    mx_tree[node] = (a if a > b else b) + add_tree[node]


def seg_max(node, nl, nr, l, r):
    # このノードの子孫の範囲での最大値（このノードより上のタグは含まない）
    if r <= nl or nr <= l:
        return NEG * 4
    if l <= nl and nr <= r:
        return mx_tree[node]
    mid = (nl + nr) // 2
    a = seg_max(2 * node, nl, mid, l, r)
    b = seg_max(2 * node + 1, mid, nr, l, r)
    return (a if a > b else b) + add_tree[node]


def seg_set(node, nl, nr, idx, val):
    # val を、真の値にする（このノードより上のタグの合計は、呼び出し側が引いて渡す）
    if nr - nl == 1:
        mx_tree[node] = val
        add_tree[node] = 0
        return
    mid = (nl + nr) // 2
    nv = val - add_tree[node]
    if idx < mid:
        seg_set(2 * node, nl, mid, idx, nv)
    else:
        seg_set(2 * node + 1, mid, nr, idx, nv)
    a = mx_tree[2 * node]
    b = mx_tree[2 * node + 1]
    mx_tree[node] = (a if a > b else b) + add_tree[node]


# 木の節点（半開区間 [l, r)、値の範囲 [mn, mx)、線形か、子）
node_l = []
node_r = []
node_mn = []
node_mx = []
node_join = []
node_ch = []


def new_node(l, r, mn, mx, join):
    node_l.append(l)
    node_r.append(r)
    node_mn.append(mn)
    node_mx.append(mx)
    node_join.append(join)
    node_ch.append([])
    return len(node_l) - 1


mn_stack = []
mx_stack = []
stk = []
for idx in range(n):
    r = idx
    while len(mn_stack) > 0 and x[mn_stack[-1]] > x[idx]:
        mn_stack.pop()
        l = mn_stack[-1] + 1 if len(mn_stack) > 0 else 0
        seg_add(1, 0, size, l, r, x[idx] - x[r - 1])
        r = l
    mn_stack.append(idx)
    r = idx
    while len(mx_stack) > 0 and x[mx_stack[-1]] < x[idx]:
        mx_stack.pop()
        l = mx_stack[-1] + 1 if len(mx_stack) > 0 else 0
        seg_add(1, 0, size, l, r, -x[idx] + x[r - 1])
        r = l
    mx_stack.append(idx)
    if idx > 0:
        seg_add(1, 0, size, 0, idx, 1)
    nw = new_node(idx, idx + 1, x[idx], x[idx] + 1, True)
    while True:
        if len(stk) > 0:
            top = stk[-1]
            if len(node_ch[top]) > 0 and node_join[top]:
                last = node_ch[top][-1]
                if node_mn[nw] == node_mx[last] or node_mx[nw] == node_mn[last]:
                    node_ch[top].append(nw)
                    if node_mx[nw] > node_mx[top]:
                        node_mx[top] = node_mx[nw]
                    if node_mn[nw] < node_mn[top]:
                        node_mn[top] = node_mn[nw]
                    node_r[top] = idx + 1
                    nw = top
                    stk.pop()
                    continue
        if len(stk) > 0:
            top = stk[-1]
            if node_mx[top] == node_mn[nw] or node_mn[top] == node_mx[nw]:
                stk.pop()
                mn2 = node_mn[top] if node_mn[top] < node_mn[nw] else node_mn[nw]
                mx2 = node_mx[top] if node_mx[top] > node_mx[nw] else node_mx[nw]
                nw2 = new_node(node_l[top], node_r[nw], mn2, mx2, True)
                node_ch[nw2].append(top)
                node_ch[nw2].append(nw)
                nw = nw2
                continue
        stk.append(nw)
        if len(stk) == 1:
            break
        top = stk[-1]
        best = seg_max(1, 0, size, 0, node_l[top])
        if best != 0:
            break
        nw = new_node(node_l[top], node_r[top], node_mn[top], node_mx[top], False)
        node_ch[nw].append(top)
        stk.pop()
        while True:
            top = stk[-1]
            node_ch[nw].append(top)
            stk.pop()
            if node_l[top] < node_l[nw]:
                node_l[nw] = node_l[top]
            if node_r[top] > node_r[nw]:
                node_r[nw] = node_r[top]
            if node_mn[top] < node_mn[nw]:
                node_mn[nw] = node_mn[top]
            if node_mx[top] > node_mx[nw]:
                node_mx[nw] = node_mx[top]
            if node_r[nw] - node_l[nw] == node_mx[nw] - node_mn[nw]:
                break
        node_ch[nw].reverse()
    seg_set(1, 0, size, idx, 0)

root = stk[-1]
# 先行順に番号を付けて、出力する
out_parent = []
out_line = []
walk = [(root, -1)]
while len(walk) > 0:
    v, par = walk.pop()
    me = len(out_line)
    out_parent.append(par)
    out_line.append(str(par) + " " + str(node_l[v]) + " " + str(node_r[v] - 1) + (" linear" if node_join[v] else " prime"))
    ch = node_ch[v]
    for k in range(len(ch) - 1, -1, -1):
        walk.append((ch[k], me))
print(len(out_line))
print("\n".join(out_line))
