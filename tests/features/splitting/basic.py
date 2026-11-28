# 変数の分割: 値が流れる範囲が重ならなければ、同じ名前でも、型の違う別の変数として扱える
a = input()
n = int(a)
a = [n, n + 1]
print(a)

x = 1
x = x + 1
x = "now a string"
x = x + "!"
print(x)

t = 0
for k in range(3):
    t = t + k
t = str(t)
print(t + "!")

for i in range(2):
    pass
print(i)
i = "after loop"
print(i)


def f(s):
    s = int(s) * 2
    return s


def g(v):
    v = [v, v]
    return len(v)


print(f("21"), g(7))

r = 5
if r > 3:
    r = r * 2
print(r)

line = "3 4"
parts = line.split()
line = int(parts[0]) + int(parts[1])
print(line, parts)

m = 3
m = str(m)
res = [m + c for c in "ab"]
print(res)

q = "outer"
z = [q for q in range(3)]
print(q, z)
q = 5
print(q + 1)

count = 0
while True:
    count += 1
    if count > 2:
        break
count = "done after " + str(count)
print(count)

lst = [1]
alias = lst
alias += [2]
lst = "rebound"
print(alias, lst)
