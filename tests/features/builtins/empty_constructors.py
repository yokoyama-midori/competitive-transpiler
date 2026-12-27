print(int(), str(), float(), bool())
print(int() + 1, str() + "x", float() / 2, bool() or True)
print(int() == 0, str() == "", float() == 0.0, bool() is False)
print([int()] * 3, [str() for _ in range(2)], [float() for _ in range(2)], [bool() for _ in range(2)])

x = int()
x += 5
s = str()
f = float()
b = bool()
print(x, len(s), s + "a", f * 2.5, not b, b or True)

print(list(map(int, ["1", "2"])), list(map(str, [3, 4])), list(map(float, ["1.5"])), list(map(bool, [0, 1])))
print(isinstance(int(), int), isinstance(str(), str), isinstance(float(), float), isinstance(bool(), bool))
print(type(int()) is int, type(str()) is str, type(float()) is float, type(bool()) is bool)

def shadowed(int, str, float, bool):
    return int(), str(), float(), bool()

print(shadowed(lambda: 7, lambda: "shadow", lambda: 1.5, lambda: True))
