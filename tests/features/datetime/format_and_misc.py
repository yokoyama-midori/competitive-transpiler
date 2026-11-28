import datetime
from datetime import date, datetime as dt, timedelta

d = date(2024, 3, 5)
t = dt(2024, 3, 5, 14, 7, 9, 12)
print(f"{d}", f"{t}", f"{timedelta(hours=26)}", f"{d:%Y/%m/%d}", f"{t:%H:%M:%S.%f}", f"{d:}", f"{t:%a %b %d}")
print(format(d, "%y%m%d"), format(t, ""), format(d, ""), "{}".format(d), "{:%Y}".format(t))
print(str(d), repr(d), str(t), repr(t), str(timedelta(days=3)), repr(timedelta(days=3)))
print([d, d + timedelta(days=1)], [t], {d: 1}, (d, t), [timedelta(hours=1)])
days = [date(2024, 1, 5), date(2023, 12, 31), date(2024, 1, 5)]
print(date(2024, 1, 5) in days, date(2020, 1, 1) in days, days.index(date(2023, 12, 31)), days.count(date(2024, 1, 5)))
print(bool(timedelta()), bool(timedelta(seconds=1)), (not timedelta()), 1 if timedelta(days=1) else 2)
if timedelta(hours=1) > timedelta(minutes=59):
    print("longer")
gaps = [days[i + 1] - days[i] for i in range(len(days) - 1)]
print(gaps, sum(gaps, timedelta()), max(gaps), min(gaps))
by_month = {}
for x in [date(2024, 1, 3), date(2024, 2, 9), date(2024, 1, 20)]:
    by_month.setdefault(x.month, []).append(x.day)
print(by_month)
ws = [date(2024, 1, 1) + timedelta(days=i) for i in range(10)]
print([w.strftime("%a") for w in ws], [w.weekday() for w in ws], [w.isoweekday() for w in ws])
total = timedelta()
for i in range(5):
    total += timedelta(minutes=i * 11)
print(total, total.total_seconds(), total.seconds // 60)
alias = datetime.date(2000, 2, 29)
alias2 = alias.replace(year=2001, day=28)
print(alias, alias2, alias2 - alias, (alias - alias2).days)
print(dt(2024, 12, 31, 23, 59, 59, 999999) + timedelta(microseconds=1))
