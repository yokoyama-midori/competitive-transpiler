from itertools import combinations, combinations_with_replacement

print(list(combinations([1, 2, 3, 4], 2)), list(combinations("abc", 3)), list(combinations([1, 2], 3)))
print(list(combinations(range(4), 0)), len(list(combinations(range(10), 3))))
print(list(combinations_with_replacement([1, 2, 3], 2)), list(combinations_with_replacement("ab", 3)))
for i, j in combinations(range(3), 2):
    print(i, j, end=";")
print()
for a, b, c in combinations([5, 6, 7, 8], 3):
    print(a + b + c, end=" ")
print()
xs = [3, 1, 2]
print(max(sum(c) for c in combinations(xs, 2)), min(combinations(xs, 2)), sorted(combinations(xs, 2)))
cnt = 0
for c in combinations(range(6), 3):
    if sum(c) % 2 == 0:
        cnt += 1
print(cnt)
