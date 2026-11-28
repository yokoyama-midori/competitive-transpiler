# 先に作ったリストの要素を、別の型の値で上書きする: 要素の型が食い違うと、リストの要素は poly（実行時に型を判別する値）になる
H = int(input())
S = [0] * H
for i in range(H):
    S[i] = input()
print(S)
print(S[0][0], S[1][1:], len(S[1]), S[0].upper(), S[1].split("b"))
print("-".join(S), S[0] == "abc", S[0] != "x")
n = [0] * 3
for i in range(3):
    n[i] = str(i * 11)
print(int(n[1]) + int(n[2]), "".join(n), n)
used = [0] * 4
used[1] = True
used[3] = True
print(used, sum(1 for u in used if u))
g = [[0] * 3 for _ in range(2)]
g[0][1] = "x"
g[1][2] = "y"
print(g, g[0][1] + g[1][2])
ans = [-1] * 4
for i, c in enumerate("wxyz"):
    ans[i] = c
print(*ans, sep="")
for v in S:
    print(v)
