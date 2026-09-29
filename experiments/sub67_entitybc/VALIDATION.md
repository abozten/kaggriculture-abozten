Local verification completed on 2026-09-29. This is software validation, not competition-strength evidence.

- Notebook: 19 cells; nbformat schema valid; every code cell compiles; bundled ZIP passed CRC verification.
- All five architectures: variable-unit padding agrees with separate-turn inference; gradients are finite.
- Worker-token arms respond to changes in another worker's inventory. Tile-only controls retain the expected invariance.
- Transformer layers have independently initialized matrix weights.
- Three replay-derived fixture games form disjoint train, calibration and validation subsets.
- Simulated interruption after an epoch checkpoint resumes to exactly the same CPU weights as uninterrupted training.
- Changed training schedules are rejected instead of silently reusing a checkpoint.
- Incomplete seat pairs do not enter paired confidence intervals.
- All five reduced-size arms completed a tiny local CUDA training run. A forward hook confirmed active BF16 autocast.
- PyTorch/NumPy float32 parity: maximum observed absolute logit difference about 1.6e-7 on the tiny fixtures.
- Float16 packaging changed one sampled raw unit argmax for the tiny worker-hybrid model; this is recorded,
  not hidden. The gauntlet evaluates the actual quantized NumPy package.
- Two full games of tiny exported models completed 719 action callbacks per player, both seats, zero exceptions,
  zero missing callbacks, and no measured action over one second. These random models earned zero coins;
  the check establishes execution only.
- Notebook setup, archive extraction, CUDA training, plots, parity, export, selection and report packaging
  were executed locally. Selection/report cells used explicitly marked synthetic game rows; real game execution
  was tested separately as described above. Google Drive mounting, pip installation and browser download were mocked/skipped.

Evidence files:

- `artifacts/entitybc_smoke_20260929_210628/report.json`
- `artifacts/entitybc_notebook_smoke_20260929_210955/report.json`

Full-size training, the full paired sweep, Colab execution, and competition-hardware runtime remain unverified.
No model is promoted or submitted.
