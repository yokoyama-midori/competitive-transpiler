# 標準入力
n = int(input())
a = list(map(int, input().split()))
x, y = map(int, input().split())
s = input()
print(n, a, x + y, s)
total = 0
for v in a:
    total += v
print(total)
rows = [list(map(int, input().split())) for _ in range(2)]
print(rows)
f = float(input())
print(f * 2)
