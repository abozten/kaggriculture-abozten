"""Repair movement labels after legacy C++ dumps that relabeled PASS/moves.

The Sub 67 Python dump deliberately retains movement tokens even if movement
does not change position. This pass restores those tokens from the source tape
and refreshes `relabeled` counts. It is idempotent and writes only the selected
dataset.
"""
import glob
import gzip
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
S67 = Path(__file__).resolve().parents[1]
OUT = S67 / os.environ.get("S67_DATA", "data5")
os.environ.setdefault("S67_NSTYLE", "32")
import sys
sys.path.insert(0, str(S67 / "src"))
import feat as F  # noqa: E402

MOVES = {"NORTH": (0, -1), "SOUTH": (0, 1), "EAST": (1, 0), "WEST": (-1, 0), "PASS": (0, 0)}
PASS_ID = F.unit_token(["PASS"])
FALLBACK_PYTHON_EPS = {114540824, 114919554}


def main():
    index = OUT / "index.jsonl"
    rows = [json.loads(line) for line in index.open(encoding="utf-8")]
    tapes = {}
    for folder in (ROOT / "scratch" / "dsm_bc" / "tapes", ROOT / "scratch" / "top_bc" / "tapes"):
        for path in folder.glob("*.json.gz"):
            tapes.setdefault(int(path.name.split(".")[0]), path)
    changed_files = changed_labels = changed_counts = 0
    for row in rows:
        if not row.get("ok"):
            continue
        ep, seat = int(row["ep"]), int(row["seat"])
        path = OUT / f"{ep}_{seat}.npz"
        if not path.exists():
            raise FileNotFoundError(path)
        tape_path = tapes.get(ep)
        if tape_path is None:
            raise FileNotFoundError(f"no source tape for episode {ep}")
        tape = json.load(gzip.open(tape_path, "rt", encoding="utf-8"))
        with np.load(path, allow_pickle=False) as z:
            arrays = {k: z[k] for k in z.files}
        ut, units, ulab = arrays["ut"], arrays["units"], arrays["ulab"].copy()
        corrected_moves = 0
        inferred_relabeled = 0
        for turn in range(len(arrays["grid"])):
            slots = np.flatnonzero(ut == turn)
            action = tape["actions"][turn + 1][seat] or {}
            commands = [action.get("farmer") or ["PASS"]] + list(action.get("hands") or [])
            for u, slot in enumerate(slots):
                command = commands[u] if u < len(commands) else ["PASS"]
                op = command[0] if isinstance(command, list) and command else "PASS"
                token = F.unit_token(command)
                if op in MOVES:
                    x, y = int(units[slot, 1]), int(units[slot, 2])
                    dx, dy = MOVES[op]
                    if op == "PASS" or not (0 <= x + dx < 10 and 0 <= y + dy < 10):
                        corrected_moves += 1
                    if int(ulab[slot]) != token:
                        ulab[slot] = token
                        changed_labels += 1
                elif token != PASS_ID and int(ulab[slot]) == PASS_ID:
                    inferred_relabeled += 1
        if ep not in FALLBACK_PYTHON_EPS:
            new_count = inferred_relabeled
            if int(row.get("relabeled", 0)) != new_count:
                row["relabeled"] = new_count
                changed_counts += 1
        if not np.array_equal(ulab, arrays["ulab"]):
            arrays["ulab"] = ulab
            np.savez_compressed(path, **arrays)
            changed_files += 1

    tmp = index.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(tmp, index)
    print(json.dumps(dict(rows=len(rows), changed_files=changed_files,
                          changed_labels=changed_labels, changed_counts=changed_counts), indent=2))


if __name__ == "__main__":
    main()
