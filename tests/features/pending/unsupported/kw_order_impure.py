# 期待する失敗: 変換エラー
# 変換器の現在のエラー: 評価順序が変わるため未対応
def f(a, b):
    return a - b
print(f(b=int(input()), a=int(input())))
