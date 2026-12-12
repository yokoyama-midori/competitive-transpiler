# Suppress a negative sign only if the rounded result is zero.
for x in [-0.0051, -0.0049, -0.0, 0.0]:
    print(format(x, 'z'), f'{x:z.2f}', f'{x:.2f}')
tiny = -0.0049
print(format(-0.0, 'z.3f'), format(tiny * 10, 'z.0f'), '{:z.3e}'.format(-1e-12), '{:+z.2f}'.format(tiny))
