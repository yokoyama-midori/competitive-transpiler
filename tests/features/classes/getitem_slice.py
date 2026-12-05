class Sequence:
    def __init__(self, values):
        self.values = values

    def __getitem__(self, key):
        if isinstance(key, slice):
            return self.values[key]
        else:
            return self.values[key]


s = Sequence([10, 20, 30, 40, 50])
print(s[2], s[-1])
print(s[1:4], s[::-2], s[slice(1, None, 2)], s[:])
print(isinstance(slice(1, 4), slice), isinstance(3, slice), type(slice(4)) is slice)

events = []


def bound(value):
    events.append(value)
    return value


print(s[bound(1):bound(5):bound(2)], events)
