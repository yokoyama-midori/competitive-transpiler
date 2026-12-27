# competitive-verifier: PROBLEM https://judge.yosupo.jp/problem/min_cost_b_flow
# Transpiler option: --bigint
import heapq
import sys

# Minimum-cost b-flow: capacity scaling (halving delta each time) and the
# primal-dual method (update potentials by shortest paths and send flow along
# augmenting paths).
# Each edge e is paired with its reverse e ^ 1; the reverse edge has capacity
# -(lower bound) and cost -(cost).

data = sys.stdin.buffer.read().split()
n = int(data[0])
m = int(data[1])
supply = [int(data[2 + i]) for i in range(n)]
pos = 2 + n

edge_src = []
edge_dst = []
edge_flow = []
edge_cap = []
edge_cost = []
adjacency = [[] for _ in range(n)]
original_edges = []  # input edge indices (forward edges)
for i in range(m):
    s = int(data[pos])
    t = int(data[pos + 1])
    lower = int(data[pos + 2])
    upper = int(data[pos + 3])
    cost = int(data[pos + 4])
    pos += 5
    e = len(edge_src)
    edge_src.append(s)
    edge_dst.append(t)
    edge_flow.append(0)
    edge_cap.append(upper)
    edge_cost.append(cost)
    edge_src.append(t)
    edge_dst.append(s)
    edge_flow.append(0)
    edge_cap.append(-lower)
    edge_cost.append(-cost)
    adjacency[s].append(e)
    adjacency[t].append(e + 1)
    original_edges.append(e)

INF = 1 << 62
potential = [0] * n
dist = [INF] * n
parent = [-1] * n
excess_vertices = []
deficit_vertices = []
farthest = 0


def residual(e):
    return edge_cap[e] - edge_flow[e]


def push(e, amount):
    edge_flow[e] += amount
    edge_flow[e ^ 1] -= amount


def truncate_toward_zero(x, delta):
    # Round x to a multiple of delta (toward zero), as with C++ remainder
    if x >= 0:
        return x - x % delta
    return x + (-x) % delta


def saturate_negative(delta):
    global excess_vertices, deficit_vertices
    excess_vertices = []
    deficit_vertices = []
    for e in range(len(edge_src)):
        rcap = truncate_toward_zero(residual(e), delta)
        rcost = edge_cost[e] + potential[edge_src[e]] - potential[edge_dst[e]]
        if rcost < 0 or rcap < 0:
            push(e, rcap)
            supply[edge_src[e]] -= rcap
            supply[edge_dst[e]] += rcap
    for v in range(n):
        if supply[v] != 0:
            if supply[v] > 0:
                excess_vertices.append(v)
            else:
                deficit_vertices.append(v)


def dual(delta):
    # Find shortest paths from excess vertices to deficit vertices and update
    # potentials
    global excess_vertices, deficit_vertices, farthest, dist, parent
    dist = [INF] * n
    parent = [-1] * n
    excess_vertices = [v for v in excess_vertices if supply[v] >= delta]
    deficit_vertices = [v for v in deficit_vertices if supply[v] <= -delta]
    heap = []
    for v in excess_vertices:
        dist[v] = 0
        heapq.heappush(heap, (0, v))
    farthest = 0
    deficit_count = 0
    while len(heap) > 0:
        d, u = heapq.heappop(heap)
        if dist[u] < d:
            continue
        farthest = d
        if supply[u] <= -delta:
            deficit_count += 1
        if deficit_count >= len(deficit_vertices):
            break
        for e in adjacency[u]:
            if residual(e) < delta:
                continue
            v = edge_dst[e]
            new_dist = d + edge_cost[e] + potential[u] - potential[v]
            if new_dist >= dist[v]:
                continue
            dist[v] = new_dist
            heapq.heappush(heap, (new_dist, v))
            parent[v] = e
    for v in range(n):
        potential[v] += dist[v] if dist[v] < farthest else farthest
    return deficit_count > 0


def primal(delta):
    for t in deficit_vertices:
        if dist[t] > farthest:
            continue
        f = -supply[t]
        v = t
        while parent[v] != -1:
            r = residual(parent[v])
            if r < f:
                f = r
            v = edge_src[parent[v]]
        if supply[v] < f:
            f = supply[v]
        f -= f % delta
        if f <= 0:
            continue
        v = t
        while parent[v] != -1:
            e = parent[v]
            push(e, f)
            u = edge_src[e]
            if residual(e) <= 0:
                parent[v] = -1
            v = u
        supply[t] += f
        supply[v] -= f


inf_flow = 1
for b in supply:
    if b > inf_flow:
        inf_flow = b
    if -b > inf_flow:
        inf_flow = -b
for e in range(len(edge_src)):
    r = residual(e)
    if r > inf_flow:
        inf_flow = r
    if -r > inf_flow:
        inf_flow = -r
delta = 1
while delta < inf_flow:
    delta *= 2
while delta > 0:
    saturate_negative(delta)
    while dual(delta):
        primal(delta)
    delta //= 2

if len(excess_vertices) > 0 or len(deficit_vertices) > 0:
    print("infeasible")
else:
    # Rebuild potentials from residual-graph shortest distances (to keep
    # magnitudes small)
    for v in range(n):
        potential[v] = 0
    for _ in range(n):
        for e in range(len(edge_src)):
            if residual(e) > 0:
                nd = potential[edge_src[e]] + edge_cost[e]
                if nd < potential[edge_dst[e]]:
                    potential[edge_dst[e]] = nd
    value = 0
    for e in range(len(edge_src)):
        value += edge_flow[e] * edge_cost[e]
    value //= 2
    out = [str(value)]
    for v in range(n):
        out.append(str(potential[v]))
    for e in original_edges:
        out.append(str(edge_flow[e]))
    print("\n".join(out))
