from itertools import product
import itertools

print(list(product([1, 2], "ab")), list(product([1, 2], [3], [4, 5])))
print(list(product(range(2), repeat=2)), list(product("ab", repeat=3))[:4], len(list(product([0, 1], repeat=4))))
print(list(product([1, 2])), list(product([], [1])), list(itertools.product([1.5], [True])))
n = 3
for bits in product([0, 1], repeat=n):
    print(bits, sum(bits), end=" | ")
print()
for x, y in product(range(2), range(3)):
    print(x * 10 + y, end=" ")
print()
for t in product("xy", repeat=n):
    print("".join(t), end=" ")
print()
total = 0
for a, b, c in product([1, 2], repeat=3):
    total += a * b * c
print(total, sorted(product([2, 1], [4, 3]))[0])
