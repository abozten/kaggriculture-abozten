# Repository map

```text
src/kaggriculture/
├── entrypoint.py               stable import surface (`agent`)
├── layers/
│   └── sub40c.py               current MPC / economic scheduler + final controller
├── legacy/
│   └── sub39_runtime.py        frozen historical wrapper chain through Sub39
├── payloads/
│   ├── r108.b85                encoded route/schedule data
│   └── v92_p.b85               encoded policy/route library
└── mpc/
    └── README.md               target extraction boundaries

tools/
├── build_submission.py         emits self-contained `dist/main.py`
└── analyze_monolith.py         AST-only symbol/wrapper inventory

analysis/
├── top_level_symbols.json
├── wrapper_chain.json
└── GENERATED_REPO_MAP.md

tests/
├── test_build_equivalence.py
└── test_structure.py
```

## Current-layer symbols

The final layer starts at the historical `_SUB39_PARENT = agent` capture and contains
the Sub40C telemetry, exact pricing/revenue helpers, rival-flow state, liquidity logic,
marginal quantity optimization, funding dependency resolution, order compiler,
controller, and final `agent`.

## Legacy access rule

Treat `legacy/sub39_runtime.py` as a compatibility boundary, not as normal context.
Search it by symbol name and open only a narrow range when necessary.
