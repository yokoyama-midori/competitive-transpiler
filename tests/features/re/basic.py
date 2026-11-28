import re

m = re.match(r"(\d+)-(\d+)", "123-456 rest")
if m:
    print(m.group(), m.group(0), m.group(1), m.group(2), m.groups(), m.span(), m.start(2), m.end(1))
print(re.match(r"\d+", "abc"))
print(re.search(r"\d+", "abc 42 def 7").group())
print(re.fullmatch(r"[a-z]+", "hello") is not None, re.fullmatch(r"[a-z]+", "hello1") is not None)
print(re.findall(r"\d+", "a1 b22 c333"))
print(re.findall(r"(\d)(\w)", "1a 2b 3c"))
print(re.findall(r"(\d)", "1a 2b 3c"))
print(re.sub(r"\D", "", "ab12cd34"))
print(re.sub(r"(\w+)@(\w+)", r"\2 at \1", "user@example other@site"))
print(re.sub(r"\s+", " ", "a   b \t c"), re.sub("x*", "-", "abxd"))
print(re.split(r"\s+", "a b   c"), re.split(r"[,;]", "a,b;c"), re.split(r"(,)", "a,b,c"), re.split(r",", "a,b,c", 1))
print(re.subn(r"a", "b", "banana"))
print(re.escape("a.b*c"))
