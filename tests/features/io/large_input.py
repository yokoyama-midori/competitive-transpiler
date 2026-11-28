n = int(input())
xs = list(map(int, input().split()))
print(n, len(xs), sum(xs), max(xs), min(xs))
total = 0
for x in xs:
    total += x * x % 1000
print(total)
ys = sorted(xs, reverse=True)
print(ys[:3], ys[-3:])
