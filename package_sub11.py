"""Assemble and verify submission 11.

Submission 11 is the *frontier* chassis carrying submission 9's price-aware
market overlay -- the same overlay submission 10 ships, moved onto a chassis that
has a late land-and-livestock branch submission 10's chassis lacks.

Against the field (v31, econ, frontier, twocoins), 28 seeds, both seats:

    submission_9    82/112 (73%)  $  +750
    submission_10   89/112 (79%)  $+1,254
    submission_11  106/112 (95%)  $+3,372

See submissions/submission_11/README.md for where that comes from and how it was
measured.

    python package_sub11.py            # build the directory and the archive
    python package_sub11.py validate   # load the archive as the runner does

The archive is built USTAR + deterministic gzip so the same inputs always give
the same bytes, and it is read back and compared member by member before it is
allowed to count as built.
"""

import contextlib
import hashlib
import io
import os
import shutil
import sys
import tarfile

ROOT = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(ROOT, "kaggle_logs")
OUT = os.path.join(ROOT, "submissions", "submission_11")

# packaged name -> source path
MEMBERS = {
    "main.py": os.path.join(ROOT, "overlay_main.py"),
    "chassis_core.py": os.path.join(LOGS, "_frontier", "main.py"),
    "market_overlay.py": os.path.join(ROOT, "submissions", "submission_9", "market_overlay.py"),
    "market_predictor.py": os.path.join(ROOT, "market_predictor.py"),
}


def build():
    os.makedirs(OUT, exist_ok=True)
    shutil.rmtree(os.path.join(OUT, "__pycache__"), ignore_errors=True)
    payload = {}
    for name, source in MEMBERS.items():
        if not os.path.isfile(source):
            raise SystemExit("missing %s; run extract_public.py first" % source)
        with open(source, "rb") as handle:
            payload[name] = handle.read()
        with open(os.path.join(OUT, name), "wb") as handle:
            handle.write(payload[name])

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
            raise SystemExit("archive members differ from the declared files")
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
    """Load the packaged archive exactly the way the competition runner does.

    The runner does not import an agent, it runs `exec(compile(src), {})` in an
    empty namespace and takes the last callable. That namespace has no
    `__file__`, so any module-level use of it fails the submission before a
    single step is played -- which is how submission 9's first cut failed. This
    chassis also reads `actions.json` from beside itself, so a working directory
    that is not the agent's own directory has to be survivable too.
    """
    import tempfile

    from kaggle_environments.agent import get_last_callable
    from kaggle_environments.utils import read_file

    archive = os.path.join(OUT, "submission.tar.gz")
    workdir = tempfile.mkdtemp(prefix="kg11_validate_")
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
        print("  self-play from the archive: $%s vs $%s (tie: %s)" % (
            format(farms[0]["money"], ",.0f"), format(farms[1]["money"], ",.0f"),
            farms[0]["money"] == farms[1]["money"]))
        print("  non-ok agent statuses: %s" % (bad or "none"))
        if bad:
            raise SystemExit("agent errored during the episode")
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
