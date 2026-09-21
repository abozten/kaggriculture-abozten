# Submission 40

Stateful Marginal Economic Compiler with Priority Invariance & Microstructure Optimization:

- **Stateful Marginal Economic Compiler**: Replaces ad-hoc queue insertions and priority-inverting slot shifts with an explicit priority taxonomy (MUST > CRITICAL > OPTIONAL).
- **Strict Priority Invariance**: Survival feed (`BUY_PRODUCT WHEAT`), confirmed pump unwind (`SELL WHEAT`), and critical worker hiring are guaranteed execution slots (MUST level) and cannot be starved or evicted by speculative orders.
- **Liquidity-Aware Dependency DAG**: Sequences sell orders before buy/hire orders within the 10-slot limit to monetize inventory and unlock cash for downstream critical actions in the same turn.
- **Exact Micro-Simulation of Town Drain**: Models integer price curve dynamics and multi-step town shop consumption windows to maximize realized VWAP efficiency.
- **Two-Stage Pump Entry Fill Reconciliation**: Tracks requested versus actual filled wheat volume and manages partial unwind state machines safely.
- **Infeasible Discretionary Buy Pruning**: Protects cash reserves and prevents negative bank balances from unexecuted sales or market price shocks.
- **Sub-24 Opening Guard**: Preserves calibrated early-game wheat washes and guarantees the $1,034 cash threshold required for step-25 hiring.
