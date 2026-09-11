"""Assemble and verify submission 14.

Submission 14 is submission 13 plus *opponent conditioning*.

Every farms[...] access in the chassis is indexed by our own seat, so the agent
has never read the opponent's state. `farms` is shared in this engine, so their
money is public and free to read (their shed and per-farmer inventories are
not, which is why the gap is measured in money).

The score is final money and the prize is rank, so what a sale is worth depends
on whether we are ahead. `market_overlay.RIVAL` scales the price the overlay
insists on before releasing stock, interpolated by tanh of the money gap. When
comfortably ahead the overlay grows patient and stops handing stock to a market
it no longer needs to beat; when not ahead the multiplier is 1.0 and the agent
is submission 13 exactly.

Measured against the public field, 12 tuning seeds, both seats:

    submission 13 (baseline)             35/36   +$3,420   worst   -$416
    clock control, overlay off after 288 36/36   +$4,102   worst   +$157
    clock control, overlay off after 360 36/36   +$4,119   worst   +$245
    clock control, overlay off after 480 36/36   +$4,108   worst   +$555
    RIVAL lead 8.0                       36/36   +$4,962   worst +$2,061

The clock rows are the control that matters: we are ahead of this field from
about step 288, so "mute once ahead" could have been a timer in disguise. It is
not -- a plain step cutoff is flat to within $17 across a 200-step range, and
the gap-conditioned rule beats the best of them by about $850 a seed.

Two things are deliberately NOT tuned:

* `trail` stays 1.0. Against a field we beat ~97% of the time the trailing
  branch essentially never executes, so any value fitted to it would be noise.
  Leaving it inert also means the agent is byte-for-byte submission 13 whenever
  it is behind -- the regime this sweep could not measure.
* The distress/`aim` layer ships switched off. See market_predictor for the
  record of why.
"""

import contextlib
import hashlib
import io
import os
import shutil
import sys
import tarfile

import package_sub12 as P12

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "submissions", "submission_14")

MAIN_SRC = os.path.join(OUT, "main.py")
OVERLAY_SRC = os.path.join(OUT, "market_overlay.py")
PREDICTOR_SRC = os.path.join(OUT, "market_predictor.py")


def build():
    os.makedirs(OUT, exist_ok=True)
    shutil.rmtree(os.path.join(OUT, "__pycache__"), ignore_errors=True)

    chassis = P12.build_fused_chassis()
    vendored = os.path.join(ROOT, "submissions", "submission_12", "chassis_core.py")
    if open(vendored, "rb").read() != chassis:
        raise SystemExit("fused chassis no longer matches submission 12's")

    payload = {
        "main.py": open(MAIN_SRC, "rb").read(),
        "chassis_core.py": chassis,
        "market_overlay.py": open(OVERLAY_SRC, "rb").read(),
        "market_predictor.py": open(PREDICTOR_SRC, "rb").read(),
    }

    for name, content in payload.items():
        with open(os.path.join(OUT, name), "wb") as handle:
            handle.write(content)

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.USTAR_FORMAT,
                      compresslevel=9) as archive:
        for name in sorted(payload):
            entry = tarfile.TarInfo(name)
            entry.size = len(payload[name])
            entry.mtime = entry.uid = entry.gid = 0
            entry.uname = entry.gname = ""
            entry.mode = 0o644
            archive.addfile(entry, io.BytesIO(payload[name]))
    raw = buffer.getvalue()

    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        if archive.getnames() != sorted(payload):
            raise SystemExit("archive members differ from declared files")
        for name in payload:
            if archive.extractfile(name).read() != payload[name]:
                raise SystemExit("archive readback failed: %s" % name)

    target = os.path.join(OUT, "submission.tar.gz")
    with open(target, "wb") as handle:
        handle.write(raw)

    print("  %d members, %s bytes" % (len(payload), format(len(raw), ",")))
    for name in sorted(payload):
        print("    %-20s %10s bytes  %s" % (
            name, format(len(payload[name]), ","),
            hashlib.sha256(payload[name]).hexdigest()[:16]))
    print("  archive sha256 %s" % hashlib.sha256(raw).hexdigest())
    return target


def validate():
    import tempfile
    from kaggle_environments.agent import get_last_callable
    from kaggle_environments.utils import read_file

    archive = os.path.join(OUT, "submission.tar.gz")
    workdir = tempfile.mkdtemp(prefix="kg14_validate_")
    cwd = os.getcwd()
    try:
        with tarfile.open(archive) as tar:
            print("  archive members: %s" % tar.getnames())
            tar.extractall(workdir)
        os.chdir(workdir)
        source = read_file("main.py")
        for label, path in (("path given", os.path.join(workdir, "main.py")),
                            ("path=None", None)):
            fn = get_last_callable(source, path=path)
            print("  loads with %-10s -> last callable is %r" % (label, fn.__name__))
            if fn.__name__ != "agent":
                raise SystemExit("runner would pick %r, not agent" % fn.__name__)

        fn = get_last_callable(source, path=os.path.join(workdir, "main.py"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle_environments import make

            env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": 700},
                       debug=True)
            env.run([fn, fn])
        farms = env.steps[-1][0].observation.farms
        bad = {s[0].status for s in env.steps} - {"ACTIVE", "DONE", "INACTIVE"}
        print("  self-play from archive: $%s vs $%s (tie: %s)" % (
            format(farms[0]["money"], ",.0f"), format(farms[1]["money"], ",.0f"),
            farms[0]["money"] == farms[1]["money"]))
        print("  non-ok agent statuses: %s" % (bad or "none"))
        if bad:
            raise SystemExit("agent errored during episode")
        # The tilt is identically 1.0 in a mirror match (equal money => tanh(0)),
        # so self-play cannot exercise it. Say so rather than imply coverage.
        print("  NOTE: self-play holds the money gap at 0, so RIVAL is inert here;")
        print("        the conditioning is exercised only against a different agent.")
        print("  VALIDATION OK")
    finally:
        os.chdir(cwd)
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    if mode == "build":
        build()
    else:
        validate()
