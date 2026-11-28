from math import gcd


def doubled_until_zero(xs):
    out = []
    i = 0
    while (v := xs[i]) != 0:
        out.append(v * 2)
        i += 1
    return out


def reduce_pair(a, b):
    steps = 0
    while (g := gcd(a, b)) != 1:
        a //= g
        steps += 1
    return a, steps


data = [3, 4, 0, 9]
print(doubled_until_zero(data), reduce_pair(12, 18), reduce_pair(7, 5))
if (n := len(data)) > 3:
    print("long", n)
print([y for x in data if (y := x * x) > 10], (b := data[0]) + b, b)
while (last := data.pop()) > 3:
    print("popped", last)
print(last, data)
if (m := max(data, default=0)) and m > 2:
    print("max", m)
words = ["a", "bb", "ccc"]
print([w for w in words if (k := len(w)) >= 2], k)
cache = {}
print(cache.get("k") or cache.setdefault("k", 5), (t := cache["k"] * 2), t)
