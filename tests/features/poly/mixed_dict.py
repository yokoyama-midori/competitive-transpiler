d = {"id": 7, "name": "tom", "score": 8.5}
print(d)
for k in d:
    print(k, d[k])
d["tag"] = None
print(len(d), d["name"])
