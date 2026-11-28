# タプルの展開で、要素の型が食い違うリストの要素へ代入する（あとで同じ要素へ、別の型の値を代入する）
n = 3
tags = [None] * n
vals = [None] * n
for i in range(n):
    tags[i], vals[i] = ("+-*"[i], str(i * 10))
    vals[i] = int(vals[i])
print(tags, vals)
total = 0
for i in range(n):
    if tags[i] == "+":
        total += vals[i]
    elif tags[i] == "-":
        total -= vals[i]
    else:
        total += vals[i] * 2
print(total)
