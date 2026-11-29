# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/convex_layers
import sys
from bisect import bisect_right

tokens = list(map(int, sys.stdin.buffer.read().split()))
n = tokens[0]
order = sorted(range(n), key=lambda i: (tokens[1 + 2 * i], tokens[2 + 2 * i]))
px = [tokens[1 + 2 * i] for i in order]
py = [tokens[2 + 2 * i] for i in order]


def cross(a, b, c):
    return (px[b] - px[a]) * (py[c] - py[a]) - (py[b] - py[a]) * (px[c] - px[a])


def chain(points, lower, strict):
    result = []
    for p in points:
        while len(result) >= 2:
            turn = cross(result[-2], result[-1], p)
            if turn == 0:
                if not strict:
                    break
            elif (turn > 0) == lower:
                break
            result.pop()
        result.append(p)
    return result


def block_vertices(points):
    # Only corners are needed to find the global hull. Other boundary points
    # are recovered from the original points in each block that touches it.
    if len(points) < 3:
        return points
    return sorted(set(chain(points, True, True)) | set(chain(points, False, True)))


def on_chain(p, vertices, i):
    if i < 0:
        return False
    a = vertices[i]
    if a == p:
        return True
    if i + 1 >= len(vertices):
        return False
    return cross(a, vertices[i + 1], p) == 0

block_size = 512
blocks = [list(range(i, min(i + block_size, n))) for i in range(0, n, block_size)]
corners = [block_vertices(points) for points in blocks]
active_blocks = list(range(len(blocks)))
layer = [0] * n
unassigned = n
depth = 0
while unassigned:
    depth += 1
    candidates = [p for b in active_blocks for p in corners[b]]
    lower = chain(candidates, True, False)
    upper = chain(candidates, False, False)
    touched = set()
    for p in lower:
        touched.add(p // block_size)
    for p in upper:
        touched.add(p // block_size)
    for b in touched:
        points = blocks[b]
        # Walk the global hull edges as the block's point indices increase.
        low = bisect_right(lower, points[0]) - 1
        high = bisect_right(upper, points[0]) - 1
        remaining = []
        for p in points:
            while low + 1 < len(lower) and lower[low + 1] <= p:
                low += 1
            while high + 1 < len(upper) and upper[high + 1] <= p:
                high += 1
            if on_chain(p, lower, low) or on_chain(p, upper, high):
                layer[order[p]] = depth
                unassigned -= 1
            else:
                remaining.append(p)
        blocks[b] = remaining
        corners[b] = block_vertices(remaining)
    active_blocks = [b for b in active_blocks if len(blocks[b]) > 0]
print("\n".join(map(str, layer)))
