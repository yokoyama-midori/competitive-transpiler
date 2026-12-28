# sum over a list of int-or-bool unions, passed as a callable.
def apply(g, xs):
    return g(xs)

mixed = [x != 0 if x % 2 else x for x in [1, 2, 3, 4]]
print(apply(sum, mixed), sum(mixed))
