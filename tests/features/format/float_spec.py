x = 3.14159265
y = -2.5
z = 1234567.891
print(f"{x:.2f} {x:.0f} {x:10.3f}| {x:<10.1f}| {x:^10.1f}| {y:+.1f} {x:+.2f}")
print(f"{z:,.2f} {z:e} {z:.3e} {z:E} {z:g} {x:g} {x:.3g}")
print(f"{0.5:%} {0.256:.1%} {1.0:.2%}")
print(f"{x:010.3f} {y:010.2f} {y:=10.2f} {y:*>10.2f}")
print(f"{x} {y} {1e20} {x:}")
print(f"{2.5:.0f} {3.5:.0f} {0.125:.2f} {-0.0:.1f}")
print(f"{float('inf'):.2f} {-float('inf'):f} {float('nan'):f}")
w = 7
print(f"{w:.2f} {w:5.1f}| {w / 2:8.3f}")
