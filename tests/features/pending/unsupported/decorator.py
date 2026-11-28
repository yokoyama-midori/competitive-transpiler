# 期待する失敗: 変換エラー
# 変換器の現在のエラー: デコレータは未対応
def deco(f):
    return f
@deco
def g():
    return 1
print(g())
