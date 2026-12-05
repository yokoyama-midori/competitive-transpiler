class Series:
    def __init__(self, values):
        self.values = values

    def __getitem__(self, key):
        if isinstance(key, slice):
            return Series(self.values[key])
        else:
            return self.values[key]


s = Series([10, 20, 30, 40])
a = s[1]
b = s[1:3]
print(a, b.values)
