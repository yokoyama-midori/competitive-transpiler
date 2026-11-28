n = 300000
s = set()
for i in range(n):
    s.add(i * 7 % 100003)
print(len(s))
dups = 0
seen = set()
for i in range(n):
    x = i * 13 % 50021
    if x in seen:
        dups += 1
    seen.add(x)
print(dups, len(seen))
for i in range(0, 50021, 3):
    seen.discard(i)
print(len(seen), sum(seen) % 1000003)
print(len(s & seen), len(s | seen), len(s - seen), len(s ^ seen))
