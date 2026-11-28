from datetime import timedelta

print(timedelta(seconds=1.5), repr(timedelta(seconds=1.5)), timedelta(days=0.5), timedelta(hours=2.25), timedelta(minutes=0.1))
print(repr(timedelta(microseconds=0.5)), repr(timedelta(microseconds=1.5)), repr(timedelta(microseconds=2.5)), repr(timedelta(microseconds=-0.5)))
print(repr(timedelta(days=1.000001)), repr(timedelta(seconds=0.1234567)), repr(timedelta(milliseconds=1.0005)), repr(timedelta(weeks=0.1)))
print(repr(timedelta(days=-1.5, hours=0.5, seconds=2)), repr(timedelta(1.5, 2.5, 3.5)))
h = 14 / 4
print(repr(timedelta(hours=h)), repr(timedelta(hours=3.5, minutes=7)), repr(timedelta(seconds=1e-7)), repr(timedelta(seconds=-1e-7)))
for x in (0.0, 1e-6, 5e-7, 1.5e-6, 2.5e-6, 1234.5678901, -1234.5678901, 86399.9999999, 1e10):
    print(repr(timedelta(seconds=x)), repr(timedelta(days=x / 86400)))
try:
    print(timedelta(days=1e10))
except OverflowError as e:
    print("OverflowError", e)
try:
    print(timedelta(seconds=float("inf")))
except OverflowError as e:
    print("OverflowError", e)
