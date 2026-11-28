si = {1, 2, 2, 3, -1, 0}
ss = {"", "a", "a", "ab"}
sb = {True, False, True}
sf = {1.5, 2.5, 1.5, 0.0}
st = {(1, 2), (2, 1), (1, 2)}
print(sorted(si), len(si), sorted(ss), len(ss), sorted(sb), len(sb), sorted(sf), len(sf), sorted(st), len(st))
print(1 in si, 4 in si, "" in ss, "b" in ss, True in sb, 1.5 in sf, 2.0 in sf, (2, 1) in st, (3, 3) in st)
sl = {frozenset_ for frozenset_ in range(3)}
print(sorted(sl))
