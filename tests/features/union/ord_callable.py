chars = ['A', 'a', 1]
values = map(ord, chars)
print(next(values), next(values))
try:
    print(next(values))
except TypeError as error:
    print(error)
