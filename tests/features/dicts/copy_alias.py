a = {"k": 1}
b = a
c = a.copy()
b["k"] = 2
c["k"] = 3
print(a, b, c)
nested = {"l": [1]}
shallow = nested.copy()
shallow["l"].append(2)
shallow["new"] = [9]
print(nested, shallow)


def mutate(d):
    d["added"] = 1


mutate(a)
print(a, b)
d2 = {}
d3 = d2
d3[1] = 2
print(d2, len(d2))
