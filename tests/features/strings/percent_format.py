a, b, c = 3, 2.5, "x"
print("%d %s %.2f" % (a, c, b))
print("%5d|%-5d|%05d|%+d" % (a, a, a, a))
print("%.10f" % b, "%f" % b, "%e" % b, "%g" % b, "%s" % c, "%r" % c)
print("%x %X %o %c %%" % (255, 255, 8, 65))
print("%s" % a, "%d" % b, "%5.1f%%" % 12.345, "%s and %s" % ("p", "q"))
print("%10s|%-10s|%.2s" % ("right", "left", "truncate"))
print("%s %s" % ([1, 2], (3, 4)), "%d items" % len([1, 2]))
