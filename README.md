# Shortest Path Blitz solver

[![Make.fun bounty](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![Rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Andikaraeng008/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/rank.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![Reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Andikaraeng008/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/reward.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

Exact Dijkstra tuned per graph shape, all inside one function so the
hot loops use local variables. Repeated query pairs are deduped
at byte level before parsing, so the scanner never sees the
repeats, and when there are many sources but at most 16 distinct
targets the reversed graph is searched from each target instead. Integers are parsed with a reused C
JSON scanner; heap entries are packed as `(distance << 15) | node`
and edges stored as deltas from the source key, so a relaxation is
one addition, keeping exact big-integer distances. Outdegree-1
chains are bypassed without heap traffic and leaf nodes are never
pushed, except on mostly-branching graphs (grids), where the bypass
checks cost more than the rare extra heap traffic and loops push
directly. Few distinct query pairs use bidirectional Dijkstra settling
up to 64 nodes per side per call, with the candidate limit
hoisted out of the batch and candidate sums computed only where
the other side has reached the node, tiny tie-heavy weights
(even with a few shortcuts up to 64) use bucket (Dial) search,
many sources on small components reuse timestamped distance
arrays, and a search stops early once every target asked of its
source is settled when few targets are asked. Query grouping
stores bare indices (a .get loop when sources are mostly
distinct, try/except when they repeat), target sets are skipped
when there are hundreds of sources and the many-source loop
marks targets itself, a single-source answer fill is one
list comprehension, and repeated answers are formatted once per
distinct value. Cyclic GC is disabled and, once the output file is
closed, the process exits via `os._exit` with its one-case data
structures kept alive, skipping deallocation and interpreter
teardown. Python standard library only; reads `/input/<id>.in`
and writes `/output/<id>.out`.
