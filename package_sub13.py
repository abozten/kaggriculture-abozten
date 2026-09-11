"""Assemble and verify submission 13.

Submission 13 is submission 12 plus a *terminal liquidation ramp*.

Submission 12 left steps 701-717 to the stored route and dumped the whole shed
on LAST_STEP. The engine quotes every unit against the pre-commit supply and
interleaves both players' orders unit by unit, so when two fixed-clock agents
both liquidate on the final turn they split one collapsing curve down to the $1
floor. The ramp instead lets the existing market overlay keep working through
701-717 with the accepted price walked down toward the floor as the last turn
approaches, and with `glut_only` dropped -- at the end of the season there is no
later price to protect and no route schedule left to wait for. Stock therefore
leaves into turns the opponent is not selling into, at the undepressed top of
the curve, and LAST_STEP stays as the backstop for whatever is left.

The chassis is byte-identical to submission 12's; only `main.py` and
`market_overlay.py` differ.

Against submission 12 (all 28 seeds, both seats): 24W-3T-1L, +$150/seed mean,
worst seed -$7. With the ramp disabled (KG_TERM=0) the delta is exactly $0 on
every seed, so the layer is inert when off.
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
OUT = os.path.join(ROOT, "submissions", "submission_13")

# main.py and market_overlay.py are submission 12's carrying the ramp patch and
# live in the submission directory itself; the chassis is rebuilt from source.
MAIN_SRC = os.path.join(OUT, "main.py")
OVERLAY_SRC = os.path.join(OUT, "market_overlay.py")
PREDICTOR_SRC = os.path.join(ROOT, "market_predictor.py")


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
    workdir = tempfile.mkdtemp(prefix="kg13_validate_")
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
