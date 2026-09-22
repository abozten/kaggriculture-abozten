# Kaggriculture agent — context-safe refactor

This repository is a behavior-preserving first decomposition of the uploaded monolith.

## What changed

- The two giant encoded payloads are external data files, not Python source.
- Historical behavior through Submission 39 lives in `src/kaggriculture/legacy/sub39_runtime.py`.
- The current Sub40C MPC/controller layer lives separately in `src/kaggriculture/layers/sub40c.py`.
- `tools/build_submission.py` reconstructs a single-file Kaggle `dist/main.py`.
- The initial generated submission is required to match the uploaded source exactly:
  `cb118d9e8627b677b13889ab6b04f8defb8b100db43980d12259582b7ee14511`.
- Structural maps are generated without asking an LLM to read the monolith.

## Daily workflow

```bash
python -m pytest
python tools/build_submission.py
python tools/analyze_monolith.py
```

For local imports:

```bash
PYTHONPATH=src python -c "from kaggriculture import agent; print(agent)"
```

## Why the legacy runtime is still large

The original file repeatedly captures and redefines `agent` and also uses `exec(...)`
blocks that mutate the shared global namespace. Splitting historical sections into
independent Python modules immediately can change late-bound global lookup behavior.

So the safe sequence is:

1. externalize opaque data,
2. isolate the actively edited final layer,
3. lock exact build equivalence,
4. then extract current logic behind explicit interfaces,
5. only later untangle historical wrappers.

See `AGENTS.md` and `src/kaggriculture/mpc/README.md`.
