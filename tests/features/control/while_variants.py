i = 0
while i < 5:
    i += 1
print(i)
n = 27
steps = 0
while n != 1:
    n = n // 2 if n % 2 == 0 else 3 * n + 1
    steps += 1
print(steps)
j = 0
while True:
    j += 3
    if j > 10:
        break
print(j)
k = 0
total = 0
while k < 10:
    k += 1
    if k % 2:
        continue
    total += k
print(total)
stack = [1, 2, 3]
while stack:
    print(stack.pop())
words = ["a", "bb", "ccc"]
idx = 0
while idx < len(words) and len(words[idx]) < 3:
    idx += 1
print(idx)
a = 10
b = 3
while a >= b:
    a -= b
print(a)
x = 100
while x:
    x //= 3
print(x)
count = 0
while count < 3:
    count += 1
    inner = 0
    while inner < 5:
        inner += 1
        if inner == 2:
            break
    print(count, inner)
