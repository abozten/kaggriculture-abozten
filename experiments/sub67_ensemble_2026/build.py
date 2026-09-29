"""Build isolated v2f/v3f prediction ensembles without training either model."""
import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
S67 = ROOT / "submissions" / "submission_67"
HERE = Path(__file__).resolve().parent


def assignment(tree, name):
    return next(node.value for node in tree.body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == name
                        for target in node.targets))


def main():
    v2path = S67 / "build/v2f/main.py"
    v3path = S67 / "build/v3f/main.py"
    base = v2path.read_text(encoding="utf-8")
    other = v3path.read_text(encoding="utf-8")
    v2, v3 = ast.parse(base), ast.parse(other)
    src2, src3 = ast.literal_eval(assignment(v2, "_SRC")), ast.literal_eval(assignment(v3, "_SRC"))
    if ast.dump(ast.parse(src2["feat"])) != ast.dump(ast.parse(src3["feat"])) or src2["net"] != src3["net"]:
        raise RuntimeError("v2f and v3f use incompatible encoders or network code")
    tau2, tau3 = ast.literal_eval(assignment(v2, "TAU")), ast.literal_eval(assignment(v3, "TAU"))
    if len(tau2) != 21 or len(tau3) != 21:
        raise RuntimeError("expected 21 market thresholds")
    payload = max((node.value for node in ast.walk(assignment(v3, "_W"))
                   if isinstance(node, ast.Constant) and isinstance(node.value, str)), key=len)
    if len(payload) < 1000000:
        raise RuntimeError("could not extract v3f's packed weights")
    tau = [(a + b) / 2 for a, b in zip(tau2, tau3)]
    manifest = {"base_sha256": hashlib.sha256(base.encode()).hexdigest(),
                "second_sha256": hashlib.sha256(other.encode()).hexdigest(),
                "alpha": 0.5, "candidates": {}}
    for name, blend_units in (("ens_market50", False), ("ens_full50", True)):
        suffix = f'''
# Frozen-checkpoint probability ensemble. The original agent retains its masks,
# inventory clamps, market ordering, and final-turn dump.
_W3 = _np.load(_io.BytesIO(_b64.b64decode({payload!r})))
WEIGHTS3 = {{k: _W3[k].astype(_np.float32) for k in _W3.files}}
TAU = {tau!r}
_ORIGINAL_AGENT = agent

def _mix_prob(a, b):
    a = a - a.max(axis=-1, keepdims=True)
    b = b - b.max(axis=-1, keepdims=True)
    pa = _np.exp(a); pa = pa / pa.sum(axis=-1, keepdims=True)
    pb = _np.exp(b); pb = pb / pb.sum(axis=-1, keepdims=True)
    return _np.log(0.5 * pa + 0.5 * pb + 1e-30)

class _EnsembleNet:
    def __init__(self):
        self.first = None
        self.second = None

    def forward(self, grid, glob, units):
        if self.first is None:
            self.first = NpNet(WEIGHTS)
            self.second = NpNet(WEIGHTS3)
        unit2, market2 = self.first.forward(grid, glob, units)
        unit3, market3 = self.second.forward(grid, glob, units)
        units_out = _mix_prob(unit2, unit3) if {blend_units} else unit2
        return units_out, _mix_prob(market2, market3)

_NET = _EnsembleNet()

def agent(obs, config=None):
    return _ORIGINAL_AGENT(obs, config)

def _ensemble_entry(obs, config=None):
    return agent(obs, config)
'''
        candidate = base + suffix
        path = S67 / "build" / name / "main.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(candidate, encoding="utf-8")
        compile(candidate, str(path), "exec")
        manifest["candidates"][name] = {"path": path.relative_to(ROOT).as_posix(),
                                         "bytes": path.stat().st_size,
                                         "sha256": hashlib.sha256(candidate.encode()).hexdigest(),
                                         "blend_units": blend_units}
        print(name, f"{path.stat().st_size / 1e6:.1f} MB")
    (HERE / "build_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
