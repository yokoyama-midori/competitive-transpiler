items = ['ab', (1,), [3, 4, 5]]
print(list(map(len, items)))
print(sorted(items, key=len))
items.sort(key=len, reverse=True)
print(items)
