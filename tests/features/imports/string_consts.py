import string
from string import ascii_lowercase as lower, digits

print(string.ascii_lowercase, string.ascii_uppercase, string.ascii_letters)
print(digits, string.digits, string.hexdigits, string.octdigits)
print(repr(string.punctuation), repr(string.whitespace), len(string.printable))
print(lower[3], string.ascii_uppercase[-1], "k" in lower, lower.index("e"), [string.ascii_lowercase[i] for i in range(3)])
print(sorted(set("hello") & set(lower)), string.digits[::-1])
