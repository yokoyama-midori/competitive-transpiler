c = [[] for i in range(2)]
c[0] = "abc"
c[1] = "de"
print(c[0][0], c[1][1])

x: list[int] | str = [1, 2]
print(x[1])
x = "abc"
print(x[1])
