import datetime

d = datetime.date(2024, 2, 29)
print(d, repr(d), d.isoformat(), d.year, d.month, d.day)
print(d.weekday(), d.isoweekday(), d.toordinal())
print(datetime.date.fromordinal(738945), datetime.date.fromordinal(1), datetime.date.fromordinal(3652059))
print(datetime.date(year=2023, month=12, day=31), datetime.date(1, 1, 1), datetime.date(9999, 12, 31))
print(d.replace(year=2023, day=28), d.replace(month=3), d.replace(day=1))
print(str(datetime.date(1, 3, 4))[5:])
leap = 0
sundays = 0
for y in range(1, 400):
    for m in (2,):
        try:
            datetime.date(y, m, 29)
            leap += 1
        except ValueError:
            pass
for n in range(1, 800):
    if datetime.date.fromordinal(n * 7).isoweekday() == 7:
        sundays += 1
print(leap, sundays)
total = 0
x = datetime.date(2024, 1, 1)
while x.year == 2024:
    total += x.isoweekday() * x.day
    x = x + datetime.timedelta(days=1)
print(total, x)
try:
    datetime.date(2023, 2, 29)
except ValueError as e:
    print(e)
try:
    datetime.date(0, 1, 1)
except ValueError as e:
    print(e)
try:
    datetime.date(2023, 13, 1)
except ValueError as e:
    print(e)
try:
    datetime.date(2023, 0, 1)
except ValueError as e:
    print(e)
try:
    datetime.date(10000, 1, 1)
except ValueError as e:
    print(e)
try:
    datetime.date(2023, 4, 31)
except ValueError as e:
    print(e)
try:
    datetime.date(2023, 1, 0)
except ValueError as e:
    print(e)
try:
    datetime.date.fromordinal(0)
except ValueError as e:
    print(e)
try:
    datetime.date.fromordinal(3652060)
except ValueError as e:
    print(e)
try:
    datetime.date.fromordinal(-5)
except ValueError as e:
    print(e)
