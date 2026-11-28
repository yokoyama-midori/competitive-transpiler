data = open(0).read().split()
n = int(data[0])
a = list(map(int, data[1:1 + n]))
print(n, a, sum(a))
