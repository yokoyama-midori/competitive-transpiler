# Concatenating lists whose tuple elements have different lengths widens the
# element type to a tuple whose length is decided at runtime.
a = [(1, 2, 3)]
b = [(4, 5)]
a += b
print(a)
a += [(6, 7)]
print(a, len(a))
c = [(1, 2)] + [(3, 4, 5)]
print(c)
