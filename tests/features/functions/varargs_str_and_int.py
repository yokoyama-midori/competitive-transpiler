# 可変長引数に、int と str を渡す
def show(*args):
    print(" ".join(map(str, args)))


show(-1)
show("".join("ab"))
show(1, "x")
