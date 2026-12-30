# Which one is free of the fault?

Two versions, A and B, of the same passage of a film. You made neither, and nobody will tell you which is newer: do not guess.

**The pictures:** {{PAIR}}. A row marked A stands above a row marked B; the number is the second of the film, the same for both.

**What is spoken there:** {{LINES}}

**The fault somebody found in one or both of them:** {{FAULT}}

Follow A from picture to picture, then B. What moves, from where to where, and what is being said at that second? Then answer:

- `free`: `A`, `B`, `both` or `neither`: which one is free of *this fault*? Judge the fault, not the version. Something merely different, brighter or better framed is no cure. If you have to search for the fault in both, say `both`.
- `seen`: one sentence for A and one for B: what the pictures show at the place of the fault, with the second.
- `new_fault`: `A`, `B`, `both` or `no`: is something else plainly broken: a thing that floats, sinks into another, is missing, cannot be made out? Blur in a quick camera move is not broken. Name it and its second.
- `keep`: `A`, `B` or `same`: the one you would put into the film. If you have to search for the difference, it is `same`.

Answer only with this JSON:

```json
{"free": "", "seen": {"A": "", "B": ""}, "new_fault": "no", "what": "", "keep": "", "why": ""}
```
