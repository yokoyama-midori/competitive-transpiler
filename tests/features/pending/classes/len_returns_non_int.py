# 期待する失敗: 変換エラー
# Calling __len__ directly returns the raw value. Only len() requires an integer index.
class Shelf:
    def __init__(self):
        self.books = ["a", "b", "c", "d"]

    def __len__(self):
        return len(self.books)


class Caption:
    def __len__(self):
        return "four"


class Dimensions:
    def __len__(self):
        return (2, 2)


class Unknown:
    def __len__(self):
        return None


print(len(Shelf()))
print(Caption().__len__(), Dimensions().__len__(), Unknown().__len__())
try:
    print(len(Caption()))
except TypeError:
    print("invalid caption")
try:
    print(len(Dimensions()))
except TypeError:
    print("invalid dimensions")
try:
    print(len(Unknown()))
except TypeError:
    print("unknown length")
