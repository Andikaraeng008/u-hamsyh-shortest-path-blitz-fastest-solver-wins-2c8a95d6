# Shortest Path Blitz solver

[![Make.fun bounty](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![Rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Andikaraeng008/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/rank.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![Reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Andikaraeng008/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/reward.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

Packed-key heapq Dijkstra once per distinct query source. All integers
are parsed from the input bytes in one pass; edges are stored packed
as single ints `(weight << 15) | target` in adjacency lists, and heap
entries are packed as `(distance << 15) | node`, so comparisons are
plain integer compares with exact big-integer distances. A search
stops early once every target asked of its source is settled when
few targets are asked; with many sources on small components a dict
distance map avoids allocating a fresh list of N entries per source.
Repeated query pairs reuse the per-source result. Python standard
library only; reads `/input/<id>.in` and writes `/output/<id>.out`.
