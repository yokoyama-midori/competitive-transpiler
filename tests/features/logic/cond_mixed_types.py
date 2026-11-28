# 条件の and / or は真偽だけを使うので、被演算子の型が違っていてよい
xs = [1, 2]
n = 3
if xs and n > 2:
    print("a")
if not xs or n > 5:
    print("b")
else:
    print("c")
while xs and n > 0:
    xs.pop()
    n -= 1
print(len(xs), n)
s = "abc"
d = {1: 2}
print("x" if s and d and n == 1 else "y")
print([i for i in range(5) if xs or i % 2 == 0 and d])
assert xs or d, "unreachable"
print(not (xs and n))
