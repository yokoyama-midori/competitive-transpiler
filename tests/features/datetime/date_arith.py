from datetime import date, timedelta

a = date(2024, 1, 31)
b = date(2024, 3, 1)
print(a + timedelta(days=1), a + timedelta(days=30), a - timedelta(days=31), timedelta(days=366) + a)
print(b - a, (b - a).days, (a - b).days, repr(a - b), a - a)
print(a + timedelta(hours=23, minutes=59), a + timedelta(hours=24), a - timedelta(seconds=1))
print(a < b, a <= b, a > b, a >= b, a == b, a != b, a == date(2024, 1, 31), a < a)
days = [date(2023, 5, 17), date(2022, 1, 1), date(2024, 12, 31), date(2023, 1, 9)]
print(sorted(days), min(days), max(days))
days.sort(reverse=True)
print(days)
seen = {date(2024, 1, 1): "new year", date(2024, 12, 25): "xmas"}
print(seen[date(2024, 1, 1)], date(2024, 12, 25) in seen, date(2024, 6, 1) in seen)
print(len({date(2024, 1, 1), date(2024, 1, 1), date(2024, 1, 2)}))
print(hash(date(2024, 1, 1)) == hash(date(2024, 1, 1)))
d = date(2024, 12, 25)
d += timedelta(days=7)
d -= timedelta(days=1)
print(d)
count = 0
cur = date(2015, 1, 1)
end = date(2015, 12, 31)
while cur <= end:
    if cur.month == cur.day:
        count += 1
    cur += timedelta(days=1)
print(count)
try:
    print(date(9999, 12, 31) + timedelta(days=1))
except OverflowError as e:
    print("OverflowError", e)
try:
    print(date(1, 1, 1) - timedelta(days=1))
except OverflowError as e:
    print("OverflowError", e)
try:
    print(date(2024, 1, 1) + timedelta(days=999999999))
except OverflowError as e:
    print("OverflowError", e)
