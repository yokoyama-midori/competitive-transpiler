items = (5, 8, 5)
print(items.index(8), items.index(5))
print(items.count(5), items.count(9))
try:
    print(items.index(9))
except ValueError:
    print('not found')
