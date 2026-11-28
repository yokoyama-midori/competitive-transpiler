# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/deque_operate_all_composite
import sys

input = sys.stdin.readline

MOD = 998244353

# 2 本のスタックによる両端キュー。F の末尾が先頭の要素、B の末尾が末尾の要素。
# 各スタックは、関数 (a, b)（x -> a * x + b）と、底から順に求めた合成を持つ
fa = []
fb = []
fagg_a = []
fagg_b = []
ba = []
bb = []
bagg_a = []
bagg_b = []


def push_front(a, b):
    fa.append(a)
    fb.append(b)
    if fagg_a:
        # 先頭の要素を先に適用し、そのあとに、すでにある合成を適用する
        ra = fagg_a[-1]
        rb = fagg_b[-1]
        fagg_a.append(ra * a % MOD)
        fagg_b.append((ra * b + rb) % MOD)
    else:
        fagg_a.append(a)
        fagg_b.append(b)


def push_back(a, b):
    ba.append(a)
    bb.append(b)
    if bagg_a:
        pa = bagg_a[-1]
        pb = bagg_b[-1]
        bagg_a.append(a * pa % MOD)
        bagg_b.append((a * pb + b) % MOD)
    else:
        bagg_a.append(a)
        bagg_b.append(b)


def clear_all():
    fa.clear()
    fb.clear()
    fagg_a.clear()
    fagg_b.clear()
    ba.clear()
    bb.clear()
    bagg_a.clear()
    bagg_b.clear()


def pop_front():
    if not fa:
        seq = list(zip(ba, bb))
        h = (len(seq) + 1) // 2
        first = seq[:h]
        rest = seq[h:]
        clear_all()
        for a, b in reversed(first):
            push_front(a, b)
        for a, b in rest:
            push_back(a, b)
    fa.pop()
    fb.pop()
    fagg_a.pop()
    fagg_b.pop()


def pop_back():
    if not ba:
        seq = [(fa[i], fb[i]) for i in range(len(fa) - 1, -1, -1)]
        h = (len(seq) + 1) // 2
        front_part = seq[:len(seq) - h]
        back_part = seq[len(seq) - h:]
        clear_all()
        for a, b in reversed(front_part):
            push_front(a, b)
        for a, b in back_part:
            push_back(a, b)
    ba.pop()
    bb.pop()
    bagg_a.pop()
    bagg_b.pop()


q = int(input())
out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        push_front(int(t[1]), int(t[2]))
    elif t[0] == "1":
        push_back(int(t[1]), int(t[2]))
    elif t[0] == "2":
        pop_front()
    elif t[0] == "3":
        pop_back()
    else:
        x = int(t[1])
        if fagg_a:
            x = (fagg_a[-1] * x + fagg_b[-1]) % MOD
        if bagg_a:
            x = (bagg_a[-1] * x + bagg_b[-1]) % MOD
        out.append(x)
print("\n".join(map(str, out)))
