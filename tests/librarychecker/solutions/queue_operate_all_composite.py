# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/queue_operate_all_composite
import sys

input = sys.stdin.readline

MOD = 998244353

q = int(input())
# 2 本のスタックによるキュー。関数 (a, b) は x -> a * x + b
back_a = []
back_b = []
back_agg_a = 1
back_agg_b = 0
front_a = []
front_b = []
front_agg_a = [1]
front_agg_b = [0]
out = []
for _ in range(q):
    t = input().split()
    if t[0] == "0":
        a = int(t[1])
        b = int(t[2])
        back_a.append(a)
        back_b.append(b)
        back_agg_a, back_agg_b = a * back_agg_a % MOD, (a * back_agg_b + b) % MOD
    elif t[0] == "1":
        if not front_a:
            # 後ろのスタックを、前のスタックへ移す（先頭の関数が、スタックの一番上になる）
            while back_a:
                a = back_a.pop()
                b = back_b.pop()
                ra = front_agg_a[-1]
                rb = front_agg_b[-1]
                front_a.append(a)
                front_b.append(b)
                # この関数を先に適用し、その後にすでに積んだ関数を適用する
                front_agg_a.append(ra * a % MOD)
                front_agg_b.append((ra * b + rb) % MOD)
            back_agg_a = 1
            back_agg_b = 0
        front_a.pop()
        front_b.pop()
        front_agg_a.pop()
        front_agg_b.pop()
    else:
        x = int(t[1])
        x = (front_agg_a[-1] * x + front_agg_b[-1]) % MOD
        x = (back_agg_a * x + back_agg_b) % MOD
        out.append(x)
print("\n".join(map(str, out)))
