from decimal import Decimal, getcontext

getcontext().prec = getcontext().Emax = 4000002
it = iter('4 0.00 2 1.2 3 -0 9 8 5'.split())
next(it)
print('\n'.join(str(Decimal(a) * Decimal(b) or 0) for a, b in zip(it, it)))
