# 期待する失敗: 変換エラー
# 空の list リテラルに max(key=) を使う（実行時エラーになる。型を決められない）
print(max([1], key=lambda x: x))
print(max([], key=lambda x: x))
