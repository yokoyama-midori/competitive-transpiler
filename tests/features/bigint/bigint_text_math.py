# Transpiler option: --bigint
# Converting huge integers to strings, formatting, mixing with
# floats, and math module functions.
import math

big = [3 ** 50, -(7 ** 30), 1 << 70, (1 << 62) + 1, 5, 0, -(1 << 63) - 9, 10 ** 25]

for x in big:
    print(f"{x}|{x:>40}|{x:<40}|{x:^40}|{x:,}|{x:+}|{x:x}|{x:#x}|{x:b}|{x:o}|{x:e}|{x:.3e}|{x:f}|{x:.2f}|{x:030d}")
    print("%d|%10d|%-40d|%x|%X|%s|%r|%o|%e|%.3f|%5.1f" % (x, x, x, x, x, x, x, x, x, x, x))
    print("{}|{:>25}|{:,}|{!r}".format(x, x, x, x), str(x), repr(x), bin(x), oct(x), hex(x), len(str(x)))
    print(str(x).zfill(30), str(x).rjust(30, "*"), len(str(abs(x))), int(str(x)) == x, int(str(x), 10) == x)

# Mixing with floats
for x in big:
    print(float(x), x + 0.5, x * 1.5, x / 3, x / 7.0, x < 1e20, x > 1e20, x == float(x), 1e20 + x, x // 2.5, x % 2.5)
    print(math.sqrt(abs(x)), math.log(abs(x) + 1), math.log10(abs(x) + 1), math.floor(x / 4), math.ceil(x / 4), math.trunc(x / 3), round(x / 3))
    print(int(float(x)), int(x / 7), round(x, -3), round(x, -20), divmod(x, 1000), pow(x, 3, 1000000007), pow(x, 2), x ** 2 % 1000003)

# Integer methods and math
for x in big:
    print(x.bit_length(), x.bit_count(), math.gcd(x, 12), math.isqrt(abs(x)), math.lcm(abs(x) + 1, 6), abs(x) % 7, -x, ~x)
print(math.comb(100, 50), math.perm(30, 15), math.factorial(30), math.prod(big[:3]), math.fsum([float(x) for x in big[:3]]))
print(math.copysign(1, big[1]), math.hypot(3 ** 20, 4 ** 20))

# Strings and integers
print(int("1" + "0" * 40), int("-" + "9" * 30), int("ff" * 20, 16), int("1" * 80, 2), int(" 123456789012345678901234567890 "))
print(chr(65) + str(2 ** 70), "x" * 3 + str(-(2 ** 70)), "%s-%s" % (2 ** 70, -(2 ** 70)), f"{2 ** 70}{-(2 ** 70)}")
print(max(map(int, "123 98765432109876543210 5".split())), sum(int(t) for t in "1 22 333 4444444444444444444444".split()))
print(sorted(str(x) for x in big), sorted(big, key=str)[:3], ",".join(map(str, big[:3])))
