a = [1, 2, 3]
a.extend(a)
print(a)
a += a
print(a)
b = [1, 2]
b.append(len(b))
b.insert(0, b[-1])
print(b)
