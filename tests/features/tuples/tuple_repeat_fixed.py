def repeats(n):
    print((7,) * n)
    print(n * (2, 4))
    print((True,) * n)

for repeat_count in [-2, 0, 1, 2, 4]:
    repeats(repeat_count)
print((1, 'x') * 2)
print(3 * ('a', 5))
print((1, 2) * False)
print((1, 2) * True)

item = [1]
items = (item,) * 3
items[0].append(2)
print(items, item)

def value():
    print('value')
    return (2, 3)

def count():
    print('count')
    return 2
print(value() * count())
print(count() * value())

import operator
print(operator.mul((3,), 3))
print(operator.mul(2, (4, 5)))
print(() * 4)
