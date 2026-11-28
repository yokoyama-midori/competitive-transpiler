# None を返す組み込みのメソッド（append、add、sort、update など）の値を使う
s = {1, 2}
print(s.add(5))
print(sorted(s))
l = [3]
print(l.append(4), l.sort(), l.reverse())
d = {}
print(d.update({1: 2}), d.clear())
