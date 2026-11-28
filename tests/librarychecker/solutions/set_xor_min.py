# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/set_xor_min
import sys

input = sys.stdin.readline

BITS = 30

# 2 分トライ木。節点 0 が根。child[2 * v + b] が子、cnt[v] が部分木の要素数
child = [-1, -1]
cnt = [0]


def find_node(x, create):
    v = 0
    path = [0]
    for b in range(BITS - 1, -1, -1):
        bit = (x >> b) & 1
        nxt = child[2 * v + bit]
        if nxt == -1:
            if not create:
                return path, False
            nxt = len(cnt)
            child.append(-1)
            child.append(-1)
            cnt.append(0)
            child[2 * v + bit] = nxt
        v = nxt
        path.append(v)
    return path, True


q = int(input())
out = []
for _ in range(q):
    t, x = map(int, input().split())
    if t == 0:
        path, _ = find_node(x, True)
        if cnt[path[-1]] == 0:
            for v in path:
                cnt[v] += 1
    elif t == 1:
        path, ok = find_node(x, False)
        if ok and cnt[path[-1]] == 1:
            for v in path:
                cnt[v] -= 1
    else:
        v = 0
        res = 0
        for b in range(BITS - 1, -1, -1):
            bit = (x >> b) & 1
            same = child[2 * v + bit]
            if same != -1 and cnt[same] > 0:
                v = same
            else:
                v = child[2 * v + (bit ^ 1)]
                res |= 1 << b
        out.append(res)
print("\n".join(map(str, out)))
