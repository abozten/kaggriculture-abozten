"""Batched GPU gauntlet for sub 67 clone builds: same jobs, CLI and rows as submission_53/tools/gauntlet_fast.py.

    python submissions/submission_67/tools/bgauntlet.py OUT.jsonl CAND1,CAND2 OPP1,OPP2 N_SEEDS [procs=6] [seed_base] [threads=8]
    python submissions/submission_67/tools/bgauntlet.py --parity REF.jsonl [N]      # rerun N games of REF, compare money

Each worker process plays games as threads on the bare interpreter (fastsim, as gauntlet_fast). The clone agents run
their own build code (legal mask, thresholds, market, COORD), but their numpy net is replaced by a stub that queues
(grid, glob, units). When every live game in the process is waiting, one torch forward per build serves them all
(train.Net, the build's own float16-rounded weights). Non-clone agents run unchanged. The clone's CPU forward was
~94% of a game (conv3 ~5 ms x 13 per turn).

torch and numpy sum in different orders, so a near-tied argmax or threshold can flip and a mirror game can then
diverge; --parity reports how many games reproduce the numpy path exactly. BG_NUMPY=1 keeps the numpy nets
(no batching) for checking the harness itself.
"""
import json, os, sys, threading, time, traceback, contextlib, io
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(S67))
sys.path.insert(0, os.path.join(ROOT, 'submissions', 'submission_53', 'tools'))
sys.path.insert(0, ROOT)
import gauntlet_fast as GF  # noqa: E402  (registry, _agent, rollout)

_NETS = {}
_LOAD = threading.Lock()     # builds register their own feat / net modules while exec'ing: load one at a time


def _tx():
    """experiments/sub67_seqbc/s67tx (the ViT builds' torch CloneNet), on sub 67's own feat"""
    os.environ.setdefault('S67_SRC', os.path.join(S67, 'src'))
    sys.path.insert(0, os.path.join(ROOT, 'experiments', 'sub67_seqbc'))
    import s67tx
    return s67tx


class _Vit:
    """s67tx.CloneNet ('vit' arm, no history) behind train.Net's trunk / units_logits / market_logits calls"""

    def __init__(self, W):
        import torch
        heads = int(np.asarray(W.pop('heads', 8)))
        layers = len({k.split('.')[3] for k in W if k.startswith('trunk.enc.layers.')})
        c = dict(trunk='vit', d=W['trunk.pos'].shape[-1], layers=layers, heads=heads, prev=0, temporal='none', L=1)
        self.net = _tx().CloneNet(c, W['trunk.gproj.weight'].shape[1])
        self.net.load_state_dict({k: torch.from_numpy(np.asarray(v, np.float32)) for k, v in W.items()})

    def to(self, dev):
        self.net.to(dev)
        return self

    def eval(self):
        self.net.eval()
        return self

    def trunk(self, grid, glob):
        h, pooled, hmax, gp = self.net.trunk(grid, glob)
        self.hmax = hmax                                # tiles.amax(1), which h.amax((2, 3)) also gives
        return h, pooled, gp

    def units_logits(self, h, pooled, gp, ut, units):
        ul, self.ml, _ = self.net.heads(h, pooled, self.hmax, gp, None, ut, units, None)   # one pass gives both heads
        return ul

    def market_logits(self, h, pooled, gp):
        return self.ml                                  # Batcher._run calls units_logits first


def _ebc():
    """experiments/sub67_entitybc/entity_bc (worker-token / hybrid ViT builds), on sub 67's own feat"""
    os.environ.setdefault('S67_SRC', os.path.join(S67, 'src'))
    sys.path.insert(0, os.path.join(ROOT, 'experiments', 'sub67_entitybc'))
    import entity_bc
    return entity_bc


class _Entity:
    """entity_bc.Model behind the Batcher's trunk / units_logits / market_logits calls. The worker tokens need the
    units, so the whole forward runs in units_logits; trunk only keeps the inputs. zm (market-head input of the rl
    residual builds) is not used by these builds and is returned as zeros."""

    def __init__(self, W):
        import torch
        W = dict(W)
        c = dict(trunk='vit', d=W['trunk.pos'].shape[-1], heads=int(np.asarray(W.pop('heads'))),
                 layers=len({k.split('.')[3] for k in W if k.startswith('trunk.enc.layers.')}),
                 entities=bool(np.asarray(W.pop('entities'))), hybrid=bool(np.asarray(W.pop('hybrid', 0))),
                 prev=0, temporal='none', L=1)
        self.net = _ebc().Model(c, W['trunk.gproj.weight'].shape[1])
        self.net.load_state_dict({k: torch.from_numpy(np.asarray(v, np.float32)) for k, v in W.items()})

    def to(self, dev):
        self.net.to(dev)
        return self

    def eval(self):
        self.net.eval()
        return self

    def trunk(self, grid, glob):
        import torch
        self.x = (grid, glob)
        b, w = len(grid), self.net.trunk.W
        return grid.new_zeros((b, w, 1, 1), dtype=torch.float32), glob.new_zeros((b, w)), glob.new_zeros((b, 64))

    def units_logits(self, h, pooled, gp, ut, units):
        ul, self.ml, _ = self.net(*self.x, None, None, len(self.x[0]), 1, ut, units, None)
        return ul

    def market_logits(self, h, pooled, gp):
        return self.ml


def _net(name, weights):
    """train.Net (or the s67tx ViT) on the GPU with the build's weights (float16-rounded, as the build embeds them)"""
    if name not in _NETS:
        import torch
        if 'entities' in weights:
            _NETS[name] = _Entity(weights).to('cuda').eval()
            return _NETS[name]
        if 'trunk.pos' in weights:
            _NETS[name] = _Vit(dict(weights)).to('cuda').eval()
            return _NETS[name]
        sys.path.insert(0, HERE)
        import train as T
        W = {k: torch.from_numpy(np.asarray(v, np.float32)) for k, v in weights.items()}
        blocks = len({k.split('.')[1] for k in W if k.startswith('blocks.')})
        net = T.Net(W['stem.weight'].shape[0], blocks, W['gproj.weight'].shape[1])
        net.load_state_dict(W)
        _NETS[name] = net.to('cuda').eval()
    return _NETS[name]


class Batcher:
    """lockstep barrier: the thread whose request completes the round runs the batch for everyone"""

    def __init__(self, alive):
        self.cv = threading.Condition()
        self.alive = alive
        self.pending = []

    def submit(self, name, weights, grid, g, units):
        with self.cv:
            slot = dict(name=name, weights=weights, x=(grid, g, units), out=None)
            self.pending.append(slot)
            if len(self.pending) >= self.alive:
                self._run()
            while slot['out'] is None:
                self.cv.wait()
            if isinstance(slot['out'], Exception):
                raise slot['out']
            return slot['out']

    def leave(self):
        with self.cv:
            self.alive -= 1
            if self.pending and len(self.pending) >= self.alive:
                self._run()

    def _run(self):
        import torch
        batch, self.pending = self.pending, []
        try:
            groups = {}
            for s in batch:
                groups.setdefault(s['name'], []).append(s)
            with torch.no_grad():
                for name, ss in groups.items():
                    net = _net(name, ss[0]['weights'])
                    grid = torch.from_numpy(np.stack([s['x'][0] for s in ss])).cuda()
                    glob = torch.from_numpy(np.stack([s['x'][1] for s in ss]).astype(np.float32)).cuda()
                    n = [len(s['x'][2]) for s in ss]
                    units = torch.from_numpy(np.concatenate([s['x'][2] for s in ss]).astype(np.int64)).cuda()
                    ut = torch.repeat_interleave(torch.arange(len(ss)), torch.tensor(n)).cuda()
                    h, pooled, gp = net.trunk(grid, glob)
                    ul = net.units_logits(h, pooled, gp, ut, units).float().cpu().numpy()
                    ml = net.market_logits(h, pooled, gp).float().cpu().numpy()
                    zm = torch.cat([pooled, h.amax((2, 3)), gp], 1).float().cpu().numpy()   # market-head input (rl residual builds)
                    o = 0
                    for i, s in enumerate(ss):
                        s['out'] = (ul[o:o + n[i]], ml[i], zm[i]); o += n[i]
        except Exception as e:
            for s in batch:
                s['out'] = e
        self.cv.notify_all()


class Stub:
    def __init__(self, batcher, name, weights):
        self.b, self.name, self.weights = batcher, name, weights

    def forward(self, grid, g, units):
        ul, ml, self.zm = self.b.submit(self.name, self.weights, grid, g, units)
        return ul, ml


def stub_members(ns, batcher, name):
    """logit-ensemble builds (scratch/goal2800/build_ens.py) carry extra member nets _NET_<X> with WEIGHTS_<X>"""
    for k in list(ns):
        if k.startswith('_NET_') and 'WEIGHTS_' + k[5:] in ns:
            ns[k] = Stub(batcher, name + '#' + k[5:], ns['WEIGHTS_' + k[5:]])


def _play(job, batcher):
    a, b, seed = job
    t0 = time.time()
    try:
        # no redirect_stdout here: it swaps the process-wide sys.stdout, and overlapping games restore each other's
        # streams (sub 58 then printed telemetry to a closed file); worker() silences the process once instead
        with _LOAD:
            agents = [GF._agent(a), GF._agent(b)]
        for name, f in zip((a, b), agents):
            ns = f.__globals__
            if name.startswith('s67_') and 'WEIGHTS' in ns and '_NET' in ns and not os.environ.get('BG_NUMPY'):
                ns['_NET'] = Stub(batcher, name, ns['WEIGHTS'])
                stub_members(ns, batcher, name)
        m, d10, shops = GF.rollout(agents, seed)
        return dict(a=a, b=b, seed=seed, m=m, status=["DONE", "DONE"], d10=d10, shops=shops,
                    secs=round(time.time() - t0, 1), fast=1, batched=1)
    except Exception:
        return dict(a=a, b=b, seed=seed, error=traceback.format_exc()[-800:])


def worker(jobs, threads, q, init=None):
    """one process: `threads` games at a time, each thread pulling jobs until none are left.
    init: optional 'module:function' run first (e.g. shopsens:patch for the DSM bench's pinned shops)"""
    sys.stdout = sys.stderr = open(os.devnull, 'w')      # agents print; games run as threads (see _play)
    if init:
        import importlib
        mod, fn = init.split(':')
        getattr(importlib.import_module(mod), fn)()
    numpy_mode = bool(os.environ.get('BG_NUMPY'))
    if not numpy_mode:
        import torch
        torch.set_num_threads(1)
        # full fp32 on the GPU: TF32 (the default for cudnn conv) flips near-tied argmaxes and thresholds
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cuda.matmul.allow_tf32 = False
    sys.path.insert(0, HERE)
    if not numpy_mode:
        import train  # noqa: F401  (before any build swaps sys.modules['feat'])
        _tx()         # the ViT builds' torch net, same reason
        _ebc()        # the worker-token builds' torch net, same reason
    todo = list(jobs)
    lock = threading.Lock()
    batcher = Batcher(min(threads, len(todo)))

    def run():
        while True:
            with lock:
                if not todo:
                    break
                job = todo.pop(0)
            q.put(_play(tuple(job), batcher))
        batcher.leave()

    ts = [threading.Thread(target=run) for _ in range(min(threads, len(todo)))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def run_jobs(jobs, out, procs, threads, tag='', init=None):
    log = open(out.replace(".jsonl", ".log"), "a", buffering=1)
    backend = 'numpy cpu' if os.environ.get('BG_NUMPY') else 'batched gpu'
    log.write(f"{time.ctime()} start {len(jobs)} jobs, {procs} procs x {threads} threads ({backend}){tag}\n")
    t0 = time.time(); k = errs = 0
    rows = []
    with mp.Manager() as man, ProcessPoolExecutor(procs) as ex, open(out, "a", buffering=1) as fo:
        q = man.Queue()
        futs = [ex.submit(worker, jobs[i::procs], threads, q, init) for i in range(procs) if jobs[i::procs]]
        while k < len(jobs):
            r = q.get(); k += 1; errs += "error" in r
            rows.append(r)
            fo.write(json.dumps(r) + "\n")
            el = time.time() - t0
            log.write(f"{time.ctime()} {k}/{len(jobs)} errors={errs} rate={k/el*60:.1f}/min eta={(len(jobs)-k)/(k/el)/60:.1f}min "
                      f"last={r['a']} v {r['b']} {r.get('m', r.get('error', '')[-120:])}\n")
        for f in futs:
            f.result()
    log.write(f"{time.ctime()} done {time.time() - t0:.0f}s\n")
    return rows


def main():
    if sys.argv[1] == '--parity':
        ref = [json.loads(l) for l in open(sys.argv[2])]
        ref = [r for r in ref if 'error' not in r][:int(sys.argv[3]) if len(sys.argv) > 3 else 16]
        out = os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), 'bparity.jsonl')
        if os.path.exists(out):
            os.remove(out)
        rows = run_jobs([(r['a'], r['b'], r['seed']) for r in ref], out, 4, 4, ' parity')
        got = {(r['a'], r['b'], r['seed']): r.get('m') for r in rows}
        same = sum(got.get((r['a'], r['b'], r['seed'])) == r['m'] for r in ref)
        for r in ref:
            g = got.get((r['a'], r['b'], r['seed']))
            print(r['a'], 'v', r['b'], r['seed'], 'ref', r['m'], 'batched', g, 'OK' if g == r['m'] else 'DIFF')
        print('parity %d/%d exact' % (same, len(ref)))
        return
    out, cands, opps, n = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(","), int(sys.argv[4])
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    base = int(sys.argv[6]) if len(sys.argv) > 6 else 424243
    threads = int(sys.argv[7]) if len(sys.argv) > 7 else 8
    seeds = [base + 104729 * i for i in range(n)]
    jobs = [(c, o, s) for c in cands for o in opps for s in seeds] + [(o, c, s) for c in cands for o in opps for s in seeds]
    done = set()
    if os.path.exists(out):
        for line in open(out):
            r = json.loads(line)
            if "error" not in r:
                done.add((r["a"], r["b"], r["seed"]))
    jobs = [j for j in jobs if j not in done]
    run_jobs(jobs, out, procs, threads)


if __name__ == "__main__":
    main()
