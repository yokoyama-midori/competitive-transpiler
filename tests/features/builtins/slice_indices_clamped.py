# slice.indices(n) の stop は、長さ n の範囲に収めた値（start + step * 要素数 ではない）
print(slice(1, None, 2).indices(10))
print(slice(None, None, 3).indices(10))
print(slice(None, None, -3).indices(10))
print(slice(2, 100, 4).indices(10))
print(slice(-100, 100, 1).indices(5))
print(slice(8, -100, -3).indices(10))
print(slice(None, 4, 2).indices(10))
