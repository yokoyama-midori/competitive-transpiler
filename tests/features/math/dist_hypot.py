# math.dist と math.hypot: CPython 3.12 と同じ、2 倍長の演算で誤差を小さくする手順（yukicoder no1936 など）。ランダムな値で、最後の桁まで一致する
import math, random
random.seed(5)
print(math.dist([0, 0], [3, 4]), math.dist((1, 2, 3), (4, 6, 3)), math.dist([1.5, 2.5], [0.5, -1.5]), math.dist((7,), (3,)))
print(math.hypot(3, 4), math.hypot(1e300, 1e300), math.hypot(5e-324, 5e-324), math.hypot(0.0, 0.0), math.hypot(float("inf"), float("nan")), math.hypot(float("nan"), 1.0))
print(math.dist([float("inf"), 0.0], [0.0, 0.0]), math.dist([float("nan"), 0.0], [0.0, 0.0]), math.dist([1e308, 1e308], [-1e308, -1e308]))
bad = 0
for i in range(500):
    a = random.uniform(-1, 1) * 10.0 ** random.randint(-8, 8)
    b = random.uniform(-1, 1) * 10.0 ** random.randint(-8, 8)
    c = random.uniform(-1, 1) * 10.0 ** random.randint(-8, 8)
    d = random.uniform(-1, 1) * 10.0 ** random.randint(-8, 8)
    print(math.hypot(a, b), math.dist([a, b, c], [d, c, a]), math.dist((a, b), (c, d)))
try:
    math.dist([1, 2], [1])
except ValueError:
    print("ValueError")
