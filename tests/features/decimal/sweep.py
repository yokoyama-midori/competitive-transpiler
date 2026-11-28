from decimal import Decimal, getcontext, ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_HALF_EVEN, ROUND_UP, ROUND_DOWN, ROUND_CEILING, ROUND_FLOOR, ROUND_05UP

vals = ["0", "-0", "1", "-1", "0.5", "-0.5", "1.5", "2.5", "-2.5", "0.1", "0.3", "7", "10", "100", "123.456",
        "-123.456", "1e3", "1E-3", "5e-10", "99999.99999", "0.000123", "3.14159265358979", "1000000", "12345678901234567890",
        "0.00", "1.10", "-7.25", "2e10", "9.99e-5"]
ds = [Decimal(v) for v in vals]


def run():
    out = []
    for a in ds:
        for b in ds:
            out.append(str(a + b))
            out.append(str(a - b))
            out.append(str(a * b))
            out.append(str(a < b))
            out.append(str(a == b))
            if b != 0:
                out.append(str(a / b))
    return out


for prec in (3, 7, 28, 60):
    getcontext().prec = prec
    r = run()
    print(prec, len(r))
    h = 0
    for x in r:
        h = (h * 131 + len(str(x)) * 7 + sum(ord(c) for c in str(x))) % 1000003
    print(h)
    for x in r[:12]:
        print(x)
getcontext().prec = 28
small = [d for d in ds if abs(d) < 1000000]
dq = []
for a in small:
    for b in small:
        if abs(b) >= Decimal("0.001"):
            dq.append(str(a // b) + "|" + str(a % b))
print(len(dq), dq[:10], dq[-5:])
modes = [ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_HALF_EVEN, ROUND_UP, ROUND_DOWN, ROUND_CEILING, ROUND_FLOOR, ROUND_05UP]
for m in modes:
    row = []
    for a in ds:
        row.append(str(a.quantize(Decimal("0.01"), rounding=m)))
        row.append(str(a.quantize(Decimal("1"), rounding=m)))
        row.append(str(a.quantize(Decimal("1E1"), rounding=m)))
    print(m, " ".join(row))
for prec in (5, 28, 50):
    getcontext().prec = prec
    print([str(a.sqrt()) for a in ds if a > 0])
getcontext().prec = 28
print([str(a.normalize()) for a in ds])
print([str(a.to_integral()) for a in ds])
print([int(a) for a in ds[:20]])
print([float(a) for a in ds])
print([round(a) for a in ds if abs(a) < 1000000])
