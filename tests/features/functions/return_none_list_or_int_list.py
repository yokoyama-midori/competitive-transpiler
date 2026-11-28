# 期待する失敗: ビルド失敗
# None の list を返す経路と、int の list を返す経路がある関数（戻り値の list[Optional[int]] へ、int の list を変換していない）
def f(flag, n):
    if flag:
        return [None] * n
    return list(map(int, "1 2 3".split()))


a = f(False, 3)
b = f(True, 2)
print(a, b)
