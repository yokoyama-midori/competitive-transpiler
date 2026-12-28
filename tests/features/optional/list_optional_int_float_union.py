# Lists mixing None, int, and float keep None and distinguish int from float
a = [None, 2]
b = [1.5]
print(a + b, b + a)
print([None, 2, 1.5])
