from itertools import compress

print(list(compress([1, 2, 3, 4], [1, 0, 1, 0])))
print(list(compress("abcd", [1, 1, 0, 0])))
print(list(compress([], [1])))
print(list(compress([1, 2], [])))
