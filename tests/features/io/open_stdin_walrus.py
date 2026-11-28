# open(x := 0): 標準入力を開き、x に 0 を代入する
_, *rest = open(x := 0)
print(x, rest)
