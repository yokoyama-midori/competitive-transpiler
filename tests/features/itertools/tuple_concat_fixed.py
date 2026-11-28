# 可変長の tuple と、固定長の tuple の連結
a = tuple([1, 2, 3])
print(a + (4,), (0,) + a)
