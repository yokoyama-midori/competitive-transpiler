# 関数（lambda）を、オブジェクトの属性として持つ
class Folder:
    def __init__(self, func, init):
        self.func = func
        self.value = init

    def feed(self, x):
        self.value = self.func(self.value, x)
        return self.value


f = Folder(lambda a, b: a + b, 0)
g = Folder(max, -1)
print([f.feed(x) for x in [1, 2, 3]], [g.feed(x) for x in [3, 1, 4]])
