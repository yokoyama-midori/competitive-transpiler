# Nested subscript assignment whose inner container is not typed yet must not
# decide that the inner container is a list.
d = {}
for i in [0, 1, 0]:
    if i in d:
        d[i][i] = 10
    else:
        d[i] = {}
        d[i][i] = 10
print(d)

m = {}
for i in [0, 1, 0]:
    if i in m:
        m[i][0] += 1
    else:
        m[i] = [0]
print(m)

s = {}
for c in "aba":
    if c in s:
        s[c]["x"] = 1
    else:
        s[c] = {}
        s[c]["x"] = 1
print(s)
