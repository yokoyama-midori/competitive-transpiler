# 期待する失敗: ビルド失敗
# str か list[int] を受ける引数で、isinstance の枝の中の list(map(ord, seq))（ユニオン型の要素を ord に渡す）
class H:
    def __init__(self, seq):
        if isinstance(seq, str):
            self.s = seq = list(map(ord, seq))
        else:
            self.s = seq
        self.n = len(seq)


h1 = H("abc")
h2 = H([1, 2, 3])
print(h1.s, h2.s, h1.n)
