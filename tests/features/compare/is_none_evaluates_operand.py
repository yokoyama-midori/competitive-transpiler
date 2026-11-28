# x is None、x is not None の x は、結果が型から決まる場合も、評価される（副作用が残る）
def counter():
    print("called")
    return 3


print(counter() is None)
print(counter() is not None)
print((y := counter()) is None, y)
