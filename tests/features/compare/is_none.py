a = 1
b = "s"
c = [1]
d = 1.5
n = None
print(a is None, b is None, c is None, d is None, n is None)
print(a is not None, b is not None, c is not None, d is not None, n is not None)
if a is not None:
    print("a set")
if n is None:
    print("n unset")
