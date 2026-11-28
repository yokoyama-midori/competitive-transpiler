# next(ジェネレータ式): 最初の要素。既定値を渡すと、要素がないときに、その値になる
xs = [3, 8, 5, 12]
print(next(x for x in xs if x > 4))
print(next((x for x in xs if x > 100), -1))
print(next(x * 2 for x in range(10) if x % 4 == 3))
try:
    next(x for x in xs if x > 100)
except StopIteration:
    print("StopIteration")
