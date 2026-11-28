# dict.get(キー, None) と dict.pop(キー, None): キーがなければ None、あれば値（結果は Optional）
d = {0: 5, 1: 7, 2: 9}
x = d.get(5, None)
y = d.get(0, None)
print(x, y, d.get(1, None) is None)
a = d.pop(1, None)
b = d.pop(8, None)
d.pop(0, None)
print(a, b, d)
if d.pop(2, None) is not None:
    print("popped")
print(d.pop(3, 100), d.get(4, 200), len(d))
