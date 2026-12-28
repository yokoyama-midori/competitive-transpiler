# A value of tuple[T, ...] is converted element by element when the variable
# or container element type widens to another element type.
p = [tuple([1, 2])]
q = p[:]
q.append(("a", "b"))
print(p, q)

r = tuple([3, 4])
r = tuple(["c", "d"])
print(r)
