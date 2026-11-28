# 期待する失敗: 変換エラー
def make_adder(k):
    def add(x):
        return x + k

    return add


add3 = make_adder(3)
add10 = make_adder(10)
print(add3(1), add10(1))
