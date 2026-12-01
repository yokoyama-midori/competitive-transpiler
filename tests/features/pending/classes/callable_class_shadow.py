# 期待する失敗: 変換エラー
# クラス属性の関数をインスタンスの属性で上書きすると、生の関数と束縛された関数のどちらになるかが実行時に決まる


def combine(self, a, b):
    return a + b


class A:
    op = combine

    def set(self):
        self.op = combine


a = A()
a.set()
print(a.op is not None)
