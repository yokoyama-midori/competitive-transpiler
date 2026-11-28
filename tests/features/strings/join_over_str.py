# 期待する失敗: 変換エラー（join の引数に str を渡す形に対応していない）
# str.join の引数は、str のほかに、str を要素とする反復可能オブジェクトでもよい。str を渡すと、1 文字ずつ連結する
s = "abc"
print("#".join(s))
print("".join(s))
t = "#" + "#".join(s) + "#"
print(t, len(t))
