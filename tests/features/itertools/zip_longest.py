from itertools import zip_longest

print(list(zip_longest([1, 2], [3], fillvalue=0)))
print(list(zip_longest([1], [2, 3, 4], fillvalue=0)))
