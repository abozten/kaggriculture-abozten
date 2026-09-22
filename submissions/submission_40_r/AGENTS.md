# Working on submission_40_r

- Edit the focused files in `src/kaggriculture/layers/` and run `python -m pytest`.
- Run `python tools/pack_kaggle.py` to rebuild the Kaggle archive.
- Preserve the bundle order and each `# KAGGLE_BODY_START` marker. Imports above
  the markers are for development; Kaggle runs all bodies in one namespace.
- Keep `legacy/sub39_runtime.py` and `payloads/` stable unless intentionally
  changing historical behavior. Do not read the encoded payloads as source.
