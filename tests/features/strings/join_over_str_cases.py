# str.join の引数に str を渡す（1 文字ずつの str を連結する）: 空文字列、式の結果、str のメソッドの結果
s = "hello"
print("-".join(s))
print("-".join(""))
print(",".join(s[1:4]), ",".join(s.upper()), "|".join(s * 2))
print(" ".join(str(12345)))
words = ["ab", "cd"]
print(";".join(w[::-1] for w in words))
print("".join("x" + c for c in "abc"))
