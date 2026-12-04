def values():
    print("start")
    yield 10
    print("middle")
    yield 20
    print("end")


source = values()
e = enumerate(source, 7)
alias = e
print(next(e))
print(next(alias))
print(next(e, None))
print(next(source, None))

a = iter([1, 2, 3])
b = iter([10])
z = zip(a, b)
print(next(z))
print(next(z, None))
print(next(a, None))

for i, value in enumerate(map(int, ["3", "5", "7"]), -2):
    print(i, value)

x = enumerate(values(), 100)
for pair in x:
    print(pair)
    break
print(next(x))
