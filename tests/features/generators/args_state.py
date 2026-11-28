def chunks(items, size):
    start = 0
    while start < len(items):
        yield items[start:start + size]
        start += size


def pairs(a):
    for i in range(len(a) - 1):
        yield a[i], a[i + 1]


def early(n):
    for i in range(n):
        if i == 3:
            return
        yield i
    yield 100


def with_default(n, step=2):
    k = 0
    while k < n:
        yield k
        k += step


def words(text):
    for w in text.split():
        yield w.upper()


for c in chunks([1, 2, 3, 4, 5, 6, 7], 3):
    print(c)
for p, q in pairs([5, 8, 13, 21]):
    print(p, q)
print(list(early(10)), list(early(2)))
print(list(with_default(7)), list(with_default(7, 3)), list(with_default(7, step=5)))
print(list(words("hello brave new world")))
data = [3, 1, 2]
gen = chunks(data, 2)
data.append(9)
print(list(gen))
