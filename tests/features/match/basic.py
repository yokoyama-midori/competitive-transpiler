def ordinal(rank):
    match rank % 10:
        case 1:
            return f"{rank}st"
        case 2:
            return f"{rank}nd"
        case 3:
            return f"{rank}rd"
        case _:
            return f"{rank}th"


print([ordinal(i) for i in (1, 2, 3, 4, 11, 21, 102)])


def classify(n):
    match n:
        case 0:
            return "zero"
        case 1 | 2 | 3:
            return "small"
        case -1:
            return "minus one"
        case x if x > 100:
            return "big"
        case _:
            return "other"


print([classify(i) for i in (0, 2, -1, 500, 50)])
ans = 0
seq = 5
for c in "0110":
    match c:
        case '0':
            seq >>= 1
            ans += seq
        case '1':
            seq += 1
print(ans, seq)
apple = banana = 5
for p in (1, 2, 3, 4):
    match p:
        case 1:
            apple -= 1
        case 2:
            banana -= 1
        case 3:
            apple -= 1
            banana -= 1
print(apple, banana)


def single_eval(counter):
    counter[0] += 1
    return counter[0]


calls = [0]
match single_eval(calls):
    case 5:
        print("five")
    case 1:
        print("one")
    case _:
        print("other")
print(calls)
for flag in [True, False, None]:
    match flag:
        case True:
            print("T")
        case False:
            print("F")
        case None:
            print("none")
for s in ("go", "stop", "wait"):
    match s:
        case "go" | "run":
            print("moving")
        case "stop":
            print("stopped")
        case other:
            print("unknown", other)
match 3:
    case n:
        print("captured", n)
x = 7
match x:
    case 7 as seven:
        print("seven", seven)
for t in (1, 2):
    match t:
        case 1:
            match t + 1:
                case 2:
                    print("nested two")
                case _:
                    print("nested other")
        case _:
            print("outer other")
