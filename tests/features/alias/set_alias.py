s = {1, 2}
t = s
t.add(3)
print(s, t, s is t)
u = set(s)
u.add(4)
print(s, u)
