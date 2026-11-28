x = 5
ys = [x * i for i in range(3)]
print(ys)
x = "s"
zs = [x + str(i) for i in range(3)]
print(zs)
i = "outer i"
print([i for i in range(3)], i)
