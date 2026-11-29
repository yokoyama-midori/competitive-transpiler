# 変換のオプション: --int-overflow=promote
limit = 1 << 63
values = [0, 1, -1, limit - 1, -limit, limit, 1 << 120]
for a in values:
    for b in values:
        for m in [1, -1, 97, -97, -limit, limit, (1 << 100) + 7]:
            print(a * b % m)
        print((a % 998244353) * (b % 998244353) % 998244353)
        print((a % -998244353) * (b % 998244353) % -998244353)

events = [0]
def record(n):
    events.append(n)
    return n

print(record(3) * record(4) % record(5))
try:
    print(record(7) * record(8) % record(0))
except ZeroDivisionError as error:
    print(error)
print(events)
