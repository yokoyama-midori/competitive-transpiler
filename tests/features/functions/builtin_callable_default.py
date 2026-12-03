def explicit(a, b, op=min):
    return op(a, b)

print(explicit(3, 7, min))
print(explicit(3, 7, max))

class Fold:
    def __init__(self, op=min):
        self.op = op
    def apply(self, a, b):
        return self.op(a, b)

print(Fold(max).apply(4, 9))

def both(a, b, op=min):
    return op(a, b)

print(both(3, 8), both(3, 8, max))

calls = []
def make_default():
    calls.append('created')
    return min

def evaluated(a, b, op=make_default()):
    return op(a, b)

print(calls, evaluated(3, 5, max), calls)

def three(a, b, c, op=min):
    return op(a, b, c)

print(three(8, 3, 5), three(8, 3, 5, max))

saved = min

def bound_at_definition(a, b, op=saved):
    return op(a, b)

saved = max
print(bound_at_definition(3, 8), saved(3, 8))
