s = "abc"
print(f"{s:5}| {s:>5}| {s:^5}| {s:<5}| {s:*^7} {s:.2} {s:5.1}| {s:05}")
print(f"{s!r:>8} {s!r} {s!s:^6}|")
name = "x"
print(f"[{name:10}] [{name:>10}] {name:s}")
print(f"{'':3}|{'ab':3}|")
lst = [1, 2]
print(f"{lst} {len(lst):3}")
print(f"{{}} {{{s}}}")
