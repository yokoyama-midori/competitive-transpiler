# int と float が混在する値: 3 個以上の引数の max / min、展開で float を代入する、set の要素と dict のキー
INF = float("inf")
dp = [[-INF, -INF] for _ in range(3)]
dp[0][1] = -5
dp[1][0] = 7
# 結果の int と float の表示は、スカラーの max と同じ扱いなので、値の比較で確かめる
print(max(dp[0][0], dp[0][1], dp[1][0], 3) == 7, min(dp[0][0], dp[0][1], dp[1][0], 3) == -INF)
print(max(dp[0][1], dp[1][0], dp[1][1]) == 7, min(dp[0][1], dp[1][0], dp[1][1], 100, -100) == -INF, dp[0], dp[1])


class Box:
    def __init__(self, e):
        self.e = e
        self.items = [e] * 3

    def f(self):
        a, b = self.e, self.e
        a = max(a, self.items[0] + 1)
        return a == INF, b


box = Box(INF)
box.items[1] = 4
print(box.f(), box.items)

# set の要素と dict のキーは、1 == 1.0 で同じ要素になる
s = {1, 2.5}
d = {1: "a", 2.5: "b"}
d[1.0] = "c"
print(len(s), 1 in s, 2.5 in s, 1.0 in s, len(d), d[1], d[1.0], d[2.5])
