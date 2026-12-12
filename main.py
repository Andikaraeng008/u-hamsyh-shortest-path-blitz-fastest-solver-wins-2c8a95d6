import gc
import os
from _heapq import heappush as push, heappop as pop
from _json import make_scanner

# One short-lived case per process and no reference cycles in the
# solver's data, so cyclic GC only adds tracking overhead.
gc.disable()

# One case per process: solve() stashes its locals here and main()
# exits with os._exit once the output file is closed, so the
# interpreter never spends CPU deallocating the case's data
# structures or tearing itself down.
_KEEP = []


class _Ctx:
    object_hook = object_pairs_hook = None
    parse_int = int
    parse_float = float
    parse_constant = float
    strict = True
    memo = {}


_TAB = bytes.maketrans(b" \n", b",,")


_SCAN = make_scanner(_Ctx())


def solve(data):
    # Repeated query pairs: dedupe query lines at byte level
    # before parsing, so the scanner never sees the repeats.
    # Input format is fixed (one space, no leading zeros), so
    # identical lines are identical pairs.
    head = data[:data.find(b"\n")].split()
    n0, m0, q0 = int(head[0]), int(head[1]), int(head[2])
    if q0 > 20000 and q0 > 3 * n0:
        parts = data.split(b"\n", m0 + 1)
        qlines = parts[m0 + 1].split(b"\n")
        if qlines and not qlines[-1]:
            qlines.pop()
        uniq = list(set(qlines))
        if len(uniq) * 4 < q0:
            off = len(data) - len(parts[m0 + 1])
            sub = (f"{n0} {m0} {len(uniq)}\n".encode()
                   + data[data.find(b"\n") + 1:off]
                   + b"\n".join(uniq) + b"\n")
            by_line = dict(zip(uniq, solve(sub)))
            return list(map(by_line.__getitem__, qlines))
    # C JSON scanner parses ints far faster than map(int, split()).
    ints = _SCAN(
        "[" + data.translate(_TAB).decode("ascii") + "0]", 0)[0]
    n, m, q = ints[0], ints[1], ints[2]
    end = 3 + 3 * m
    ans = [-1] * q
    qs = ints[end:end + 2 * q:2]
    qt = ints[end + 1:end + 2 * q:2]
    if m == 0:
        for i, s, t in zip(range(q), qs, qt):
            if s == t:
                ans[i] = 0
        _KEEP.append(locals())
        return ans
    # Many sources but few distinct targets: search the
    # reversed graph from each target instead. The sample
    # gate is exact for <= 16 targets, so the full sets are
    # only built when a swap is actually possible.
    swapped = False
    if q >= 2 and len(set(qt[:1024])) <= 16:
        dt = len(set(qt))
        if dt <= 16 and len(set(qs[:4096])) > dt and \
                dt < len(set(qs)):
            qs, qt = qt, qs
            swapped = True
    # Edge delta: packed target key minus source node, so a
    # relaxation is key + e and the target is (key + e) & 32767.
    # Deltas are > -32768 (w >= 0), leaving room for sentinels.
    adj = [[] for _ in range(n)]
    _edges = ints[3:end]
    _it = iter(_edges)
    if swapped:
        [adj[v].append((w << 15) + u - v)
         for u, v, w in zip(_it, _it, _it)]
    else:
        [adj[u].append((w << 15) + v - u)
         for u, v, w in zip(_it, _it, _it)]
    # Sole outgoing edge delta per node (-32768 multi-edge,
    # -32769 sink): chain bypass and push checks without
    # len()/adj lookups in hot loops.
    one = [a[0] if len(a) == 1 else -32769 if not a else -32768
           for a in adj]
    # Mostly-branching graphs: chain-bypass checks cost more
    # than the rare extra heap traffic, so loops push directly.
    branchy = one.count(-32768) * 20 > n * 17
    # Query indices grouped by source; targets are qt[i].
    # Repeated-pairs tests: dedupe queries first so grouping,
    # target scans and answer fill run over unique pairs only.
    packed = None
    if q > 20000 and q > 3 * n:
        cand = [(s << 15) | t for s, t in zip(qs, qt)]
        uniq = set(cand)
        if len(uniq) * 4 < q:
            packed = cand
            ans = {p: -1 for p in uniq}
            groups = {}
            for p in uniq:
                try:
                    groups[p >> 15].append(p)
                except KeyError:
                    groups[p >> 15] = [p]
    if packed is None:
        groups = {}
        if len(set(qs[:512])) > 256:
            # Many distinct sources: KeyError per new source
            # costs more than a .get check per query.
            _get = groups.get
            for i, s in enumerate(qs):
                g = _get(s)
                if g is not None:
                    g.append(i)
                else:
                    groups[s] = [i]
        else:
            for i, s in enumerate(qs):
                try:
                    groups[s].append(i)
                except KeyError:
                    groups[s] = [i]
    # Distinct targets, capped: beyond the cap early stop is off
    # anyway, so building the full set would be wasted work.
    # In the deduped case an item is the packed pair itself, so
    # its target is item & 32767; otherwise qt[item].
    cap = max(n // 16, 64)
    if len(groups) > 200:
        # Many sources: target sets would cost more than the
        # searches; the many-source loop marks targets itself.
        grouped = [(s, items, None) for s, items in groups.items()]
        groups = {}
    else:
        grouped = []
    for s, items in groups.items():
        if len(items) <= cap:
            if packed is None:
                targets = set(map(qt.__getitem__, items))
            else:
                targets = set(p & 32767 for p in items)
            grouped.append((s, items, targets))
        elif packed is None and \
                len(set(map(qt.__getitem__, items[:256]))) > 240:
            # Sample already shows many distinct targets: early
            # stop would be off, so skip the full capped set.
            grouped.append((s, items, None))
        else:
            seen = set()
            for i in items:
                seen.add(qt[i] if packed is None else i & 32767)
                if len(seen) > cap:
                    seen = None
                    break
            grouped.append((s, items, seen))
    inf = 1 << 62
    # Packed keys < n * 10^12 * 2^15 < (n + 2) << 56 (w <= 10^12).
    big = (n + 2) << 56

    if not swapped and len(grouped) <= 8 and n >= 1000 and \
            all(t is not None for _, _, t in grouped) and \
            sum(len(t) for _, _, t in grouped) <= 64:
        # Few distinct pairs: bidirectional Dijkstra per pair,
        # packed keys, chain bypass both sides. mu starts above
        # any real path (w <= 10^12 < 2^41) and unreached nodes
        # hold the big sentinel; a candidate sum is computed
        # only where the other side has reached the node, so
        # unreached nodes never win. A candidate sum
        # nk + other[v] is ((d1 + d2) << 15) + 2v: it can beat
        # mu only below (mu << 15) + 32768, and then d1 + d2
        # is (sum >> 15) - (v >> 14).
        radj = [[] for _ in range(n)]
        _it = iter(_edges)
        [radj[v].append((w << 15) + u - v)
         for u, v, w in zip(_it, _it, _it)]
        rone = [a[0] if len(a) == 1 else -32769 if not a else -32768
                for a in radj]
        rbranchy = rone.count(-32768) * 20 > n * 17

        def step(adj, one, dist, other, heap, mu,
                 _push=push, _pop=pop, big=big):
            # Settle up to 64 nodes on this side per call;
            # settling a few extra nodes past the meeting
            # point is harmless: mu only improves and the
            # caller still checks both heap tops against it.
            # The candidate limit is hoisted out of the batch
            # and recomputed only when mu improves.
            limit = (mu << 15) + 32768
            for _ in range(64):
                if not heap:
                    break
                key = _pop(heap)
                u = key & 32767
                if key != dist[u]:
                    continue
                ov = other[u]
                cand = key + ov if ov < big else limit
                if cand < limit:
                    cand = (cand >> 15) - (u >> 14)
                    if cand < mu:
                        mu = cand
                        limit = (mu << 15) + 32768
                if one is None:
                    for e in adj[u]:
                        nk = key + e
                        v = nk & 32767
                        if nk < dist[v]:
                            dist[v] = nk
                            ov = other[v]
                            cand = nk + ov if ov < big else limit
                            if cand < limit:
                                cand = (cand >> 15) - (v >> 14)
                                if cand < mu:
                                    mu = cand
                                    limit = (mu << 15) + 32768
                            _push(heap, nk)
                    continue
                for e in adj[u]:
                    nk = key + e
                    v = nk & 32767
                    if nk < dist[v]:
                        dist[v] = nk
                        ov = other[v]
                        cand = nk + ov if ov < big else limit
                        if cand < limit:
                            cand = (cand >> 15) - (v >> 14)
                            if cand < mu:
                                mu = cand
                                limit = (mu << 15) + 32768
                        e = one[v]
                        while e > -32768:
                            nk += e
                            v = nk & 32767
                            if nk < dist[v]:
                                dist[v] = nk
                                ov = other[v]
                                cand = nk + ov if ov < big else limit
                                if cand < limit:
                                    cand = (cand >> 15) - (v >> 14)
                                    if cand < mu:
                                        mu = cand
                                        limit = (mu << 15) + 32768
                                e = one[v]
                            else:
                                break
                        else:
                            if e == -32768:
                                _push(heap, nk)
                continue
            return mu

        for s, items, targets in grouped:
            by_target = {}
            for i in items:
                t = qt[i] if packed is None else i & 32767
                by_target.setdefault(t, []).append(i)
            for t, idxs in by_target.items():
                if s == t:
                    for i in idxs:
                        ans[i] = 0
                    continue
                df = [big] * n
                db = [big] * n
                df[s] = s
                db[t] = t
                hf = [s]
                hb = [t]
                mu = big >> 15
                while hf and hb:
                    while hf and hf[0] != df[hf[0] & 32767]:
                        pop(hf)
                    while hb and hb[0] != db[hb[0] & 32767]:
                        pop(hb)
                    if not hf or not hb:
                        break
                    if (hf[0] >> 15) + (hb[0] >> 15) >= mu:
                        break
                    if hf[0] <= hb[0]:
                        mu = step(adj, None if branchy else one,
                                  df, db, hf, mu)
                    else:
                        mu = step(radj, None if rbranchy else rone,
                                  db, df, hb, mu)
                if mu < big >> 15:
                    for i in idxs:
                        ans[i] = mu
        _KEEP.append(locals())
        return list(map(ans.__getitem__, packed)) \
            if packed is not None else ans

    # Small integer weights: bucket (Dial) search beats the heap.
    small = False
    if len(grouped) <= 20:
        sample = ints[5:min(end, 3005):3]
        if max(sample) <= 256:
            mw = max(ints[5:end:3])
            # Bucket search wins when weights are tiny enough
            # to force many ties (even on mostly-branching
            # graphs, e.g. weights 0-2 with a few shortcuts
            # up to 64), but loses on uniform small weights.
            small = mw <= 8 or (mw <= 64 and
                    sum(w <= 8 for w in sample) * 10
                    > len(sample) * 9)
    many = len(grouped) > 20
    if many:
        # Reused distance/mark arrays: a fresh list of n entries
        # per source would dwarf the small components searched.
        dist = [big] * n
        mark = [0] * n
        tmark = [0] * n
        run = 0

    for s, items, targets in grouped:
        rem = len(targets) if targets and len(targets) * 16 <= n else 0
        if small and not rem:
            dist = [inf] * n
            dist[s] = 0
            buckets = {0: [s]}
            heap = [0]
            _pop, _push, _adj, _one = pop, push, adj, one
            _get = buckets.get
            while heap:
                cur = _pop(heap)
                bucket = buckets.pop(cur, None)
                if bucket is None:
                    continue
                for u in bucket:
                    if dist[u] != cur:
                        continue
                    for e in _adj[u]:
                        x = u + e
                        v = x & 32767
                        nd = cur + (x >> 15)
                        if nd < dist[v]:
                            dist[v] = nd
                            e = _one[v]
                            while e > -32768:
                                x = v + e
                                v = x & 32767
                                nd += x >> 15
                                if nd < dist[v]:
                                    dist[v] = nd
                                    e = _one[v]
                                else:
                                    break
                            else:
                                if e == -32768:
                                    b = _get(nd)
                                    if b is None:
                                        buckets[nd] = [v]
                                        _push(heap, nd)
                                    else:
                                        b.append(v)
            if len(items) == q:
                ans = [dv if dv != inf else -1
                       for dv in map(dist.__getitem__, qt)]
            else:
                for i in items:
                    dv = dist[qt[i] if packed is None else i & 32767]
                    if dv != inf:
                        ans[i] = dv
            continue
        if many:
            run += 1
            dist[s] = s
            mark[s] = run
            heap = [s]
            _pop, _push, _adj, _one = pop, push, adj, one
            _dist, _mark, _tmark = dist, mark, tmark
            if targets is None and len(items) * 16 <= n:
                # No target set was built (many sources): mark
                # distinct targets here, capped like rem; a
                # partial marking is harmless once rem is 0.
                for i in items:
                    t = qt[i] if packed is None else i & 32767
                    if _tmark[t] != run:
                        _tmark[t] = run
                        rem += 1
                        if rem > cap:
                            rem = 0
                            break
            elif rem:
                for t in targets:
                    _tmark[t] = run
            while heap:
                key = _pop(heap)
                u = key & 32767
                if key != _dist[u] or _mark[u] != run:
                    continue
                if rem and _tmark[u] == run:
                    _tmark[u] = 0
                    rem -= 1
                    if rem == 0:
                        break
                for e in _adj[u]:
                    nk = key + e
                    v = nk & 32767
                    if _mark[v] != run or nk < _dist[v]:
                        _dist[v] = nk
                        _mark[v] = run
                        e = _one[v]
                        while e > -32768:
                            if rem and _tmark[v] == run:
                                _push(heap, nk)
                            nk += e
                            v = nk & 32767
                            if _mark[v] != run or nk < _dist[v]:
                                _dist[v] = nk
                                _mark[v] = run
                                e = _one[v]
                            else:
                                break
                        else:
                            if e == -32768 or \
                                    (rem and _tmark[v] == run):
                                _push(heap, nk)
            for i in items:
                t = qt[i] if packed is None else i & 32767
                if _mark[t] == run:
                    ans[i] = _dist[t] >> 15
            continue
        # Packed-key distances: dist[v] = (distance << 15) | v, so
        # heap keys compare directly against dist with no shifting.
        dist = [big] * n
        dist[s] = s
        heap = [s]
        _pop, _push, _adj, _one = pop, push, adj, one
        if not rem and branchy:
            # Almost every node branches: chain bypass checks
            # would cost more than the rare extra heap traffic.
            while heap:
                key = _pop(heap)
                u = key & 32767
                if key != dist[u]:
                    continue
                for e in _adj[u]:
                    nk = key + e
                    v = nk & 32767
                    if nk < dist[v]:
                        dist[v] = nk
                        _push(heap, nk)
        elif not rem:
            # No early stop: tightest loop, no mark checks.
            # Outdegree-1 chains are bypassed without heap traffic.
            while heap:
                key = _pop(heap)
                u = key & 32767
                if key != dist[u]:
                    continue
                for e in _adj[u]:
                    nk = key + e
                    v = nk & 32767
                    if nk < dist[v]:
                        dist[v] = nk
                        e = _one[v]
                        while e > -32768:
                            nk += e
                            v = nk & 32767
                            if nk < dist[v]:
                                dist[v] = nk
                                e = _one[v]
                            else:
                                break
                        else:
                            if e == -32768:
                                _push(heap, nk)
        elif branchy:
            mark = bytearray(n)
            for t in targets:
                mark[t] = 1
            while heap:
                key = _pop(heap)
                u = key & 32767
                if key != dist[u]:
                    continue
                if mark[u]:
                    mark[u] = 0
                    rem -= 1
                    if rem == 0:
                        break
                for e in _adj[u]:
                    nk = key + e
                    v = nk & 32767
                    if nk < dist[v]:
                        dist[v] = nk
                        _push(heap, nk)
        else:
            mark = bytearray(n)
            for t in targets:
                mark[t] = 1
            while heap:
                key = _pop(heap)
                u = key & 32767
                if key != dist[u]:
                    continue
                if mark[u]:
                    mark[u] = 0
                    rem -= 1
                    if rem == 0:
                        break
                for e in _adj[u]:
                    nk = key + e
                    v = nk & 32767
                    if nk < dist[v]:
                        dist[v] = nk
                        # A target on a bypassed chain is pushed so
                        # early stop can count it when it settles.
                        e = _one[v]
                        while e > -32768:
                            if mark[v]:
                                _push(heap, nk)
                            nk += e
                            v = nk & 32767
                            if nk < dist[v]:
                                dist[v] = nk
                                e = _one[v]
                            else:
                                break
                        else:
                            if e == -32768 or mark[v]:
                                _push(heap, nk)
        if len(items) == q:
            ans = [dist[t] >> 15 if dist[t] != big else -1
                   for t in qt]
        else:
            for i in items:
                dv = dist[qt[i] if packed is None else i & 32767]
                if dv != big:
                    ans[i] = dv >> 15
    _KEEP.append(locals())
    return list(map(ans.__getitem__, packed)) \
        if packed is not None else ans


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as f:
        ans = solve(f.read())
    out = "/output/" + name[:-3] + ".out" if name.endswith(".in") \
        else "/output/" + name + ".out"
    with open(out, "w") as f:
        if len(ans) > 20000 and len(set(ans)) * 4 < len(ans):
            # Repeated answers: format each distinct value once.
            text = {a: str(a) + "\n" for a in set(ans)}
            f.write("".join([text[a] for a in ans]))
        else:
            f.write("\n".join([str(a) for a in ans]))
            f.write("\n")
    # Output is closed and flushed; skip interpreter teardown.
    os._exit(0)

main()
