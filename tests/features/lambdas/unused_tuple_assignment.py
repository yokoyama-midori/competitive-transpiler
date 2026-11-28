# lambda だけのタプルの代入（a, b = lambda: 1, lambda: 2）で、読まれないほうの lambda は取り除かれる（yukicoder no2924 由来）
a, b = lambda: 1, lambda: 2
print(a())
c, d = lambda x: x + 1, lambda x: x * 2
print(c(1), d(2))
