# if / elif / else、while、break / continue、入れ子のループ
def classify(n):
    if n < 0:
        return "neg"
    elif n == 0:
        return "zero"
    elif n < 10:
        return "small"
    else:
        return "big"


for v in [-5, 0, 3, 42]:
    print(v, classify(v))

i = 0
total = 0
while i < 10:
    i += 1
    if i % 2 == 0:
        continue
    if i > 7:
        break
    total += i
print(i, total)

for a in range(3):
    for b in range(3):
        if b > a:
            break
        print(a, b)

for k in range(5):
    pass
print(k)

x = 10
while True:
    x -= 3
    if x < 0:
        break
print(x)
