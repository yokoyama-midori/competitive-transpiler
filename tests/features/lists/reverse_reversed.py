a = [1, 2, 3, 4]
a.reverse()
print(a)
print(list(reversed(a)), a)
for x in reversed(a):
    print(x, end=" ")
print()
e: list[int] = []
e.reverse()
print(e, list(reversed(e)))
print(list(reversed([1])), list(reversed(["a", "b"])))
