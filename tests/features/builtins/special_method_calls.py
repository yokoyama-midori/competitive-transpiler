# 組み込み型の値に対する、特殊メソッドの明示的な呼び出し（演算子や組み込み関数と同じ結果になるもの）。
# ユーザーのクラスの __repr__ の中で、組み込み型の __repr__() を呼ぶ形も含む
print((1).__add__(2), (7).__sub__(3), (3).__mul__(4), (7).__floordiv__(2), (7).__mod__(3), (2).__pow__(5))
print((6).__and__(3), (6).__or__(3), (6).__xor__(3), (1).__lshift__(4), (64).__rshift__(2))
print((1).__truediv__(2), (1.5).__add__(2), (1.5).__mul__(2.0), (2.5).__floordiv__(1), (7.5).__mod__(2), (2.0).__pow__(3))
print((5).__eq__(5), (5).__ne__(5), (5).__lt__(6), (5).__le__(5), (5).__gt__(6), (5).__ge__(6))
print((1.5).__lt__(2.5), "a".__lt__("b"), [1, 2].__eq__([1, 2]), (1, 2).__gt__((1, 1)), "x".__ne__("y"), {1}.__eq__({1}))
print("a".__add__("b"), "ab".__mul__(2), [1].__add__([2]), [1, 2].__mul__(2), (1,).__add__((2,)))
print([5, 6].__getitem__(1), "abc".__getitem__(-1), {1: 'x'}.__getitem__(1), (7, 8).__getitem__(0))
print([1, 2, 3].__getitem__(slice(1, 3)), "abc".__getitem__(slice(None, None, -1)))
print([1, 2].__contains__(2), "ab".__contains__("b"), {1: 2}.__contains__(3), {1, 2}.__contains__(1), (1, 2).__contains__(5))
print((3).__hash__(), "ab".__hash__() == hash("ab"), (1, 2).__hash__() == hash((1, 2)), (1.5).__hash__() == hash(1.5))
print((0).__bool__(), (5).__bool__(), (0.0).__bool__(), (3).__int__(), (3).__float__(), (2.7).__int__())
print((-4).__abs__(), (4).__neg__(), (4).__pos__(), (5).__invert__(), (-2.5).__abs__(), (2.5).__neg__())
x = [3, 1]
print(x.__len__() + x.__getitem__(0), x.__repr__() + "!", x.__contains__(1) and x.__eq__([3, 1]))

# 表示の細部（引用符を含む文字列、入れ子、set と dict、呼び出しの連鎖）
a = [1, 2, 3]
print(a.__repr__(), a.__str__(), a.__len__())
s = "ab'c"
print(s.__repr__(), s.__str__(), s.__len__())
print((1, 2).__repr__(), {1: 2}.__repr__(), {3}.__str__(), (5).__repr__(), (1.5).__str__(), True.__repr__())
print([[1], [2, 3]].__repr__(), "x".__repr__().__len__())


# ユーザーのクラスの __repr__ の中で、組み込み型の __repr__() を呼ぶ
class Tree:
    def __init__(self, seq):
        self.data = seq

    def __repr__(self):
        return self.data.__repr__()


t = Tree([0, 1, 2])
print(t, repr(t), str(t), [t])
print(t.__repr__())
