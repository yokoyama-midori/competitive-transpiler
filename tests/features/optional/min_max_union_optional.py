# min/max of a union of int and float with an Optional element
def lowest(values):
    low = float("inf")
    for i in range(len(values)):
        if values[i] != None:
            low = min(low, values[i])
    return low

def highest(values):
    high = 0
    for i in range(len(values)):
        if values[i] != None:
            high = max(high, values[i])
    return high

print(lowest([None, 3, 1, 2]))
print(highest([None, 1.5, 3.0]))
print(lowest([None]))
print(highest([None]))
