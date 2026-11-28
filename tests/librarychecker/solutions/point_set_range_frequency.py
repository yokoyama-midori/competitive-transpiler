# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/point_set_range_frequency
import sys

input = sys.stdin.readline

n, q = map(int, input().split())
a = list(map(int, input().split()))

# オフライン処理。値ごとに、「位置の追加・削除」と「区間の個数の問い合わせ」を、時刻順に並べる
events = {}


def add_event(x, event):
    if x not in events:
        events[x] = []
    events[x].append(event)


for i, x in enumerate(a):
    add_event(x, (0, i, 0, 0))
cur = a[:]
num_queries = 0
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        k = int(t[1])
        v = int(t[2])
        add_event(cur[k], (1, k, 0, 0))
        add_event(v, (0, k, 0, 0))
        cur[k] = v
    else:
        add_event(int(t[3]), (2, int(t[1]), int(t[2]), num_queries))
        num_queries += 1

tree = [0] * (n + 1)


def add(i, x):
    i += 1
    while i <= n:
        tree[i] += x
        i += i & -i


def prefix(i):
    s = 0
    while i > 0:
        s += tree[i]
        i -= i & -i
    return s


ans = [0] * num_queries
for x in events:
    evs = events[x]
    for kind, p, r, idx in evs:
        if kind == 0:
            add(p, 1)
        elif kind == 1:
            add(p, -1)
        else:
            ans[idx] = prefix(r) - prefix(p)
    # 後片付け: この値の位置を、すべて取り除く
    for kind, p, r, idx in evs:
        if kind == 0:
            add(p, -1)
        elif kind == 1:
            add(p, 1)
print("\n".join(map(str, ans)))
