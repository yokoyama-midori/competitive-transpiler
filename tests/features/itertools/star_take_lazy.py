from itertools import starmap, takewhile
from operator import add


def combine(x, y):
    print('called', x, y)
    return x * y


pairs = zip([2, 3, 4], ['a', 'b', 'c'])
items = starmap(combine, pairs)
print('ready')
print(next(items), list(items))
print(list(starmap(add, [(1, 2), (3, 4)])))
print(list(starmap(lambda x, y: x - y, zip(range(3), range(1, 4)))))
source = iter([1, 2, 0, 3, 4])
prefix = takewhile(lambda x: x, source)
print(next(prefix))
print(list(prefix), list(prefix), list(source))
