class Item:
    def __init__(self, value):
        self.value = value


a = list[int]()
a.append('text')
b = list[int]((1, 2))
c = set[int]()
c.add('word')
d = dict[str, int]()
d['x'] = 'value'
e = tuple[int, ...]((3, 4))
f = list[Item]()
f.append(Item(7))
print(a, b, sorted(c), d, e, f[0].value)
