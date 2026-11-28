# list += 反復できる値（tuple、str、set、dict、range、ジェネレータ）は、extend と同じ（yukicoder no3386、no3650、no2323 など）
a = [1]
a += (2, 3)
a += [4]
a += {5}
a += range(6, 8)
a += (x * 2 for x in range(2))
a += {9: 0}
b = ["x"]
b += "yz"
b += ("w",)
c = [[1]]
c += ([2],)
G = [[] for _ in range(3)]
G[0] += 5,
G[0] += (6, 7)
G[2] += [8]
print(a, b, c, G)
