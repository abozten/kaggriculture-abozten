"""Force existing action tapes at the day-6 choice on current Sub62 clone-loss worlds."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
HERE = ROOT / "submissions" / "submission_62"
RUNS = HERE / "runs" / "official62"
sys.path.insert(0, str(ROOT / "submissions" / "submission_60" / "tools"))
import pinned

ROUTES = (105, 107, 120)


def main():
    summary = [json.loads(line) for line in (RUNS / "summary.jsonl").open(encoding="utf-8")]
    anatomy = [json.loads(line) for line in (RUNS / "anat62.jsonl").open(encoding="utf-8")]
    meta = {int(row["episode"]): row for row in summary}
    paths = {int(path.name.split("-")[1]): path for path in (RUNS / "losses").glob("episode-*-replay.json")}
    build = HERE / "build" / "clone_route_probe"
    build.mkdir(parents=True, exist_ok=True)
    base = (HERE / "dist" / "main.py").read_text(encoding="utf-8")
    out = RUNS / "clone_route_candidates.jsonl"
    previous = {(r["episode"], r["route"]) for r in map(json.loads, out.open(encoding="utf-8"))} if out.exists() else set()
    jobs = []
    for row in anatomy:
        ep = int(row["ep"]); record = meta[ep]
        if "PUBLIC" not in record["type"] or record["margin"] >= 0 or max(row["dist"][:6]) > 1:
            continue
        source = json.load(paths[ep].open(encoding="utf-8"))
        seat = source["info"]["TeamNames"].index("abozten")
        for route in ROUTES:
            if (ep, route) in previous:
                continue
            agent = build / f"route{route}.py"
            if not agent.exists():
                agent.write_text(base + f"\n# Isolated clone recovery probe.\n_S58_FORCE = {route}\n", encoding="utf-8")
            jobs.append((ep, route, paths[ep], seat, record["margin"], agent))
    print("jobs", len(jobs), flush=True)
    with out.open("a", encoding="utf-8") as sink:
        for i, (ep, route, replay, seat, margin, agent) in enumerate(jobs, 1):
            r = pinned.run(str(replay), seat, str(agent))
            row = {"episode": ep, "route": route, "opponent": r["rival"], "official_margin": margin,
                   "pinned_margin": r["margin"], "delta": r["margin"] - margin, "shops_ok": r["shops_ok"]}
            sink.write(json.dumps(row, ensure_ascii=False) + "\n"); sink.flush()
            if i % 6 == 0:
                print("completed", i, "/", len(jobs), flush=True)
    rows = [json.loads(line) for line in out.open(encoding="utf-8")]
    for route in ROUTES:
        group = [r for r in rows if r["route"] == route]
        print("route", route, "n", len(group), "mean delta", round(sum(r["delta"] for r in group) / len(group)),
              "recovered", sum(r["pinned_margin"] > 0 for r in group), "regressions", sum(r["delta"] < 0 for r in group))
        for r in sorted(group, key=lambda r: r["pinned_margin"]):
            print(" ", r["episode"], r["opponent"], round(r["official_margin"]), round(r["delta"]), round(r["pinned_margin"]))


if __name__ == "__main__":
    main()
