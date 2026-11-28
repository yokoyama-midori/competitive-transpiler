# 型から条件の真偽が決まる分岐（None の判定）で、通らない側の本体は、実行されない（型の検査にも回さない）
# yukicoder No.838 の `LIST(N=None)`（N は常に None）、No.318 の `if self.list:`（self.list は常に None）由来


def make(n=None):
    return [1, 2, 3] if n is None else [0] * n   # n は常に None: else 側の range / 掛け算は通らない


def total(n=None):
    if n is None:
        return 100
    return sum(range(n))                          # n は常に None: ここは通らない


class Seg:
    def __init__(self, size, init=None):
        self.size = size
        self.init = init                          # 常に None
        self.data = [0] * size
        if self.init:                             # 常に偽（None）
            for i in range(size):
                self.data[i] = self.init[i]       # None に添字は付けられない: ここは通らない
        if self.init is not None:
            self.data[0] = self.init.total        # 通らない

    def show(self):
        return self.data


print(make(), total(), Seg(3).show(), Seg(2).show())
x = None
if x is None:
    print("None")
else:
    print(x + 1)                                  # x は常に None: ここは通らない
