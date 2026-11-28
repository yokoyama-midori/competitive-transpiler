a = {1, 2}
b = None
for x in [1]:
    b = {2, 3}
a.update(b)
print(sorted(a))
c = [1]
d = None
for x in [1]:
    d = [2, 3]
c.extend(d)
print(c, a.union(b) == a, sorted(a.intersection(b)), ",".join(["x", "y"]) + str(len(d)))
e = None
for x in [1]:
    e = "q"
print("-".join([e, "w"]), e.upper(), "abc".find(e), "xqy".replace(e, "!"))
