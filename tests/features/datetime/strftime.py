from datetime import date, datetime

d = datetime(2023, 1, 2, 3, 4, 5, 6000)
for f in ("%a", "%A", "%w", "%d", "%b", "%B", "%m", "%y", "%Y", "%H", "%I", "%p", "%M", "%S", "%f", "%j", "%%"):
    print(f, repr(d.strftime(f)))
print(d.strftime("%Y/%m/%d %H:%M:%S.%f"), d.strftime("%a %b %d %Y"), d.strftime("date: %A, %B %d, %Y %I:%M %p"), d.strftime("no directives"), repr(d.strftime("")))
for dt in (datetime(2023, 1, 2, 0, 4), datetime(2023, 1, 2, 12, 4), datetime(2023, 1, 2, 13, 4), datetime(2023, 1, 2, 23, 59, 59)):
    print(dt.strftime("%H %I %p"))
for y in (1, 5, 99, 100, 999, 1000, 9999):
    x = date(y, 3, 4)
    print(y, x.strftime("%Y"), x.strftime("%y"), x.strftime("%Y-%m-%d"), str(x))
for m in range(1, 13):
    x = date(2024, m, 1)
    print(x.strftime("%b %B %j %a %A %w"))
print(date(2024, 12, 31).strftime("%j"), date(2023, 12, 31).strftime("%j"), date(2024, 1, 1).strftime("%j"))
print(date(2015, 3, 5).strftime("%m%d"), date(2015, 3, 5).strftime("%Y/%m/%d"), date(2015, 3, 5).strftime("%y%m%d"))
