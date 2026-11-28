# None を被演算子に持つ二項演算は、Python と同じ TypeError になる（両辺は、評価される）
for k in range(3):
    try:
        if k == 0:
            [] * None
        elif k == 1:
            print(None + 1)
        else:
            print(1 - None, "x")
    except TypeError as e:
        print(e)
try:
    print("a" * None)
except TypeError as e:
    print(e)
