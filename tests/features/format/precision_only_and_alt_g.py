# Compare precision-only formatting with g and check alternate forms.
xs = [9876.54, 3.14159, 0.0009876, 250.0]
for x in xs:
    print(format(x, '.1'), format(x, '.3'), format(x, '.3g'), format(x, '.5'))
print(f"{9876.54:.4}", f"{2.5e18:.3}", f"{3.5:>12.4}|", f"{9876.5:<12.3}|")
for x in [2500.0, 2.5, 0.25, 2.5e-6, 25000.0]:
    print('%#.4g' % x, '%#g' % x, '%#G' % x, '%#.0f' % x, '%#.0e' % x)
print('%#x' % 4095, '%#o' % 64, '%#X' % 2748)
