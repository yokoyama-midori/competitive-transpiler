# 期待する失敗: 変換エラー
# 空の list を accumulate する（要素の型が決まらない）
from itertools import accumulate

print(list(accumulate([])), list(accumulate([], initial=5)))
