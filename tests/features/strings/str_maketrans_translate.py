# str.maketrans and str.translate: string and dict tables, deletion,
# replacement lengths, and Unicode characters.
print("abc".translate(str.maketrans("abc", "xyz")))
print("banana".translate(str.maketrans("an", "12", "n")))
print("a.b.c".translate(str.maketrans(".", "/")))
print("café".translate(str.maketrans("é", "e")))
print("αβγ".translate(str.maketrans("αβ", "xy")))
print("a😀b".translate(str.maketrans("😀", "!")))
print("abc".translate(str.maketrans({"a": "😀"})))

t = str.maketrans("ab", "xy", "c")
print(t, len(t), t[97], t[99])
for w in ["cab", "baba", "zzz"]:
    print(w.translate(t))

d = str.maketrans({"a": "XY", "b": None})
print(d)
print("abc".translate(d))

i = str.maketrans({"a": ord("b")})
print(i)
print("abc".translate(i))

print("abc".translate({97: "XY", 98: None}))
print("abc".translate({97: 98}))
print("abc".translate({ord("a"): 0x3B1}))
print("aαβγ".translate({ord("α"): "A", ord("β"): None}))
print("abc".translate({}))
print("abc".translate(str.maketrans({})))
mixed = str.maketrans({97: "X", "b": "Y"})
print(mixed)
print("abc".translate(mixed))
print("abc".translate({97: "X", 98: 99}))
print("abc".translate({97: 98, 98: None}))
