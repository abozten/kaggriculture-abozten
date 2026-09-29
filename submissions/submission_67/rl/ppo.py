"""Market-head PPO for the sub 67 clone: a residual on v2f's market fire/hold gates, trained on-policy in closed loop.

    python submissions/submission_67/rl/ppo.py train RUN [hours=10] [workers=11] [threads=8]
    python submissions/submission_67/rl/ppo.py parity [n=16]        # learner in deterministic mode == plain v2f

Policy. v2f fires market key k when P(count>0) > TAU_k, i.e. when b_k = logit(1-p0_k) - logit(TAU_k) > 0; the count
bucket stays v2f's. The learner adds a bounded residual r_k(s) = R tanh(MLP(trunk features, b)/R) (zero-initialised,
so it starts as v2f) and samples fire_k ~ Bernoulli(sigmoid(BETA (b_k + r_k))) on keys with |b_k| < BAND (elsewhere
it plays v2f's gate, which r cannot flip). Deployed deterministically: fire iff b_k + r_k > 0 (rl/build_resid.py).
The server hands the unchanged v2f build doctored market logits that encode the sampled gates, so every other
decision (units, legal masks, shed clamp, final dump) is the build's own code.

Credit. Games run in groups of K on the same (seed, seat, opponent) with the shop draws a function of the seed alone
(thread-safe CRN weed patch), so members differ only by the policy's own sampling. Advantage of a decision at turn t
is its reward-to-go margin (final margin - margin before t) minus the leave-one-out mean of the other members'
reward-to-go at t. PPO clip + KL to v2f's sharpened gate.

Throughput. One server process owns the GPU: every clone net (learner base, frozen opponents) is evaluated for all
workers' pending turns in one batch. Worker processes run games as threads that block on the server (bgauntlet's
barrier, but remote), so the CPU only does the engine, encoding and masks.
"""
import json, math, os, pickle, queue, random, sys, threading, time, traceback
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import multiprocessing as mp
from multiprocessing.connection import wait as mp_wait

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
S67 = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(S67))
for _p in (os.path.join(ROOT, 'submissions', 'submission_53', 'tools'), ROOT, os.path.join(S67, 'tools'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fastfeat  # noqa: E402

LEARNER = 's67_v2f'
OPPS = {'s67_v2f': 0.2, 's67_v3f': 0.2, 's67_v4df': 0.2, 'xtb_ridge4': 0.15, 'cha22': 0.15, 'pop_robust': 0.1}
K_GROUP = 4
BETA = float(os.environ.get('PPO_BETA', 6.0))    # sampling sharpness on the gate log-odds (3: ~$5k/game exploration cost)
R_MAX = 4.0         # residual bound (log-odds)
BAND = R_MAX + 4.0 / BETA   # keys further than this from the threshold can never flip or explore
DUMP_T = 715        # loop turn t sees obs step t-1; the build dumps from step 714, so its market ignores us from t=715
NM, NB = 21, 18
TRAIN_SEED0 = 911000017
FAST_FEAT = int(os.environ.get('PPO_FAST_FEAT', 1))     # rl/fastfeat.py: bit-exact encode, ~7% less worker CPU


# ============================================================ worker side

class RemoteBatcher:
    """bgauntlet's lockstep barrier, but the round goes to the server over a pipe"""

    def __init__(self, conn):
        self.cv = threading.Condition()
        self.conn = conn
        self.alive = 0
        self.pending = []

    def submit(self, req):
        with self.cv:
            slot = {'req': req, 'out': None}
            self.pending.append(slot)
            if len(self.pending) >= self.alive:
                self._run()
            while slot['out'] is None:
                self.cv.wait()
            if isinstance(slot['out'], Exception):
                raise slot['out']
            return slot['out']

    def join(self):
        with self.cv:
            self.alive += 1

    def leave(self):
        with self.cv:
            self.alive -= 1
            if self.pending and len(self.pending) >= self.alive:
                self._run()

    def _run(self):
        batch, self.pending = self.pending, []
        try:
            self.conn.send([s['req'] for s in batch])
            outs = self.conn.recv()
            for s, o in zip(batch, outs):
                s['out'] = o
        except Exception as e:
            for s in batch:
                s['out'] = e
        self.cv.notify_all()


class Stub:
    def __init__(self, batcher, name, game, learner):
        self.b, self.name, self.game, self.learner = batcher, name, game, learner

    def forward(self, grid, g, units):
        return self.b.submit((self.name, self.game['gid'] if self.learner else None, self.game['t'], grid, g, units))


_TL = threading.local()


def crn_patch():
    """shops (and weeds) a function of the seed alone, per thread: rg.crn_patch keys a process-wide counter, which two
    concurrent games on the same seed would share"""
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    if getattr(K, '_ppo_crn', False):
        return
    orig = K._spawn_weeds

    def spawn(farm, board_size, weed_chance, rng):
        calls = getattr(_TL, 'calls', None)
        if calls is None:
            calls = _TL.calls = {}
        key = hash(rng.getstate())
        n = calls[key] = calls.get(key, 0) + 1
        if len(calls) > 4096:
            calls.clear(); calls[key] = n
        return orig(farm, board_size, weed_chance, random.Random(hash((key, (n - 1) % 2))))
    K._spawn_weeds = spawn
    K._ppo_crn = True


def play(job, batcher):
    import gauntlet_fast as GF, fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    t0 = time.time()
    ls = job['seat']
    names = [None, None]
    names[ls], names[1 - ls] = LEARNER, job['opp']
    game = {'gid': job['gid'], 't': 0}
    with _LOAD:
        agents = [GF._agent(n) for n in names]
    for i, (n, f) in enumerate(zip(names, agents)):
        ns = f.__globals__
        if n.startswith('s67_') and 'WEIGHTS' in ns and '_NET' in ns:
            ns['_NET'] = Stub(batcher, n, game, learner=(i == ls and job.get('learn', True)))
            if FAST_FEAT:
                fastfeat.patch(ns)
    state, env = fastsim.new_state(job['seed'], 720)
    M = np.zeros(720, np.float32)
    last = 0
    for step in range(1, 720):
        game['t'] = step
        for i, s in enumerate(state):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
            s.action = agents[i](obs)
        K.interpreter(state, env)
        state[0].observation.step = step
        f = state[0].observation.farms
        M[step] = f[ls]['money'] - f[1 - ls]['money']
        last = step
        if all(s.status != 'ACTIVE' for s in state):
            break
    M[last + 1:] = M[last]
    f = state[0].observation.farms
    return dict(job, M=M, money=[f[0]['money'], f[1]['money']], secs=round(time.time() - t0, 1))


_LOAD = threading.Lock()


def worker_main(wid, conn, job_q, res_q, threads, errlog=None):
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(errlog, 'a', buffering=1) if errlog else sys.stdout
    try:
        crn_patch()
        batcher = RemoteBatcher(conn)

        def run():
            while True:
                job = job_q.get()
                if job is None:
                    break
                batcher.join()
                try:
                    r = play(job, batcher)
                except Exception:
                    r = dict(job, error=traceback.format_exc()[-1500:])
                batcher.leave()
                res_q.put(r)

        ts = [threading.Thread(target=run, daemon=True) for _ in range(threads)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    except BaseException:
        sys.stderr.write('%s worker %d died\n%s\n' % (time.ctime(), wid, traceback.format_exc()))
        raise


# ============================================================ server side

def _torch():
    import torch
    torch.backends.cudnn.allow_tf32 = False       # the thresholds are fp32-calibrated; keep deploy numerics
    torch.backends.cuda.matmul.allow_tf32 = False
    return torch


class Policy:
    """residual MLP over the market head's input (pooled, max, global) and the gate log-odds"""

    def __init__(self, zdim, hidden=128):
        torch = _torch()
        nn = torch.nn
        self.net = nn.Sequential(nn.Linear(zdim + NM, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(),
                                 nn.Linear(hidden, NM)).cuda()
        nn.init.zeros_(self.net[-1].weight); nn.init.zeros_(self.net[-1].bias)

    def resid(self, zm, b):
        torch = _torch()
        x = torch.cat([zm, b.clamp(-10, 10) / 5], 1)
        return R_MAX * torch.tanh(self.net(x) / R_MAX)


class GraphNet:
    """a clone net's trunk + market head as CUDA graphs at padded batch sizes: the eager forward is ~40 kernel launches,
    which (not FLOPs) bound the server at batch ~40. Rows past n are stale padding and ignored."""
    BUCKETS = (8, 16, 32, 48, 64, 96, 128, 192, 256, 384, 512)

    def __init__(self, net):
        self.net, self.graphs = net, {}

    def _f(self, grid, glob):
        torch = _torch()
        net = self.net
        # train.Net.trunk, with the numeric-channel index on the GPU (a python-list index copies from the CPU, which
        # graph capture forbids)
        if not hasattr(self, 'numi'):
            import feat as F
            self.numi = torch.tensor(net.num_idx, device='cuda')
            self.oc = F.CH.index('ocls')
        B = grid.shape[0]
        g = grid.long()
        x = torch.cat([net.ecls(g[:, 0]).permute(0, 3, 1, 2), net.eocls(g[:, self.oc]).permute(0, 3, 1, 2),
                       grid.index_select(1, self.numi).float() / net.scale, net.coords.expand(B, 2, 10, 10)], 1)
        gp = torch.relu(net.gproj(glob.float()))
        h = torch.relu(net.stem(x) + net.gstem(gp)[:, :, None, None])
        for c1, c2 in net.blocks:
            h = torch.relu(h + c2(torch.relu(c1(h))))
        pooled = h.mean((2, 3))
        zm = torch.cat([pooled, h.amax((2, 3)), gp], 1)
        ml = net.m3(torch.relu(net.m2(torch.relu(net.m1(zm))))).view(-1, NM, NB)
        return h, pooled, gp, zm, ml

    def _build(self, B, nch, ng):
        torch = _torch()
        grid = torch.zeros((B, nch, 10, 10), dtype=torch.int8, device='cuda')
        glob = torch.zeros((B, ng), dtype=torch.float32, device='cuda')
        s = torch.cuda.Stream()
        s.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(s):
            for _ in range(3):
                self._f(grid, glob)
        torch.cuda.current_stream().wait_stream(s)
        g = torch.cuda.CUDAGraph()
        with torch.cuda.graph(g):
            out = self._f(grid, glob)
        self.graphs[B] = (g, grid, glob, out)

    def __call__(self, grid, glob):
        torch = _torch()
        n = len(grid)
        if n > self.BUCKETS[-1]:
            parts = [self(grid[s:s + self.BUCKETS[-1]], glob[s:s + self.BUCKETS[-1]]) for s in range(0, n, self.BUCKETS[-1])]
            return tuple(torch.cat([p[k] for p in parts]) for k in range(5))
        B = next(b for b in self.BUCKETS if b >= n)
        if B not in self.graphs:
            self._build(B, grid.shape[1], glob.shape[1])
        g, gi, gl, out = self.graphs[B]
        gi[:n].copy_(torch.from_numpy(grid)); gl[:n].copy_(torch.from_numpy(glob))
        g.replay()
        return tuple(o[:n] for o in out)


def gate_logodds(ml, ltau):
    """ml [B,NM,NB] -> b [B,NM] = logit(P(count>0)) - logit(tau)"""
    torch = _torch()
    lse = torch.logsumexp(ml, 2)
    lp0 = ml[:, :, 0] - lse
    lnz = torch.logsumexp(ml[:, :, 1:], 2) - lse
    return lnz - lp0 - ltau


def bern_logp(pi, fire, act):
    torch = _torch()
    pi = pi.clamp(1e-6, 1 - 1e-6)
    lp = torch.where(fire, torch.log(pi), torch.log1p(-pi))
    return (lp * act).sum(1)


class Server:
    def __init__(self, run, workers, threads, det=False):
        torch = _torch()
        import bgauntlet as BG
        import gauntlet_fast as GF
        self.BG, self.torch = BG, torch
        self.run_dir = run
        self.det = det
        ns = GF._agent(LEARNER).__globals__
        self.tau = np.array(ns['TAU'], np.float32)
        assert len(self.tau) == NM
        self.ltau = torch.tensor(np.log(self.tau) - np.log1p(-self.tau), device='cuda')
        self.weights = {LEARNER: ns['WEIGHTS']}
        for n in OPPS:
            if n.startswith('s67_') and n not in self.weights:
                self.weights[n] = GF._agent(n).__globals__['WEIGHTS']
        for n, w in self.weights.items():
            BG._net(n, w)
        zdim = BG._net(LEARNER, self.weights[LEARNER]).m1.in_features
        self.pol = Policy(zdim)
        self.opt = torch.optim.Adam(self.pol.net.parameters(), lr=float(os.environ.get('PPO_LR', 1e-3)))
        self.it = 0
        self.stats = []
        if run and os.path.exists(os.path.join(run, 'latest.pt')):
            ck = torch.load(os.path.join(run, 'latest.pt'))
            self.pol.net.load_state_dict(ck['pol']); self.opt.load_state_dict(ck['opt']); self.it = ck['it']
        self.gnets = {}
        self.traj = {}          # gid -> list of (t, zm fp16, b, fire, act, logp)
        self.workers, self.threads = workers, threads
        self.busy = 0.0; self.calls = self.nreq = 0; self.t_mark = time.time()

    # ---------------------------------------------------------------- inference
    def infer(self, reqs):
        torch = self.torch
        outs = [None] * len(reqs)
        groups = {}
        for i, r in enumerate(reqs):
            groups.setdefault(r[0], []).append(i)
        with torch.no_grad():
            for name, idx in groups.items():
                net = self.BG._net(name, self.weights[name])
                if name not in self.gnets:
                    self.gnets[name] = GraphNet(net)
                h, pooled, gp, zm, ml = self.gnets[name](np.stack([reqs[i][3] for i in idx]),
                                                         np.stack([reqs[i][4] for i in idx]).astype(np.float32))
                ml = ml.clone()                     # graph outputs are static buffers; the learner rows get doctored
                n = [len(reqs[i][5]) for i in idx]
                units = torch.from_numpy(np.concatenate([reqs[i][5] for i in idx]).astype(np.int64)).cuda()
                ut = torch.repeat_interleave(torch.arange(len(idx)), torch.tensor(n)).cuda()
                ul = net.units_logits(h, pooled, gp, ut, units)
                L = [j for j, i in enumerate(idx) if reqs[i][1] is not None]
                if L:
                    Lt = torch.tensor(L, device='cuda')
                    b = gate_logodds(ml[Lt], self.ltau)
                    tt = torch.tensor([reqs[idx[j]][2] for j in L], device='cuda')
                    act = (b.abs() < BAND) & (tt < DUMP_T)[:, None]
                    if self.det:
                        fire = b > 0
                    else:
                        r = self.pol.resid(zm[Lt], b)
                        pi = torch.sigmoid(BETA * (b + r))
                        fire = torch.where(act, torch.rand_like(pi) < pi, b > 0)
                        logp = bern_logp(pi, fire, act.float())
                    ml[Lt, :, 0] = torch.where(fire, torch.tensor(-1e4, device='cuda'), torch.tensor(1e4, device='cuda'))
                    if not self.det:
                        keep = act.any(1)
                        if keep.any():
                            kk = torch.nonzero(keep).squeeze(1)
                            zc, bc, fc, ac, lc = (zm[Lt][kk].half().cpu().numpy(), b[kk].cpu().numpy(),
                                                  fire[kk].cpu().numpy(), act[kk].cpu().numpy(), logp[kk].cpu().numpy())
                            for q, j in enumerate(kk.tolist()):
                                i = idx[L[j]]
                                self.traj.setdefault(reqs[i][1], []).append((reqs[i][2], zc[q], bc[q], fc[q], ac[q], lc[q]))
                ul = ul.float().cpu().numpy()
                ml = ml.float().cpu().numpy()
                o = 0
                for j, i in enumerate(idx):
                    outs[i] = (ul[o:o + n[j]], ml[j]); o += n[j]
        return outs

    # ---------------------------------------------------------------- learning
    def update(self, groups, kl_coef=0.02, epochs=4, mb=4096, clip=0.2, target_kl=0.02):
        torch = self.torch
        Z, B, Fi, A, LP, ADV = [], [], [], [], [], []
        eps_flips = []
        for g in groups:
            Ms = np.stack([e['M'] for e in g])                 # [K,720]
            final = Ms[:, -1]
            for i, e in enumerate(g):
                tr = self.traj.pop(e['gid'], [])
                if not tr:
                    continue
                t = np.array([x[0] for x in tr])
                rtg = final[:, None] - Ms[:, t - 1]              # [K, n]  reward-to-go of every member at these turns
                others = np.delete(rtg, i, 0).mean(0)
                ADV.append(rtg[i] - others)
                Z.append(np.stack([x[1] for x in tr])); B.append(np.stack([x[2] for x in tr]))
                Fi.append(np.stack([x[3] for x in tr])); A.append(np.stack([x[4] for x in tr])); LP.append(np.array([x[5] for x in tr]))
        if not Z:
            return {}
        Z = torch.from_numpy(np.concatenate(Z)).cuda().float()
        B = torch.from_numpy(np.concatenate(B)).cuda()
        Fi = torch.from_numpy(np.concatenate(Fi)).cuda()
        A = torch.from_numpy(np.concatenate(A)).cuda().float()
        LP = torch.from_numpy(np.concatenate(LP)).cuda()
        ADV = torch.from_numpy(np.concatenate(ADV).astype(np.float32)).cuda()
        adv_scale = float(ADV.std()) + 1e-6
        ADV = ADV / adv_scale
        N = len(Z)
        pref = torch.sigmoid(BETA * B).clamp(1e-6, 1 - 1e-6)
        info = dict(n=N, adv_std=adv_scale)
        for ep in range(epochs):
            perm = torch.randperm(N, device='cuda')
            kls = []
            for s in range(0, N, mb):
                j = perm[s:s + mb]
                r = self.pol.resid(Z[j], B[j])
                pi = torch.sigmoid(BETA * (B[j] + r)).clamp(1e-6, 1 - 1e-6)
                lp = bern_logp(pi, Fi[j], A[j])
                ratio = torch.exp(lp - LP[j])
                pg = -torch.min(ratio * ADV[j], ratio.clamp(1 - clip, 1 + clip) * ADV[j]).mean()
                p0 = pref[j]
                kl = ((pi * (torch.log(pi) - torch.log(p0)) + (1 - pi) * (torch.log1p(-pi) - torch.log1p(-p0))) * A[j]).sum(1).mean()
                loss = pg + kl_coef * kl
                self.opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(self.pol.net.parameters(), 1.0)
                self.opt.step()
                kls.append(float((LP[j] - lp.detach()).mean()))
            info['approx_kl_ep%d' % ep] = round(float(np.mean(kls)), 5)
            if np.mean(kls) > target_kl:
                break
        with torch.no_grad():
            r = torch.cat([self.pol.resid(Z[s:s + 8192], B[s:s + 8192]) for s in range(0, N, 8192)])
            flips = (((B + r) > 0) != (B > 0)) & (A > 0)
            info['det_flips_per_ep'] = float(flips.sum()) / max(1, sum(len(g) for g in groups))
            info['explore_flips_per_ep'] = float(((Fi != ((B + r) > 0)) & (A > 0)).sum()) / max(1, sum(len(g) for g in groups))
            info['kl_ref'] = float(kl)
            info['resid_abs'] = float((r.abs() * A).sum() / A.sum())
        return info

    def save(self):
        torch = self.torch
        ck = dict(pol=self.pol.net.state_dict(), opt=self.opt.state_dict(), it=self.it,
                  cfg=dict(BETA=BETA, R_MAX=R_MAX, BAND=BAND, tau=self.tau.tolist(), learner=LEARNER))
        torch.save(ck, os.path.join(self.run_dir, 'latest.pt'.replace('latest', 'tmp')))
        os.replace(os.path.join(self.run_dir, 'tmp.pt'), os.path.join(self.run_dir, 'latest.pt'))
        if self.it % 10 == 0:
            torch.save(ck, os.path.join(self.run_dir, 'it%04d.pt' % self.it))


def job_stream(start_group, k=K_GROUP):
    names, w = zip(*OPPS.items())
    g = start_group
    while True:
        rng = random.Random(TRAIN_SEED0 + g)
        seed = rng.randrange(1, 2 ** 31 - 1)
        opp = rng.choices(names, w)[0]
        seat = g % 2
        yield [dict(gid='%d_%d' % (g, i), group=g, seed=seed, opp=opp, seat=seat) for i in range(k)]
        g += 1


GROUP_TIMEOUT = 1200     # s: a group whose games died with a worker is dropped


def serve(srv, jobs_iter, n_workers, threads, until, on_group, max_groups=None, log=None, run_dir=None):
    ctx = mp.get_context('spawn')
    job_q, res_q = ctx.Queue(), ctx.Queue()
    conns, procs = [None] * n_workers, [None] * n_workers

    def spawn(w):
        a, b = ctx.Pipe()
        err = os.path.join(run_dir, 'worker%d.err' % w) if run_dir else None
        p = ctx.Process(target=worker_main, args=(w, b, job_q, res_q, threads, err), daemon=True)
        p.start()
        conns[w], procs[w] = a, p

    def dead(c, e):
        """a worker's pipe broke: its games are lost (their groups time out); start a replacement"""
        w = conns.index(c)
        if log:
            log.write('%s worker %d pipe error %r (exitcode %s); respawning\n' % (time.ctime(), w, e, procs[w].exitcode))
        try:
            c.close()
        except Exception:
            pass
        if procs[w].is_alive():
            procs[w].kill()
        spawn(w)

    for w in range(n_workers):
        spawn(w)
    inflight = {}
    issued = 0
    target_inflight = n_workers * threads + 2 * K_GROUP
    stop_issuing = False

    def top_up():
        nonlocal issued, stop_issuing
        while not stop_issuing and sum(len(v['todo']) for v in inflight.values()) < target_inflight:
            if max_groups is not None and issued >= max_groups:
                stop_issuing = True; break
            grp = next(jobs_iter)
            inflight[grp[0]['group']] = dict(todo={j['gid'] for j in grp}, done=[], t0=time.time())
            for j in grp:
                job_q.put(j)
            issued += 1
    top_up()
    last_sweep = time.time()
    while True:
        try:
            ready = mp_wait(conns, timeout=0.05)
        except OSError:
            ready = list(conns)
        if ready:
            time.sleep(0.001)                   # let the other workers' rounds land for one bigger batch
            reqs, owners = [], []
            for c in list(conns):
                try:
                    if not c.poll():
                        continue
                    rs = c.recv()
                except (EOFError, OSError) as e:
                    dead(c, e); continue
                owners.append((c, len(rs))); reqs += rs
            if reqs:
                ti = time.time()
                outs = srv.infer(reqs)
                srv.busy += time.time() - ti; srv.calls += 1; srv.nreq += len(reqs)
                o = 0
                for c, n in owners:
                    try:
                        c.send(outs[o:o + n])
                    except (EOFError, OSError) as e:
                        dead(c, e)
                    o += n
        while True:
            try:
                r = res_q.get_nowait()
            except queue.Empty:
                break
            g = inflight.get(r['group'])
            if g is None:                       # its group already timed out
                srv.traj.pop(r['gid'], None)
                continue
            g['todo'].discard(r['gid']); g['done'].append(r)
            if not g['todo']:
                del inflight[r['group']]
                on_group(g['done'])
        if time.time() - last_sweep > 60:
            last_sweep = time.time()
            for k in [k for k, g in inflight.items() if time.time() - g['t0'] > GROUP_TIMEOUT]:
                g = inflight.pop(k)
                for e in g['done']:
                    srv.traj.pop(e['gid'], None)
                for gid in g['todo']:
                    srv.traj.pop(gid, None)
                if log:
                    log.write('%s group %s timed out (%d/%d done), dropped\n' % (time.ctime(), k, len(g['done']),
                                                                               len(g['done']) + len(g['todo'])))
        if time.time() > until:
            stop_issuing = True
        top_up()
        if stop_issuing and not inflight:
            break
    for _ in range(n_workers * threads):
        job_q.put(None)
    for p in procs:
        p.join(timeout=30)


def train(run, hours, workers, threads, groups_per_update=24):
    os.makedirs(run, exist_ok=True)
    srv = Server(run, workers, threads)
    log = open(os.path.join(run, 'train.log'), 'a', buffering=1)
    mlog = open(os.path.join(run, 'metrics.jsonl'), 'a', buffering=1)
    eplog = open(os.path.join(run, 'episodes.jsonl'), 'a', buffering=1)
    log.write('%s start it=%d workers=%d threads=%d K=%d beta=%g R=%g\n' % (time.ctime(), srv.it, workers, threads, K_GROUP, BETA, R_MAX))
    buf = []
    t0 = time.time(); last = [time.time()]
    n_ep = [0]

    def on_group(g):
        errs = [e for e in g if 'error' in e]
        for e in g:
            eplog.write(json.dumps({k: v for k, v in e.items() if k != 'M'} | ({'margin': float(e['M'][-1])} if 'M' in e else {})) + '\n')
            n_ep[0] += 1
        if errs:
            log.write('%s group %d error %s\n' % (time.ctime(), g[0]['group'], errs[0]['error'][-600:]))
            for e in g:
                srv.traj.pop(e['gid'], None)
            return
        buf.append(sorted(g, key=lambda e: e['gid']))
        if len(buf) >= groups_per_update:
            info = srv.update(buf)
            srv.it += 1
            margins = [float(e['M'][-1]) for grp in buf for e in grp]
            by = {}
            for grp in buf:
                by.setdefault(grp[0]['opp'], []).extend(float(e['M'][-1]) for e in grp)
            dt = time.time() - last[0]; last[0] = time.time()
            el = time.time() - srv.t_mark
            info.update(server_busy=round(srv.busy / el, 3), batch=round(srv.nreq / max(1, srv.calls), 1))
            srv.busy = 0.0; srv.calls = srv.nreq = 0; srv.t_mark = time.time()
            info.update(it=srv.it, time=time.ctime(), episodes=n_ep[0], rate_per_min=round(len(margins) / dt * 60, 1),
                        margin=round(float(np.mean(margins)), 1),
                        win=round(float(np.mean([m > 0 for m in margins])), 3),
                        by_opp={k: round(float(np.mean(v)), 0) for k, v in by.items()})
            mlog.write(json.dumps(info) + '\n')
            log.write('%s it %d eps %d rate %.1f/min margin %+.0f win %.3f flips %.2f resid %.3f kl %s' % (
                time.ctime(), srv.it, n_ep[0], info['rate_per_min'], info['margin'], info['win'],
                info.get('det_flips_per_ep', 0), info.get('resid_abs', 0), info.get('approx_kl_ep0'))
                      + '  explore %.1f busy %.2f batch %.1f\n' % (info.get('explore_flips_per_ep', 0), info['server_busy'], info['batch']))
            srv.save()
            buf.clear()

    start_group = srv.it * groups_per_update + 1000 * int(time.time()) % 10 ** 7   # fresh seeds after a resume
    serve(srv, job_stream(start_group), workers, threads, time.time() + hours * 3600, on_group, log=log, run_dir=run)
    log.write('%s done it=%d\n' % (time.ctime(), srv.it))


def parity(n):
    """deterministic learner (gates doctored, b>0) vs the plain build on the same jobs: margins must match exactly"""
    srv = Server(None, 4, 4, det=True)
    res = {}
    jobs = []
    for i in range(n):
        seed = 5000017 + 7919 * i
        opp = list(OPPS)[i % len(OPPS)]
        for learn in (True, False):
            jobs.append(dict(gid='%d_%d' % (i, learn), group=len(jobs), seed=seed, opp=opp, seat=i % 2, learn=learn))
    it = iter([[j] for j in jobs])

    def on_group(g):
        e = g[0]
        res[e['gid']] = e.get('M', [None])[-1] if 'error' not in e else e['error'][-300:]

    serve(srv, it, 4, 4, time.time() + 3600, on_group, max_groups=len(jobs))
    ok = 0
    for i in range(n):
        a, b = res.get('%d_1' % i), res.get('%d_0' % i)
        ok += a == b
        print(i, 'doctored', a, 'plain', b, 'OK' if a == b else 'DIFF')
    print('parity %d/%d' % (ok, n))


if __name__ == '__main__':
    mp.freeze_support()
    if sys.argv[1] == 'train':
        train(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 10, int(sys.argv[4]) if len(sys.argv) > 4 else 11,
              int(sys.argv[5]) if len(sys.argv) > 5 else 8)
    elif sys.argv[1] == 'parity':
        parity(int(sys.argv[2]) if len(sys.argv) > 2 else 16)
