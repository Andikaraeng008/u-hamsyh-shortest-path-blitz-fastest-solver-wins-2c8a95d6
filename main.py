import os
from heapq import heappush, heappop

name = os.listdir("/input")[0]
with open("/input/" + name, "rb") as f:
    ints = list(map(int, f.read().split()))

n, m, q = ints[0], ints[1], ints[2]
end = 3 + 3 * m
ans = [-1] * q

if m == 0:
    for i, (s, t) in enumerate(zip(ints[end::2], ints[end + 1::2])):
        if s == t:
            ans[i] = 0
else:
    adj = [[] for _ in range(n)]
    for u, v, w in zip(ints[3:end:3], ints[4:end:3], ints[5:end:3]):
        adj[u].append((w << 15) | v)

    groups = {}
    for i, (s, t) in enumerate(zip(ints[end::2], ints[end + 1::2])):
        g = groups.get(s)
        if g is None:
            groups[s] = [(t, i)]
        else:
            g.append((t, i))
    del ints

    push = heappush
    pop = heappop
    if len(groups) > 20:
        # Many sources on small components: a dict distance map avoids
        # allocating a fresh list of n entries for every source.
        for s, items in groups.items():
            targets = set(t for t, _ in items)
            rem = len(targets)
            dist = {s: 0}
            get = dist.get
            heap = [s]
            while heap:
                key = pop(heap)
                u = key & 32767
                d = key >> 15
                if d != get(u):
                    continue
                if u in targets:
                    rem -= 1
                    if rem == 0:
                        break
                for e in adj[u]:
                    v = e & 32767
                    nd = d + (e >> 15)
                    if nd < get(v, 1 << 62):
                        dist[v] = nd
                        push(heap, (nd << 15) | v)
            for t, i in items:
                ans[i] = dist.get(t, -1)
    else:
        inf = 1 << 62
        for s, items in groups.items():
            targets = set(t for t, _ in items)
            # Early stop only pays when few targets are asked of a
            # source; otherwise the per-pop membership test is pure
            # overhead on a search that settles nearly everything.
            rem = len(targets) if len(targets) * 16 <= n else 0
            dist = [inf] * n
            dist[s] = 0
            heap = [s]
            while heap:
                key = pop(heap)
                u = key & 32767
                d = key >> 15
                if d != dist[u]:
                    continue
                if rem and u in targets:
                    rem -= 1
                    if rem == 0:
                        break
                for e in adj[u]:
                    v = e & 32767
                    nd = d + (e >> 15)
                    if nd < dist[v]:
                        dist[v] = nd
                        push(heap, (nd << 15) | v)
            for t, i in items:
                dv = dist[t]
                if dv != inf:
                    ans[i] = dv

out = "/output/" + name[:-3] + ".out" if name.endswith(".in") else "/output/" + name + ".out"
with open(out, "w") as f:
    f.write("\n".join(map(str, ans)))
    f.write("\n")
