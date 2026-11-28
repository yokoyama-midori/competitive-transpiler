d = {}
for k in [5, 3, 9, 1, 7]:
    d[k] = k * k
print(d)
del d[3]
d[3] = 0
print(d)
d[5] = -1
print(d, list(d))
d2 = {"b": 1, "a": 2}
d2.update({"c": 3, "a": 20})
print(d2)
big = {}
for i in range(100):
    big[i] = i
for i in range(0, 100, 2):
    del big[i]
print(len(big), list(big)[:5], list(big)[-3:])
for i in range(0, 10, 2):
    big[i] = -i
print(list(big)[-5:])
d3 = {1: "a"}
d3.pop(1)
d3[2] = "b"
d3[1] = "c"
print(d3, list(d3.keys()), list(d3.values()), list(d3.items()))
