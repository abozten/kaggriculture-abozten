# Submission 46: Ordered-Shop Route Context Bandit

Submission 46 builds directly on incumbent **Submission 44**, adding an ordered-shop contextual route bandit at step 144.

## Core Change

When the base router selects route `105` at step 144, Submission 46 checks the first two unlocked shops in `observation['town']['unlocked_shops']`. If the ordered shop pair matches one of four conservative profiles, the agent switches to route `107`:

```python
_RL_CONTEXT_POLICY = {
    ('BAKERY', 'ICE_CREAM_SHOP'): 107,
    ('ICE_CREAM_SHOP', 'BAKERY'): 107,
    ('SMOOTHIE_SHOP', 'FARMERS_MARKET'): 107,
    ('SMOOTHIE_SHOP', 'ICE_CREAM_SHOP'): 107,
}
```

If the shops do not match or the initial route is not 105, the router follows the existing parent policy. All Sub44 features—including opening-fingerprint market thresholds, post-drain early sales, MPC microstructure execution, cow state machine, and physical worker plans—are fully preserved.

## Validation Results

In official direct-interpreter paired evaluation against 4 opponents (`sub39`, `v50`, `v54`, and the `sub44` mirror) across 4 holdout seeds and both seats (64 games, 32 paired tests):

- **Win Score:** $0.750 \to \mathbf{0.9375}$ (+18.75%)
- **Wins:** $20 \to \mathbf{30}$ (+10 wins out of 32 pairs)
- **Sub44 Mirror:** Won **8/8** games (+30.75 mean coin edge, breaking all mirror ties)
- **Mean Margin Delta:** **+29.66 coins** (median: +30.0 coins)
- **95% Bootstrap CI:** **[+27.47, +31.00] coins**
- **Adverse Flips:** **0** (no wins lost, no ties turned to losses)

## Build and Test

From `submissions/submission_46`:

```powershell
python tools/build_submission.py
python -m pytest
python tools/check_parity.py
```

Outputs:
- `dist/main.py`: Single-file standalone submission script.
- `dist/submission.tar.gz`: Gzipped tar archive containing only `main.py` at the root.

