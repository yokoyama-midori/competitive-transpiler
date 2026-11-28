import datetime

start_date = datetime.date(2015, 1, 1)
end_date = datetime.date(2015, 12, 31)
current = start_date
happy = 0
while current <= end_date:
    if (current.month * 10 + current.day) % 11 == 0:
        happy += 1
    current += datetime.timedelta(days=1)
print(happy)

heisei = (datetime.date(1989, 1, 8), datetime.date(2019, 4, 30))
for y, m, d in ((1989, 1, 7), (1989, 1, 8), (2019, 4, 30), (2019, 5, 1), (2000, 2, 29)):
    day = datetime.date(y, m, d)
    print(day, "heisei" if heisei[0] <= day <= heisei[1] else "other")

base = datetime.date(2022, 1, 1)
s = ""
for i in range(0, 400, 37):
    s += str(base + datetime.timedelta(days=i))[5:] + " "
print(s)
seen = set()
for i in range(0, 366):
    seen.add((base + datetime.timedelta(i)).strftime("%m%d"))
print(len(seen))

t = datetime.datetime(2023, 1, 1, 23, 50)
for _ in range(4):
    t = t + datetime.timedelta(minutes=5)
    print(t.strftime("%H:%M"), end=" ")
print()
print((datetime.date(2019, 4, 30) - datetime.date(1989, 1, 8)).days + 1)
