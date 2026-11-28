# 分岐の合流点で、型の違う値が同じ使用に届く場合は、変数を分割できない
c = len(input()) % 2 == 0
if c:
    x = 1
else:
    x = "a"
print(x)
