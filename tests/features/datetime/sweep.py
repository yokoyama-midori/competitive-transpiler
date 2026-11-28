from datetime import date, datetime, timedelta

acc = 0
for n in range(1, 3652060, 13):
    d = date.fromordinal(n)
    assert d.toordinal() == n
    acc = (acc * 31 + d.year * 10000 + d.month * 100 + d.day + d.weekday() * 7 + d.isoweekday()) % 1000003
print(acc)

seed = 12345


def rnd(m):
    global seed
    seed = (seed * 1103515245 + 12345) % 2147483648
    return seed % m


acc = 0
for _ in range(3000):
    d = date.fromordinal(1 + rnd(3652059))
    s = d.strftime("%Y-%m-%d %j %U %W %a %A %b %B %y %w")
    for ch in s:
        acc = (acc * 131 + ord(ch)) % 1000000007
print(acc)

acc = 0
for _ in range(2000):
    a = timedelta(days=rnd(2000) - 1000, seconds=rnd(200000) - 100000, microseconds=rnd(3000000) - 1500000)
    b = timedelta(days=rnd(50) - 25, seconds=rnd(5000) - 2500, microseconds=rnd(999) - 400)
    n = rnd(2000) - 1000
    if b != timedelta():
        q = a // b
        r = a % b
        acc = (acc * 31 + q + r.days * 3 + r.seconds + r.microseconds) % 1000003
        acc = (acc * 31 + int(a / b * 1000)) % 1000003
    if n != 0:
        c = a // n
        e = a / n
        acc = (acc * 31 + c.days + c.seconds + c.microseconds + e.days + e.seconds + e.microseconds) % 1000003
    f = a * n + b - a
    acc = (acc * 31 + f.days + f.seconds + f.microseconds) % 1000003
    acc = (acc * 31 + (abs(a) > b) + (a < b) * 2 + (a == b) * 4) % 1000003
print(acc)

acc = 0
for _ in range(2000):
    t = datetime(1 + rnd(9998), 1 + rnd(12), 1 + rnd(28), rnd(24), rnd(60), rnd(60), rnd(1000000))
    delta = timedelta(days=rnd(400) - 200, hours=rnd(48) - 24, minutes=rnd(600) - 300, microseconds=rnd(5000000))
    u = t + delta
    v = u - delta
    acc = (acc * 31 + u.year + u.month * 13 + u.day * 17 + u.hour * 19 + u.minute * 23 + u.second * 29 + u.microsecond) % 1000003
    acc = (acc * 31 + (v == t) * 5 + (u - t == delta) * 7 + (u > t) + (u.date() - t.date()).days) % 1000003
print(acc)

acc = 0
for _ in range(1500):
    t = datetime(1000 + rnd(9000), 1 + rnd(12), 1 + rnd(28), rnd(24), rnd(60), rnd(60), rnd(1000000))
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%y/%m/%d %I:%M %p", "%b %d %Y", "%B %d, %Y %H", "%d.%m.%Y %j"):
        text = t.strftime(fmt)
        back = datetime.strptime(text, fmt)
        acc = (acc * 31 + back.year + back.month * 13 + back.day * 17 + back.hour * 19 + back.minute * 23 + back.second) % 1000003
print(acc)
