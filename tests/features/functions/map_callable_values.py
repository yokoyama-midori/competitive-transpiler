def read_values(text, convert=int, collect=list):
    return collect(map(convert, text.split()))

def read_floats(text):
    return read_values_float(text, float)

def read_values_float(text, convert):
    return list(map(convert, text.split()))

def add(a, b):
    return a + b

def positive(x):
    return x > 0

def combine(fn, predicate):
    return list(filter(predicate, map(fn, [-2, 1, 4], [1, 2, 3])))

print(read_values("1 2 3"))
print(read_floats("1.5 2.5"))
print(combine(add, positive))
