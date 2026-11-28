# 文字列の書式で、0 を埋め文字として使う（'<'、'>'、'^' の指定つき。CPython の test_unicode 由来）
print('{0:<08s}'.format('result'), '{0:>08s}'.format('ab'), '{0:^08s}'.format('ab'), '{:08s}'.format('ab'))
print(f"{'ab':<08}|", f"{'ab':>08}|", f"{'ab':^08}|", f"{'ab':08}|")
print('%08s|%-8s|' % ('ab', 'cd'))
