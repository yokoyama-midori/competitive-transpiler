s = "abracadabra"
print(s.find("a"), s.find("a", 1), s.find("a", 1, 3), s.find("z"), s.find(""), s.find("abra", -4))
print(s.rfind("a"), s.rfind("a", 0, 5), s.rfind("br"), s.rfind("z"))
print(s.count("a"), s.count("a", 1), s.count("a", 1, 8), s.count("ra"), s.count(""), s.count("a", -3))
