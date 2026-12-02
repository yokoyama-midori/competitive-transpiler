def part(value, start, stop, step):
    return value[start:stop:step]

a = (2, 4, 6, 8)
for step in [1, 2, -1, -2]:
    print(part(a, 0, 4, step))
    print(part(a, 3, -5, step))
    s = slice(1, 4, step)
    print(a[s])
try:
    print(part(a, 0, 4, 0))
except ValueError as e:
    print(type(e).__name__, str(e))
