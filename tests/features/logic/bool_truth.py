# 真偽値。任意の型が条件に使え、and / or はオペランドの値を返す
print(not 0, not 1, not "", not "a", not [0])
print(0 or 5, 3 or 5, 0 and 5, 3 and 5)
print("" or "x", "a" and "b", 0.0 or 2.5)
print([] or [1, 2])
x = 5
if x:
    print("truthy")
if not 0.0:
    print("zero float is falsy")
print(bool(0), bool(2), bool(""), bool([1]), bool(0.5))
print(True and False, True or False, not True)
s = "abc"
n = 0
while s:
    s = s[1:]
    n += 1
print(n)
items = [1, 2]
while items:
    items.pop()
print(items == [], len(items))
