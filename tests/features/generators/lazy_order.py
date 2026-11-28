def numbers():
    print("start")
    for i in range(3):
        print("before", i)
        yield i
        print("after", i)
    print("end")


for v in numbers():
    print("got", v)

g = numbers()
print("created")
print(next(g))
print(next(g))
print("rest", list(g))
