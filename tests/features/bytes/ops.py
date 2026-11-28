b = b"hello world"
print(b, len(b), b[0], b[-1], b[1:4], b[::-1])
print(b + b"!", b * 2, b == b"hello world", b < b"z", b"ell" in b, b"xyz" in b, 111 in b)
print(list(b[:3]), [c for c in b[:3]], sum(b[:3]), max(b), min(b))
print(b.upper(), b.split(), b.split(b"o"), b.replace(b"l", b"L"), b.startswith(b"he"), b.endswith(b"d"))
print(b.find(b"o"), b.rfind(b"o"), b.count(b"l"), b.strip(b"hd"), b"  x  ".strip(), b"  x  ".lstrip(), b"  x  ".rstrip())
print(b"1 2 3".split(), b"a,b,,c".split(b","), b"a\nb\n".splitlines(), b"x".join([b"a", b"b", b"c"]))
print(b.decode(), "abc".encode(), "abc".encode().decode(), b"12".isdigit(), b"ab".isalpha(), b"a b".isspace())
print(int(b"42"), int(b" 7\n"), float(b"2.5"), bool(b""), bool(b"x"), repr(b"a'b"), repr(b'a"b'), str(b"z"))
print(b"\x00\x01\n\t\\", b"ok")
d = {b"k": 1, b"j": 2}
print(d[b"k"], sorted(d), [b"b", b"a"], sorted([b"b", b"a", b"ab"]))
