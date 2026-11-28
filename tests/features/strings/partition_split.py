s = "a=b=c"
print(s.partition("="), s.rpartition("="), s.partition("x"), s.rpartition("x"))
h, sep, t = s.partition("=")
print(h, sep, t)
print("a b  c d".split(None, 1), "a b  c d".split(" ", 2), "a,b,,c".split(",", 1), "  a  b  ".split(None, 1))
print("a b c d".rsplit(None, 1), "a,b,c,d".rsplit(",", 2), "a,b".rsplit(","), "  a b ".rsplit())
print("l1\nl2\r\nl3\rl4".splitlines(), "x\n".splitlines(), "".splitlines(), "\n\n".splitlines(), "a\nb\n".splitlines(True))
