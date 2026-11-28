a = [1, 2, 3, 4, 5, 6]
print(a.pop(), a)
print(a.pop(0), a)
print(a.pop(-1), a)
print(a.pop(1), a)
print(a.pop(-2), a)
while a:
    print(a.pop())
print(a, len(a))
b = [[1], [2, 3]]
x = b.pop()
x.append(99)
print(b, x)
c = ["a", "b", "c"]
print(c.pop(), c.pop(0), c)
