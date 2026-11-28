# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/range_reverse_range_sum
import sys

input = sys.stdin.readline

import random

n, q = map(int, input().split())
a = list(map(int, input().split()))

# 暗黙のキーの Treap。節点 0 は空
left = [0] * (n + 1)
right = [0] * (n + 1)
priority = [0] * (n + 1)
value = [0] * (n + 1)
total = [0] * (n + 1)
count = [0] * (n + 1)
flip = [False] * (n + 1)


def push(t):
    if flip[t]:
        left[t], right[t] = right[t], left[t]
        if left[t] != 0:
            flip[left[t]] = not flip[left[t]]
        if right[t] != 0:
            flip[right[t]] = not flip[right[t]]
        flip[t] = False


def update(t):
    count[t] = count[left[t]] + count[right[t]] + 1
    total[t] = total[left[t]] + total[right[t]] + value[t]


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
    # 先頭の k 個と、残りに分ける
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
for i in range(n):
    node = i + 1
    value[node] = a[i]
    total[node] = a[i]
    count[node] = 1
    priority[node] = random.randint(1, 10**9)
    root = merge(root, node)

out = []
for _ in range(q):
    t, l, r = map(int, input().split())
    x, rest = split(root, l)
    mid, y = split(rest, r - l)
    if t == 0:
        flip[mid] = not flip[mid]
    else:
        out.append(total[mid])
    root = merge(merge(x, mid), y)
print("\n".join(map(str, out)))
