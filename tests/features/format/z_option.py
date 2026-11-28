# 書式指定の z（丸めたあとの負のゼロを、正のゼロにする。Python 3.11 以降。CPython の test_format 由来）
print(f'{0.0:z.1f}', f'{-0.0:z.1f}', f'{-0.0001:z.1f}', f'{-1.5:z.1f}', f'{-0.0001:.1f}')
print(format(-0.0, 'z'), format(-0.4, 'z.0f'), '{:z.2e}'.format(-1e-9), '{:+z.1f}'.format(-0.01))
