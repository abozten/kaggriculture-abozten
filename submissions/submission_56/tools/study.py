"""Small episode-held-out diagnostic for causal event codebooks.

This is a representation screen, not a live agent or a VQ model.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score, normalized_mutual_info_score

from causal_events import FEATURE_NAMES

INTENTS = ("PLANT", "WATER", "HARVEST", "FEED", "CARE", "FERTILIZE", "BUILD_COOP",
           "BUILD_PASTURE", "PLACE", "DROP", "COLLECT_FERTILIZER", "DIG", "HIRE",
           "BUY_LAND", "BUY_SEED", "BUY_ANIMAL", "BUY_PRODUCT", "SELL")


def attach_actions(rows, replay_dir):
    by_ep = {}
    for row in rows:
        by_ep.setdefault(row["ep"], []).append(row)
    for ep, subset in by_ep.items():
        replay = json.loads((replay_dir / f"episode-{ep}-replay.json").read_text(encoding="utf-8"))
        for row in subset:
            counts = Counter()
            for step in range(row["start"] + 1, row["end"] + 1):
                action = replay["steps"][step][row["seat"]].get("action") or {}
                for cmd in [action.get("farmer", []), *(action.get("hands", []) or [])]:
                    if cmd:
                        counts[cmd[0]] += 1
                for cmd in action.get("market", []) or []:
                    if cmd:
                        counts[cmd[0]] += int(cmd[2]) if len(cmd) >= 3 else 1
            row["intents"] = [counts[name] / (row["end"] - row["start"]) for name in INTENTS]


def scaled(rows, field):
    scale = np.array([1000, 1000] + [5] * 5 + [2] * 3 + [10] * 9 + [10] * 9)
    return np.array([row[field] for row in rows], dtype=float) / scale


def run(rows, train_eps):
    train = np.array([r["ep"] in train_eps for r in rows])
    test = ~train
    if not train.any() or not test.any():
        raise ValueError("Need disjoint training and test episodes")
    result = {"train_episodes": sorted(train_eps), "test_episodes": sorted({r["ep"] for r in rows} - train_eps),
              "train_segments": int(train.sum()), "test_segments": int(test.sum()),
              "event_counts": dict(Counter(r["reason"] for r in rows))}
    day_bins = np.array([r["start"] // 144 for r in rows])
    intents = np.array([r["intents"] for r in rows], dtype=float)
    causal = scaled(rows, "causal")
    intent_mean = np.mean(intents[train], axis=0)
    intent_std = np.std(intents[train], axis=0)
    intent_scaled = (intents - intent_mean) / np.maximum(intent_std, 0.1)
    phase_mean = np.array([np.mean(causal[train & (day_bins == day)], axis=0)
                           if np.any(train & (day_bins == day)) else np.mean(causal[train], axis=0)
                           for day in range(5)])
    variants = (("raw", scaled(rows, "raw")), ("causal", causal),
                ("causal_detrended", causal - phase_mean[day_bins]),
                ("joint_causal", np.concatenate((causal, 0.5 * intent_scaled), axis=1)),
                ("joint_causal_detrended", np.concatenate((causal - phase_mean[day_bins],
                                                           0.5 * intent_scaled), axis=1)))
    for field, x in variants:
        km = KMeans(n_clusters=8, random_state=56, n_init=10).fit(x[train])
        codes = km.predict(x)
        majority = Counter(codes[train]).most_common(1)[0][1] / int(train.sum())
        result[field] = {
            "train_code_counts": np.bincount(codes[train], minlength=8).tolist(),
            "test_code_counts": np.bincount(codes[test], minlength=8).tolist(),
            "test_reconstruction_mse": float(np.mean((x[test] - km.cluster_centers_[codes[test]]) ** 2)),
            "day_bin_nmi_test": float(normalized_mutual_info_score(day_bins[test], codes[test])),
            "majority_code_accuracy_train": float(majority),
        }
        # A code should describe what our program changes, not simply mirror
        # the rival's actions. Compare cash-effect variance explained by code.
        for name, index in (("own_cash", 0), ("rival_cash", 1)):
            target = x[test, index]
            total = np.mean((target - np.mean(target)) ** 2)
            error = np.mean((target - km.cluster_centers_[codes[test], index]) ** 2)
            result[field][f"{name}_effect_r2_test"] = float(1 - error / total) if total else None
        # Code assignment is offline; now ask whether the observable economic
        # context can select it on a held-out episode.
        for label, context in (
            ("clock", np.array([[r["start"] / 720, r["start"] % 24 / 24, r["seat"]] for r in rows])),
            ("state", np.array([[r["start"] / 720, r["start"] % 24 / 24, r["seat"], *r["context"]]
                                for r in rows])),
        ):
            clf = RandomForestClassifier(n_estimators=100, max_depth=6, min_samples_leaf=4,
                                         random_state=56, n_jobs=1).fit(context[train], codes[train])
            pred = clf.predict(context[test])
            result[field][f"{label}_code_accuracy_test"] = float(np.mean(pred == codes[test]))
            result[field][f"{label}_balanced_accuracy_test"] = float(balanced_accuracy_score(codes[test], pred))
            if label == "state":
                predicted_codes = pred
        means = np.array([np.mean(intents[train & (codes == code)], axis=0)
                          if np.any(train & (codes == code)) else np.mean(intents[train], axis=0)
                          for code in range(8)])
        baseline = np.mean((intents[test] - np.mean(intents[train], axis=0)) ** 2)
        for label, selected in (("oracle", codes[test]), ("state_selected", predicted_codes)):
            error = np.mean((intents[test] - means[selected]) ** 2)
            result[field][f"{label}_action_intent_r2_test"] = float(1 - error / baseline) if baseline else None
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replay-dir", type=Path, default=Path(__file__).resolve().parents[3] / "replays" / "dsm")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line]
    attach_actions(rows, args.replay_dir)
    eps = sorted({r["ep"] for r in rows})
    if len(eps) < 4:
        raise SystemExit("Need at least four episodes")
    # One held-out episode per DSM seat; no transition from those games is used in fitting.
    test_eps = {max(r["ep"] for r in rows if r["seat"] == seat) for seat in (0, 1)}
    report = run(rows, set(eps) - test_eps)
    report["features"] = FEATURE_NAMES
    report["intents"] = INTENTS
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
