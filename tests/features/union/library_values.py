from decimal import Decimal, getcontext
from datetime import date, datetime, timedelta
from fractions import Fraction

getcontext().prec = getcontext().Emax = 100

def decimal_value(s):
    return Decimal(s) or 0

for s in ('0.00', '-0', '1.20', '-1E+3'):
    x = decimal_value(s)
    print(str(x))

for s in ('0', '1.50'):
    d = Decimal(s)
    print(str(d and 'yes'), str(d or 'no'))

def choose(flag):
    return date(2020, 2, 3) if flag else 'none'

print(str(choose(True)), str(choose(False)))

def duration(flag):
    return timedelta(days=2) if flag else 'none'

print(str(duration(True)), str(duration(False)))

def timestamp(flag):
    return datetime(2020, 1, 2, 3, 4) if flag else 'none'

print(str(timestamp(True)), str(timestamp(False)))

def fraction(flag):
    return Fraction(2, 3) if flag else 'none'

print(str(fraction(True)), str(fraction(False)))
