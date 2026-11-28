# 期待する失敗: 変換エラー
# 空の list を chain.from_iterable に渡す（要素の型が決まらない）
from itertools import chain

print(list(chain.from_iterable([])) == [])
