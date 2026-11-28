# 期待する失敗: 変換エラー
# 変換器の現在のエラー: 関数 f の引数 b が渡されていません
def f(a, b, c=0):
    return a + b + c
print(f(1, c=2))
