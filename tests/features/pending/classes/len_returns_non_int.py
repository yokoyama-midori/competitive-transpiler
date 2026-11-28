# 期待する失敗: 変換エラー
# __len__ が int 以外を返すと、len() は実行時に TypeError になる。変換器は、この形を、変換エラーにしている（MicroPython の builtin_len_user 由来）

class A:
    def __len__(self):
        return 3


print(len(A()))


class B:
    def __len__(self):
        return None


try:
    len(B())
except TypeError:
    print("TypeError")


class C:
    def __len__(self):
        return ""


try:
    len(C())
except TypeError:
    print("TypeError")


class D:
    def __len__(self):
        return ()


try:
    len(D())
except TypeError:
    print("TypeError")
