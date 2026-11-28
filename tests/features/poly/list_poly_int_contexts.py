# poly の要素を、整数が必要な場所（添字、range、シフト、ビット演算）と、sum に使う
p = [0] * 4
p[1] = "s"
p[2] = 3
p[3] = True
t = [10, 20, 30, 40]
print(t[p[2]], t[p[3]], t[p[0]])
print(list(range(p[2])))
print(p[2] << 2, p[2] >> 1, p[2] & 6, p[2] | 8, p[2] ^ 1)
print(p[3] & p[3], p[3] | p[3], p[3] ^ p[3], p[3] & 6)
print(sum([p[0], p[2], p[3]]), sum([p[2], p[2]], 10))
try:
    print(t[p[1]])
except TypeError as e:
    print(e)
try:
    print(list(range(p[1])))
except TypeError as e:
    print(e)
try:
    print(p[1] & 1)
except TypeError as e:
    print(e)
w = (1, [0, 0], 2)
w[1][0] = "s"
print(w, w[1][0] + "!")
