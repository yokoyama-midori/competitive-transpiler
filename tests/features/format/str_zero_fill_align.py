# Compare the zero flag with explicit zero fill. The legacy %s uses spaces.
name = "ACE"
print('{0:>09s}'.format(name), '{0:<09s}'.format(name), '{0:^09s}'.format(name), '{:09s}'.format(name))
word = "xy"
print(f"{word:0<6}|", f"{word:0>6}|", f"{word:0^7}|", f"{word:06}|")
print(f"{word:<06}|{word:>06}|{word:^07}|")
print('%07s|%-7s|' % (word, 'end'))
print('[{:0>4s}]'.format(''))
