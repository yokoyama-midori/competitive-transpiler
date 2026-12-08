x: list[int] | None = [1]
x += [2, 3]
print(x)

y: list[int] | None = [4]
y.extend([5])
print(y)

z: set[int] | None = {1}
z |= {2}
print(sorted(z))
