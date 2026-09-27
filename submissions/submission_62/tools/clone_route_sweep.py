"""Sweep distinct existing route tapes on the clone losses left unrecovered by existing variants."""
import contextlib
import hashlib
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
HERE = ROOT / "submissions" / "submission_62"
RUNS = HERE / "runs" / "official62"
sys.path.insert(0, str(ROOT / "submissions" / "submission_60" / "tools"))
import pinned


def main():
    summary = [json.loads(line) for line in (RUNS / "summary.jsonl").open(encoding="utf-8")]
    anatomy = [json.loads(line) for line in (RUNS / "anat62.jsonl").open(encoding="utf-8")]
    candidate_rows = [json.loads(line) for line in (RUNS / "clone_candidates.jsonl").open(encoding="utf-8")]
    prior_route = [json.loads(line) for line in (RUNS / "clone_route_candidates.jsonl").open(encoding="utf-8")]
    meta = {int(row["episode"]): row for row in summary}
    paths = {int(path.name.split("-")[1]): path for path in (RUNS / "losses").glob("episode-*-replay.json")}

    # Determine the remaining unresolved clone losses from all tested options and forced routes.
    best = {}
    for row in candidate_rows:
        best[row["episode"]] = max(best.get(row["episode"], row["official_margin"]), row["pinned_margin"])
    for row in prior_route:
        best[row["episode"]] = max(best.get(row["episode"], row["official_margin"]), row["pinned_margin"])
    targets = {ep for ep, margin in best.items() if margin <= 0}

    # Keep one representative per distinct nonterminal action tape.
    source_path = HERE / "dist" / "main.py"
    ns = {"__name__": "__agent__"}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        exec(compile(source_path.read_text(encoding="utf-8"), str(source_path), "exec"), ns)
    representatives = {}
    for route, tape in ns["_ROUTES"].items():
        if route == 2:
            continue
        signature = hashlib.sha256(json.dumps(tape[:648], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        representatives.setdefault(signature, route)
    routes = sorted(representatives.values())

    build = HERE / "build" / "clone_route_sweep"
    build.mkdir(parents=True, exist_ok=True)
    base = source_path.read_text(encoding="utf-8")
    out = RUNS / "clone_route_sweep.jsonl"
    done = {(r["episode"], r["route"]) for r in map(json.loads, out.open(encoding="utf-8"))} if out.exists() else set()
    jobs = []
    for ep in sorted(targets):
        record = meta[ep]
        anatomy_row = next(row for row in anatomy if int(row["ep"]) == ep)
        if "PUBLIC" not in record["type"] or max(anatomy_row["dist"][:6]) > 1:
            continue
        replay = paths[ep]
        source = json.load(replay.open(encoding="utf-8"))
        seat = source["info"]["TeamNames"].index("abozten")
        for route in routes:
            if (ep, route) in done:
                continue
            agent = build / f"route{route}.py"
            if not agent.exists():
                agent.write_text(base + f"\n# Isolated clone recovery route sweep.\n_S58_FORCE = {route}\n", encoding="utf-8")
            jobs.append((ep, route, replay, seat, record["margin"], agent))
    print("targets", sorted(targets), "routes", len(routes), "jobs", len(jobs), flush=True)
    with out.open("a", encoding="utf-8") as sink:
        for index, (ep, route, replay, seat, margin, agent) in enumerate(jobs, 1):
            result = pinned.run(str(replay), seat, str(agent))
            row = {"episode": ep, "route": route, "opponent": result["rival"], "official_margin": margin,
                   "pinned_margin": result["margin"], "delta": result["margin"] - margin,
                   "shops_ok": result["shops_ok"]}
            sink.write(json.dumps(row, ensure_ascii=False) + "\n"); sink.flush()
            if index % 6 == 0:
                print("completed", index, "/", len(jobs), flush=True)
    rows = [json.loads(line) for line in out.open(encoding="utf-8")]
    for ep in sorted(targets):
        group = [row for row in rows if row["episode"] == ep]
        if not group:
            continue
        print("target", ep, group[0]["opponent"], "base", round(group[0]["official_margin"]),
              "best", [(row["route"], round(row["delta"]), round(row["pinned_margin"]))
                       for row in sorted(group, key=lambda row: row["pinned_margin"], reverse=True)[:5]])


if __name__ == "__main__":
    main()
