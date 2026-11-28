# 連続した代入（a = b = 値）: ユニオン型の変数、float、list の共有、None
cnt = ans = 0
if len("ab") > 1:
    ans = "Handicapped"
else:
    cnt = ans = 5
print(cnt, ans)
a = b = c = 1.5
x = y = [1, 2]
y.append(3)
p = q = 7
q += 1
print(a, b, c, x, y, p, q)
m = n = None
m = 3
print(m, n)
