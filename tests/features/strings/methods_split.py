tests = ["a b c", "  a  b   c  ", "", "   ", "abc", "a\tb\nc d", "one"]
for s in tests:
    print(f"{s!r}", s.split())
for s, sep in [("a,b,c", ","), (",a,,b,", ","), ("", ","), ("abc", ","), ("a--b----c", "--"), ("aXbXc", "X"), ("abc", "abc"), ("aaa", "a"), ("a b", " ")]:
    print(f"{s!r}", f"{sep!r}", s.split(sep))
