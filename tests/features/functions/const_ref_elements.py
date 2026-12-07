positions = [[1, 2], [3]]
for i in range(2):
    p = positions[i]
    print(len(p))

before = []
before.append([4, 5])
q = before[0]
print(len(q))

mut = [[1], [2]]
r = mut[0]
mut.append([3])
print(len(r), len(mut))

element = [[1], [2]]
e = element[0]
element[0] = [9]
print(len(e))

outside = [[7]]
for i in range(1):
    u = outside[0]
print(len(u))
