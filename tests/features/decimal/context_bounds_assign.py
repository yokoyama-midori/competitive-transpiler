import decimal
from decimal import Decimal, getcontext

calls = 0
def value():
    global calls
    calls += 1
    return 4

x = getcontext().prec = getcontext().Emax = value()
print(x, calls, Decimal('9e3') * Decimal('10'))
getcontext().Emin = -4
print(Decimal('1e-7') * Decimal('1'))
decimal.getcontext().prec = decimal.getcontext().Emax = 6
print(Decimal('12345') * Decimal('12'))
try:
    getcontext().Emax = -1
except ValueError:
    print('bad Emax')
try:
    getcontext().Emin = 1
except ValueError:
    print('bad Emin')
