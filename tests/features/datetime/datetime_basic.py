from datetime import datetime, timedelta

t = datetime(2023, 12, 31, 23, 58, 59, 123456)
print(t, repr(t), t.isoformat(), t.year, t.month, t.day, t.hour, t.minute, t.second, t.microsecond)
print(datetime(2023, 1, 1), datetime(2023, 1, 1, 5), datetime(2023, 1, 1, 5, 6), datetime(2023, 1, 1, 5, 6, 7), repr(datetime(2023, 1, 1, 5, 6, 7, 8)))
print(t + timedelta(minutes=5), t - timedelta(days=365), t + timedelta(microseconds=999999), t + timedelta(hours=-24 * 1000))
print(t - datetime(2023, 1, 1), repr(datetime(2023, 1, 1) - t), (t - datetime(2020, 2, 29)).days)
print(t < t + timedelta(microseconds=1), t == datetime(2023, 12, 31, 23, 58, 59, 123456), t >= t, t != t)
print(t.date(), t.weekday(), t.isoweekday(), t.toordinal(), t.replace(hour=0, minute=0, second=0, microsecond=0), t.replace(year=2000, month=2, day=29))
print(datetime(2023, 1, 1, 23, 59) + timedelta(minutes=1), datetime(2023, 3, 1) - timedelta(seconds=1), datetime(2024, 2, 28, 23, 59, 59) + timedelta(seconds=1))
start = datetime(2026, 10, 1, 10, 0, 0)
for hours in (0, 5, 14, 15, 100):
    print((start + timedelta(hours=hours)).strftime("%H:%M"), (start + timedelta(hours=hours)).date())
stamps = [datetime(2022, 3, 4, 5, 6), datetime(2021, 12, 31, 23, 59, 59), datetime(2022, 3, 4, 5, 5, 59)]
print(sorted(stamps), min(stamps), max(stamps))
print({datetime(2022, 1, 1, 1): 1, datetime(2022, 1, 1, 2): 2}[datetime(2022, 1, 1, 2)])
try:
    datetime(2023, 1, 1, 24)
except ValueError as e:
    print(e)
try:
    datetime(2023, 1, 1, 0, 60)
except ValueError as e:
    print(e)
try:
    datetime(2023, 1, 1, 0, 0, 60)
except ValueError as e:
    print(e)
try:
    datetime(2023, 1, 1, 0, 0, 0, 1000000)
except ValueError as e:
    print(e)
try:
    datetime(2023, 2, 30)
except ValueError as e:
    print(e)
try:
    datetime(0, 1, 1)
except ValueError as e:
    print(e)
try:
    datetime(2023, 1, 1, -1)
except ValueError as e:
    print(e)
try:
    print(datetime(9999, 12, 31, 23, 59, 59) + timedelta(seconds=1))
except OverflowError as e:
    print("OverflowError", e)
