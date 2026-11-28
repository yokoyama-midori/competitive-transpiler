# 期待する失敗: ビルド失敗
# dict.pop(キー, None) の結果を使わずに呼ぶ（既定値の None を、値の型へ変換していない）
cc = {0: 5, 1: 7}
cc.pop(0, None)
c1, c2 = cc.pop(1, 0), cc.pop(2, 0)
print(c1, c2, cc)
