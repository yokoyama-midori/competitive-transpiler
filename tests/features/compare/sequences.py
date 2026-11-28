ls = [[], [1], [1, 2], [1, 3], [2], [1, 2, 3]]
for a in ls:
    for b in ls:
        print(a, b, a < b, a <= b, a == b, a != b, a > b, a >= b)
ts = [(1, 2), (1, 3), (2, 0), (1, 2), (0, 9)]
for a in ts:
    for b in ts:
        print(a, b, a < b, a <= b, a == b, a != b, a > b, a >= b)
ss = [["a"], ["a", "b"], ["b"], []]
for a in ss:
    for b in ss:
        print(a, b, a < b, a == b)
nested = [[1, 2], [1, 2], [2, 1]]
print(nested[0] == nested[1], nested[0] == nested[2], [nested[0]] == [nested[1]])
