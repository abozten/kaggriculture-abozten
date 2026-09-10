"""Extract the three new public notebooks into runnable agent directories.

Each notebook publishes its agent a different way, and each carries its own
integrity hash. We verify against those hashes so a silently-edited notebook
cannot become a benchmark opponent.

    python extract_public.py
"""

import hashlib
import io
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "kaggle_logs")

# notebook -> (agent dir, expected sha256 of main.py)
SINGLE_FILE = {
    "kaggriculture-frontier-the-soil-remembers-rain.ipynb": (
        "_frontier", "6c1f6dfa29f1064608f7760e827897aa6c590f9ba7550ecff23610c5ecabac2d"),
    "kaggriculture-structured-economic-policy-v2.ipynb": (
        "_econ", "02b1fee4b0e48027d4d3baeeb99518346f4fc5a14724cdb202d09a3425b15a79"),
}
MULTI_FILE = ("kaggriculture-two-coins-one-sheep-lb-2700.ipynb", "_twocoins")


def cells(name):
    with io.open(os.path.join(ROOT, name), encoding="utf-8") as stream:
        return [("".join(c["source"]), c["cell_type"]) for c in json.load(stream)["cells"]]


def write(dirname, filename, data):
    target = os.path.join(OUT, dirname)
    os.makedirs(target, exist_ok=True)
    path = os.path.join(target, filename)
    with open(path, "wb") as handle:
        handle.write(data)
    return path


def extract_single(notebook, dirname, sha):
    """AGENT_SOURCE is a str literal holding the whole agent; eval just that assignment."""
    for source, kind in cells(notebook):
        if kind != "code" or not source.startswith("AGENT_SOURCE="):
            continue
        namespace = {}
        # The cell also prints a hash check; take only the assignment line.
        exec(compile(source.split("\nORIGINAL_CANDIDATE_SHA")[0], "<nb>", "exec"), namespace)
        data = namespace["AGENT_SOURCE"].encode("utf-8")
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            raise SystemExit("%s: AGENT_SOURCE sha %s != published %s" % (notebook, got, sha))
        write(dirname, "main.py", data)
        return len(data)
    raise SystemExit("%s: no AGENT_SOURCE cell" % notebook)


def extract_assets(source, dirname):
    """Restore the notebook's embedded, hash-checked data files (actions.json)."""
    import base64
    import gzip

    namespace = {}
    body = source.split("EMBEDDED_ASSETS = ", 1)[1].split("restored_assets = ", 1)[0].rstrip()
    exec(compile("EMBEDDED_ASSETS = " + body, "<nb>", "exec"), namespace)
    names = []
    for name, (size, sha, payload) in namespace["EMBEDDED_ASSETS"].items():
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(payload, validate=True))) as stream:
            data = stream.read(size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise SystemExit("embedded asset integrity failure: %s" % name)
        write(dirname, name, data)
        names.append(name)
    return names


def extract_multi(notebook, dirname):
    """This one publishes real %%writefile cells plus settings and embedded assets."""
    written = {}
    settings = None
    assets = []
    for source, kind in cells(notebook):
        if kind != "code":
            continue
        if "EMBEDDED_ASSETS = " in source:
            assets = extract_assets(source, dirname)
        elif source.startswith("%%writefile "):
            head, body = source.split("\n", 1)
            name = head[len("%%writefile "):].strip()
            written[name] = write(dirname, name, body.replace("\r\n", "\n").encode("utf-8"))
        elif source.startswith("SETTINGS = "):
            namespace = {}
            exec(compile(source.split("\n")[0], "<nb>", "exec"), namespace)
            settings = namespace["SETTINGS"]
    if settings is None:
        raise SystemExit("%s: no SETTINGS cell" % notebook)
    write(dirname, "settings.json",
          (json.dumps(settings, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    if "main.py" not in written:
        raise SystemExit("%s: no main.py writefile cell" % notebook)
    if "actions.json" not in assets:
        raise SystemExit("%s: actions.json was not restored" % notebook)
    return sorted(written) + ["settings.json"] + sorted(assets), settings


if __name__ == "__main__":
    for notebook, (dirname, sha) in SINGLE_FILE.items():
        size = extract_single(notebook, dirname, sha)
        print("%-12s %7d bytes  sha ok  <- %s" % (dirname, size, notebook))
    names, settings = extract_multi(*MULTI_FILE)
    print("%-12s %s  settings=%s  <- %s" % (MULTI_FILE[1], names, settings, MULTI_FILE[0]))
