d = {}
d["a"] = [1, [], 1]
d["a"][1].append(7)
d["a"][1].append(9)
n, lst, c = d["a"]
print(lst[1] - lst[0] - 1, n, c)
