# MPC extraction target

`layers/sub40c.py` is intentionally kept behavior-equivalent first.

Once tests remain green, extract in this order:

1. `economics.py` — exact market price/cost/revenue functions.
2. `state.py` — persistent MPC state and rival-flow EMA.
3. `liquidity.py` — cash/shed reserves and hard feasibility constraints.
4. `optimizer.py` — marginal quantity and wheat round-trip optimization.
5. `compiler.py` — intent normalization, dependency resolution, and order admission.
6. `controller.py` — observation adapter and final action integration.

Do **not** modify the legacy wrapper chain while doing this. Add dependency injection
or narrow function arguments as each piece moves.
