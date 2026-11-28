# 同じ名前の関数を 2 回定義して、どちらも一度も呼ばない（名前を一度も読まない）。引数の型が決まらなくても、通常の実行ができる
def helper(n):
    return [0] * (n + 1)


print("a")


def helper(n):
    return n * 2


print("b")
