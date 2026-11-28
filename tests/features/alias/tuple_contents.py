a = [1]
t = (a, a)
t[0].append(2)
print(t, a)
u = t
a.append(3)
print(u)
