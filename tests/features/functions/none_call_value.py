# None を返す関数の呼び出しの値（None）を、変数に入れたり、比べたり、表示したりする
def greet(name):
    print("hello", name)


r = greet("a")
print(r)
print(r is None)
if (s := greet("b")) is not None:
    print("not none")
else:
    print("none", s)
print(greet("c"))
