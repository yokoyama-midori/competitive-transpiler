from datetime import datetime

for s, f in (("2023-1-2", "%Y-%m-%d"), ("2023-05-06 07:08:09", "%Y-%m-%d %H:%M:%S"), ("12:34", "%H:%M"), ("Jan 5 2020", "%b %d %Y"),
             ("5 January 2020", "%d %B %Y"), ("23", "%y"), ("70", "%y"), ("68", "%y"), ("069", "%j"), ("12:34:56.789", "%H:%M:%S.%f"),
             ("11 PM", "%I %p"), ("12 AM", "%I %p"), ("12 PM", "%I %p"), ("Mon Jan 02 2023", "%a %b %d %Y"), ("Monday, January 2, 2023", "%A, %B %d, %Y"),
             ("100%", "%H%%"), ("2023", "%Y"), ("0001-01-01", "%Y-%m-%d"), ("2024-02-29", "%Y-%m-%d")):
    try:
        print(s, "|", f, "->", repr(datetime.strptime(s, f)))
    except ValueError as e:
        print(s, "|", f, "-> ValueError", e)
for s, f in ((" 12:34", "%H:%M"), ("2023/05/06", "%Y-%m-%d"), ("2023-05-06 x", "%Y-%m-%d"), ("2023-13-01", "%Y-%m-%d"), ("2023-02-30", "%Y-%m-%d"),
             ("24:00", "%H:%M"), ("12:60", "%H:%M"), ("", "%H"), ("1", "%Y"), ("12-34", "%H:%M"), ("Foo 1 2020", "%b %d %Y"), ("2023-1-1 5", "%Y-%m-%d")):
    try:
        print(s, "|", f, "->", repr(datetime.strptime(s, f)))
    except ValueError as e:
        print(s, "|", f, "-> ValueError", e)
t = datetime.strptime("07:30", "%H:%M")
print(t.hour, t.minute, t.strftime("%H:%M"), (t - datetime.strptime("06:45", "%H:%M")).seconds // 60)
