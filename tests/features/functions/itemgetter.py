from operator import itemgetter

unused = itemgetter(0)

pairs = [(2, "b"), (1, "a"), (1, "c")]
print(sorted(pairs, key=itemgetter(0)))
print(sorted(pairs, key=itemgetter(1)))
get = itemgetter(0)
print([get(p) for p in pairs])
both = itemgetter(0, 1)
print([both(p) for p in pairs])
d = {"x": 10}
getx = itemgetter("x")
print(getx(d))
