b = b"a#b#c"
print(b.find(b"#"), b.find(b"#", 2), b.find(b"#", 2, 4))
print(b.rfind(b"#"), b.rfind(b"#", 0, 3), b.count(b"#", 2))
