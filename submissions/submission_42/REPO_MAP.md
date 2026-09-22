# Repository map (Sub42)

```text
src/kaggriculture/
├── entrypoint.py               stable import surface (`agent`)
├── layers/
│   ├── sub40c.py               frozen MPC + Sub41 pump gate (max 40, conf>0.5,
│                               $1/unit hurdle, premium-backlog skip)
│   └── sub42.py                current route-selection override + final `agent`
├── legacy/
│   └── sub39_runtime.py        frozen historical wrapper chain through Sub39
├── payloads/
│   ├── r108.b85                encoded route/schedule data
│   └── v92_p.b85               encoded policy/route library
└── mpc/
    └── README.md               target extraction boundaries

tools/
├── build_submission.py         emits self-contained `dist/main.py`
│                               (legacy + sub40c body + sub42 body)
├── probe_tape.py               one-cell instrumented probe vs recorded tape
└── analyze_monolith.py         AST-only symbol/wrapper inventory
```

## Current-layer symbols

The final layer starts at the `_SUB40C_PARENT = agent` capture: at the
step-144 route adoption, when the parent picks route 9 on an egg-demand yarn
board, rewrite the router latch to route 101 (route 9's goose-twin) and lock
the `_v9_herd` latch so geese stay geese. Yields to the day-27 force at 648.

## Layer history

- Sub40C + Sub41 pump gate (inherited). Premium floors tried and reverted:
  tape showed withholding structurally-crashed premiums strands them into the
  terminal floor dump.
- Sub42 v1 worker graft (coop-fill) probe-proven harmful (escapes) and cut.
- Sub42 v3 route-selection override (current).
