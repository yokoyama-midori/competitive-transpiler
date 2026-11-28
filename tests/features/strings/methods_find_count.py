s = "abracadabra"
for sub in ["a", "abra", "ra", "z", "", "abracadabra", "abracadabrax", "cad"]:
    print(f"{sub!r}", s.find(sub), s.count(sub), sub in s)
print("".find(""), "".count(""), "abc".count(""), "aaaa".count("aa"), "aaaa".find("aa"))
