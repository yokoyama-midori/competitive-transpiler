tests = [("hello world", "o", "0"), ("aaa", "a", "b"), ("aaa", "aa", "b"), ("abc", "", "-"), ("", "", "x"), ("abc", "d", "x"), ("abab", "ab", ""), ("a.b.c", ".", ""), ("xyz", "xyz", "abcdef"), ("banana", "ana", "X")]
for s, a, b in tests:
    print(f"{s!r}", f"{a!r}", f"{b!r}", f"{s.replace(a, b)!r}")
