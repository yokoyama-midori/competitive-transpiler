num = list()
for i in range(3):
    num.append(i * 2)
print(num)
G = [list() for _ in range(4)]
G[1].append(5)
G[3].append(6)
G[3].append(7)
print(G)
d = dict()
d["a"] = 1
s = set()
s.add(2)
print(d, s, list("abc"), list((1, 2)), list(range(3)))
