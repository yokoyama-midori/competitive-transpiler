import re

m = re.match(r"(?P<a>\d+)-(?P<b>[a-z]+)", "42-xyz")
assert m is not None
print(m[0], m[1], m[2], m["a"], m["b"], int(m[1]) + 1, len(m[2]))
print(re.search(r"(\w)(\d)?", "a")[2])
