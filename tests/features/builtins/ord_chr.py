print(ord("a"), ord("A"), ord("0"), ord(" "), ord("~"))
print(chr(97), chr(65), chr(48), chr(32), chr(126))
print(ord(chr(200)), ord("é"), ord("あ"), chr(12354), chr(0x1F600) == "😀")
s = "hello"
print([ord(c) - ord("a") for c in s])
print("".join(chr(ord(c) + 1) for c in s))
print("".join(chr((ord(c) - 97 + 3) % 26 + 97) for c in "xyz"))
print(chr(ord("a") + 25), sum(ord(c) for c in "abc"))
