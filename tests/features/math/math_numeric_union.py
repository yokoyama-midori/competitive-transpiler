# math functions with numeric union arguments: int and float arms use
# the function's normal conversion, and an invalid arm raises TypeError
# only when that arm is active.
import math


def number(kind):
    if kind == 0:
        return 4
    return 2.5


for kind in range(2):
    x = number(kind)
    print(
        math.sqrt(x),
        math.floor(x),
        math.ceil(x),
        math.trunc(x),
        math.fabs(x),
        math.isinf(x),
        math.isfinite(x),
        math.isnan(x),
    )
    print(
        0 * x,
        math.exp(0 * x),
        math.sin(0 * x),
        math.cos(0 * x),
        math.log(x, 2),
        math.pow(x, 2),
        math.atan2(x, 2),
        math.copysign(x, -1),
        math.isclose(x, 2.5),
        math.hypot(x, 3),
        math.hypot(1, x),
        math.degrees(x),
        math.radians(x),
        math.log2(x),
        math.log10(x),
        math.modf(x),
    )


def integral(kind):
    if kind == 0:
        return 6
    return True


for kind in range(2):
    x = integral(kind)
    print(
        math.gcd(x, 18),
        math.lcm(x, 4),
        math.isqrt(x),
        math.factorial(x),
        math.comb(x, 2),
        math.perm(x, 1),
    )


def integral_or_float(flag):
    if flag:
        return 6
    return 1.5


for flag in [True, False]:
    x = integral_or_float(flag)
    try:
        print(math.gcd(x, 18))
    except TypeError as e:
        print(type(e).__name__, str(e))
    try:
        print(math.isqrt(x))
    except TypeError as e:
        print(type(e).__name__, str(e))
