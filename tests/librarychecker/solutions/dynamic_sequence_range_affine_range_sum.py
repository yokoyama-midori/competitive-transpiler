# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/dynamic_sequence_range_affine_range_sum
import sys

input = sys.stdin.readline

import random

MOD = 998244353

n, q = map(int, input().split())
a = list(map(int, input().split()))
total_nodes = n + q + 1

# 暗黙のキーの Treap。節点 0 は空。反転と、アフィン変換（x -> mul * x + add）の遅延を持つ
left = [0] * total_nodes
right = [0] * total_nodes
priority = [0] * total_nodes
value = [0] * total_nodes
total = [0] * total_nodes
count = [0] * total_nodes
flip = [False] * total_nodes
mul = [1] * total_nodes
add = [0] * total_nodes
used = 0


def new_node(x):
    global used
    used += 1
    node = used
    value[node] = x
    total[node] = x
    count[node] = 1
    priority[node] = random.randint(1, 10**9)
    return node


def apply_affine(t, b, c):
    value[t] = (b * value[t] + c) % MOD
    total[t] = (b * total[t] + c * count[t]) % MOD
    mul[t] = mul[t] * b % MOD
    add[t] = (add[t] * b + c) % MOD


def push(t):
    if flip[t]:
        left[t], right[t] = right[t], left[t]
        if left[t] != 0:
            flip[left[t]] = not flip[left[t]]
        if right[t] != 0:
            flip[right[t]] = not flip[right[t]]
        flip[t] = False
    if mul[t] != 1 or add[t] != 0:
        if left[t] != 0:
            apply_affine(left[t], mul[t], add[t])
        if right[t] != 0:
            apply_affine(right[t], mul[t], add[t])
        mul[t] = 1
        add[t] = 0


def update(t):
    count[t] = count[left[t]] + count[right[t]] + 1
    total[t] = (total[left[t]] + total[right[t]] + value[t]) % MOD


def merge(x, y):
    if x == 0:
        return y
    if y == 0:
        return x
    if priority[x] > priority[y]:
        push(x)
        right[x] = merge(right[x], y)
        update(x)
        return x
    push(y)
    left[y] = merge(x, left[y])
    update(y)
    return y


def split(t, k):
    # 先頭の k 個と、残り
    if t == 0:
        return 0, 0
    push(t)
    if count[left[t]] >= k:
        l, r = split(left[t], k)
        left[t] = r
        update(t)
        return l, t
    l, r = split(right[t], k - count[left[t]] - 1)
    right[t] = l
    update(t)
    return t, r


root = 0
for x in a:
    root = merge(root, new_node(x))

out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        i = int(t[1])
        x, y = split(root, i)
        root = merge(merge(x, new_node(int(t[2]))), y)
    elif t[0] == "1":
        i = int(t[1])
        x, y = split(root, i)
        mid, z = split(y, 1)
        root = merge(x, z)
    elif t[0] == "2":
        l = int(t[1])
        r = int(t[2])
        x, y = split(root, l)
        mid, z = split(y, r - l)
        flip[mid] = not flip[mid]
        root = merge(merge(x, mid), z)
    elif t[0] == "3":
        l = int(t[1])
        r = int(t[2])
        x, y = split(root, l)
        mid, z = split(y, r - l)
        apply_affine(mid, int(t[3]), int(t[4]))
        root = merge(merge(x, mid), z)
    else:
        l = int(t[1])
        r = int(t[2])
        x, y = split(root, l)
        mid, z = split(y, r - l)
        out.append(total[mid])
        root = merge(merge(x, mid), z)
print("\n".join(map(str, out)))
