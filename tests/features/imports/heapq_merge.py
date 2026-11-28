import heapq
from heapq import merge

a = [1, 4, 7, 10]
b = [2, 5, 8]
c = [0, 3, 6, 9, 12]
print(list(heapq.merge(a, b, c)))
print(list(merge(a, b)))
print(list(merge([3, 1, 2], [2, 0])))
print(list(merge(["b", "d"], ["a", "c", "e"])))
print(list(merge([(1, "x"), (3, "z")], [(1, "a"), (2, "y")])))
print(list(merge([], [5, 6])))
for x in merge([1, 3], [2, 4]):
    print(x, end=" ")
print()
print(sum(merge(a, b)), len(list(merge(a, b, c))))
