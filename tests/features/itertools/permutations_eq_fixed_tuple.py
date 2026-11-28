from itertools import permutations

for p in permutations([1, 2]):
    print(p == (1, 2))
