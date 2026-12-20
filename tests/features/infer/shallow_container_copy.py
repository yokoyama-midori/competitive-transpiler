original = [1, 2]
joined = [0] + original
sliced = original[:]
repeated = original * 2
joined.append("new")
sliced[0] = "first"
repeated[1] = "second"
print(original, joined, sliced, repeated)

row = [3]
source = [row]
copied = source[:]
copied[0].append("shared")
copied.append([4])
print(row, source, copied)

board = [list("##")] + [list("..") for i in range(2)]
board[1][0] = 7
print(board)
