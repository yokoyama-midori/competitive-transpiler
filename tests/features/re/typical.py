import re
import sys

pattern = r"^(\d+) (\d+)$"
for line in ["3 4", "10 20", "x y"]:
    result = re.match(pattern, line)
    if not result:
        print("format error:", line)
        continue
    a, b = int(result.group(1)), int(result.group(2))
    print(a + b)

digits = re.compile(r"\d+")
nums = list(map(int, digits.findall("a1b22c333")))
print(nums, sum(nums))
n, r = map(int, re.findall(r"\d+", "5 and 9"))
print(n * r)
word = re.compile(r"(\w+)=(\w+)")
pairs = {}
for k, v in word.findall("a=1 b=2 c=3"):
    pairs[k] = int(v)
print(sorted(pairs.items()))
mm = re.search(r"(\d+)ms", "took 250ms")
assert mm is not None
print(int(mm.group(1)) * 2)
s = "2024-05-17"
y, mo, d = map(int, re.split("-", s))
print(y, mo, d)
print(re.sub(r"[^0-9]", "", "tel: 03-1234-5678"), re.sub(r"\D", "", "a1b2"))
m2 = re.match(r"(?P<key>\w+):\s*(?P<val>.*)", "name: Alice Smith")
if m2 is not None:
    print(m2.group("key"), m2.group("val"), m2.groupdict())
tokens = re.findall(r"\d+|[+*/()-]", "12+(3*45)-6")
print(tokens)
