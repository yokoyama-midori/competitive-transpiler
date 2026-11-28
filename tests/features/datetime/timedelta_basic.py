from datetime import timedelta

t = timedelta(days=1, hours=25, minutes=61, seconds=3601, microseconds=1500000)
print(t, repr(t), t.days, t.seconds, t.microseconds, t.total_seconds())
print(timedelta(), repr(timedelta()), timedelta(5), repr(timedelta(5)), timedelta(weeks=2, milliseconds=5))
print(timedelta(minutes=5), timedelta(days=-1, seconds=3), repr(timedelta(days=-1, seconds=3)), timedelta(hours=-1))
print(timedelta(days=1) + timedelta(hours=1), timedelta(days=1) - timedelta(days=2), -timedelta(days=1), +timedelta(days=1), abs(timedelta(days=-2, hours=3)))
print(timedelta(days=2) * 3, 3 * timedelta(days=2), timedelta(days=7) // 2, timedelta(days=-7) // 2, timedelta(hours=1) // timedelta(minutes=7))
print(timedelta(hours=1) / timedelta(minutes=1), timedelta(minutes=1) / timedelta(hours=1), timedelta(days=1) / timedelta(days=3))
print(timedelta(days=1) < timedelta(hours=25), timedelta(days=1) == timedelta(hours=24), timedelta(days=1) != timedelta(hours=24), timedelta(days=-1) < timedelta())
print(bool(timedelta()), bool(timedelta(microseconds=1)), sorted([timedelta(days=3), timedelta(hours=1), timedelta(days=-1)]))
print(max(timedelta(days=3), timedelta(hours=100)), min(timedelta(days=3), timedelta(hours=100)))
print(sum([timedelta(hours=i) for i in range(1, 6)], timedelta()))
print(timedelta(days=999999999), timedelta(days=-999999999), timedelta(seconds=86399), timedelta(microseconds=-1))
try:
    print(timedelta(days=1000000000))
except OverflowError as e:
    print("OverflowError", e)
try:
    print(timedelta(days=999999999) + timedelta(days=1))
except OverflowError as e:
    print("OverflowError", e)
try:
    print(timedelta(days=1) * 10 ** 12)
except OverflowError as e:
    print("OverflowError", e)
try:
    print(timedelta(days=1) * 10 ** 10)
except OverflowError as e:
    print("OverflowError", e)
try:
    print(timedelta(days=1) // 0)
except ZeroDivisionError as e:
    print("ZeroDivisionError", e)
try:
    print(timedelta(days=1) / timedelta())
except ZeroDivisionError as e:
    print("ZeroDivisionError", e)
