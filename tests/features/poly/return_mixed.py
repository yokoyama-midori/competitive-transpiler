def find(items, key):
    for i, x in enumerate(items):
        if x == key:
            return i
    return "missing"


print(find([4, 5, 6], 5), find([4, 5, 6], 9))
r = find([1], 1)
print(r == 0, r != "missing")
